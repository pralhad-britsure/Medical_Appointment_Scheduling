from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import json
import os
import re

from openai import OpenAI
from backend.models.schemas import (
    ChatMessage, AgentState, AppointmentType
)
from backend.rag.faq_rag import FAQRAG
from backend.tools.availability_tool import AvailabilityTool
from backend.tools.booking_tool import BookingTool
from backend.api.calendly_integration import CalendlyIntegration
from backend.agent.prompts import (
    SYSTEM_PROMPT, FAQ_CONTEXT_PROMPT,
    BOOKING_CONFIRMATION_PROMPT
)


class SchedulingAgent:
    def __init__(
            self,
            llm_provider: str = "openai",
            llm_model: str = "gpt-4-turbo",
            api_key: Optional[str] = None
    ):
        """Initialize the scheduling agent"""

        # Initialize LLM client
        self.llm_provider = llm_provider
        self.llm_model = llm_model

        if llm_provider == "openai":
            self.client = OpenAI(api_key=api_key or os.getenv("OPENAI_API_KEY"))
        else:
            raise ValueError(f"Unsupported LLM provider: {llm_provider}")

        # Initialize components
        self.calendly = CalendlyIntegration(use_mock=True)
        self.faq_rag = FAQRAG()
        self.availability_tool = AvailabilityTool(self.calendly)
        self.booking_tool = BookingTool(self.calendly)

        # Session storage
        self.sessions: Dict[str, Dict[str, Any]] = {}

    def _get_or_create_session(self, session_id: str) -> Dict[str, Any]:
        """Get or create a session"""
        if session_id not in self.sessions:
            self.sessions[session_id] = {
                "state": AgentState(),
                "conversation_history": [],
                "context": {}
            }
        return self.sessions[session_id]

    def _update_session_state(
            self,
            session_id: str,
            updates: Dict[str, Any]
    ):
        """Update session state"""
        session = self._get_or_create_session(session_id)

        # Update state attributes
        state_dict = session["state"].dict()
        state_dict.update(updates)
        session["state"] = AgentState(**state_dict)

        # Update context
        if "context" in updates:
            session["context"].update(updates["context"])

    def _extract_entities(self, message: str, state: AgentState) -> Dict[str, Any]:
        """Extract entities from user message"""
        entities = {}

        # Extract appointment type mentions
        message_lower = message.lower()

        if any(word in message_lower for word in ['checkup', 'check-up', 'general', 'consultation']):
            entities['appointment_type'] = AppointmentType.GENERAL
        elif any(word in message_lower for word in ['follow', 'followup', 'follow-up']):
            entities['appointment_type'] = AppointmentType.FOLLOWUP
        elif any(word in message_lower for word in ['physical', 'exam', 'examination']):
            entities['appointment_type'] = AppointmentType.PHYSICAL
        elif any(word in message_lower for word in ['specialist', 'special']):
            entities['appointment_type'] = AppointmentType.SPECIALIST

        # Extract time preferences
        if any(word in message_lower for word in ['morning', 'am', 'early']):
            entities['time_preference'] = 'morning'
        elif any(word in message_lower for word in ['afternoon', 'pm']):
            entities['time_preference'] = 'afternoon'
        elif any(word in message_lower for word in ['evening', 'late']):
            entities['time_preference'] = 'evening'

        # Extract date references
        if 'today' in message_lower:
            entities['preferred_date'] = datetime.now().strftime("%Y-%m-%d")
        elif 'tomorrow' in message_lower:
            entities['preferred_date'] = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        elif 'next week' in message_lower:
            entities['date_range'] = 'next_week'
        elif 'this week' in message_lower:
            entities['date_range'] = 'this_week'

        # Extract email
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        emails = re.findall(email_pattern, message)
        if emails:
            entities['email'] = emails[0]

        # Extract phone
        phone_pattern = r'(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'
        phones = re.findall(phone_pattern, message)
        if phones:
            entities['phone'] = ''.join(phones[0]) if isinstance(phones[0], tuple) else phones[0]

        return entities

    def _is_faq_query(self, message: str) -> bool:
        """Determine if message is an FAQ query"""
        faq_keywords = [
            'insurance', 'accept', 'cost', 'price', 'payment',
            'hours', 'open', 'closed', 'location', 'address',
            'parking', 'directions', 'bring', 'documents',
            'cancel', 'reschedule', 'policy', 'covid', 'mask',
            'what', 'how', 'where', 'when', 'do you'
        ]

        message_lower = message.lower()
        return any(keyword in message_lower for keyword in faq_keywords)

    def _handle_faq(self, question: str) -> str:
        """Handle FAQ query using RAG"""
        # Query the FAQ system
        results = self.faq_rag.query(question, n_results=2)

        if not results:
            return "I don't have specific information about that. For detailed information, please call our office at (555) 123-4567."

        # Prepare context from results
        context = "\n\n".join([r['content'] for r in results])

        # Generate answer using LLM
        prompt = FAQ_CONTEXT_PROMPT.format(
            context=context,
            question=question
        )

        response = self.client.chat.completions.create(
            model=self.llm_model,
            messages=[
                {"role": "system",
                 "content": "You are a helpful medical office assistant. Answer based only on the provided information."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=300
        )

        return response.choices[0].message.content

    def _determine_next_action(
            self,
            message: str,
            state: AgentState,
            conversation_history: List[ChatMessage]
    ) -> Dict[str, Any]:
        """Determine what action to take next"""

        message_lower = message.lower()

        # Check for booking intent
        booking_keywords = ['book', 'schedule', 'appointment', 'see doctor', 'visit']
        is_booking = any(keyword in message_lower for keyword in booking_keywords)

        # Check for FAQ intent
        is_faq = self._is_faq_query(message)

        # Determine action based on state and intent
        if state.phase == "greeting":
            if is_faq:
                return {"action": "faq", "next_phase": "greeting"}
            else:
                return {"action": "understand_needs", "next_phase": "understanding"}

        elif state.phase == "understanding":
            if is_faq:
                return {"action": "faq", "next_phase": "understanding"}

            # Check if we have enough info to show slots
            if state.appointment_type:
                return {"action": "show_slots", "next_phase": "slot_recommendation"}
            else:
                return {"action": "understand_needs", "next_phase": "understanding"}

        elif state.phase == "slot_recommendation":
            if is_faq:
                return {"action": "faq", "next_phase": "slot_recommendation"}

            # Check if user selected a slot
            if any(word in message_lower for word in ['yes', 'that works', 'book', 'confirm', 'sounds good']):
                return {"action": "collect_info", "next_phase": "booking"}
            elif any(word in message_lower for word in ['no', 'different', 'other', 'none']):
                return {"action": "show_alternative_slots", "next_phase": "slot_recommendation"}
            else:
                return {"action": "clarify_selection", "next_phase": "slot_recommendation"}

        elif state.phase == "booking":
            if is_faq:
                return {"action": "faq", "next_phase": "booking"}

            # Check if we have all required info
            patient_info = state.patient_info or {}
            if all(k in patient_info for k in ['name', 'email', 'phone']):
                return {"action": "confirm_booking", "next_phase": "confirmed"}
            else:
                return {"action": "collect_info", "next_phase": "booking"}

        elif state.phase == "confirmed":
            if is_booking:
                return {"action": "new_booking", "next_phase": "greeting"}
            elif is_faq:
                return {"action": "faq", "next_phase": "confirmed"}
            else:
                return {"action": "end", "next_phase": "confirmed"}

        return {"action": "continue", "next_phase": state.phase}

    def _generate_response(
            self,
            message: str,
            state: AgentState,
            conversation_history: List[ChatMessage],
            action: Dict[str, Any]
    ) -> str:
        """Generate response using LLM"""

        # Build context
        context_parts = [SYSTEM_PROMPT]

        # Add state information
        state_info = f"\nCURRENT STATE:\n"
        state_info += f"- Phase: {state.phase}\n"
        if state.appointment_type:
            state_info += f"- Appointment Type: {state.appointment_type.value}\n"
        if state.preferred_date:
            state_info += f"- Preferred Date: {state.preferred_date}\n"
        if state.patient_info:
            state_info += f"- Patient Info Collected: {', '.join(state.patient_info.keys())}\n"

        context_parts.append(state_info)

        # Add conversation history (last 10 messages)
        if conversation_history:
            history_text = "\nCONVERSATION HISTORY:\n"
            for msg in conversation_history[-10:]:
                history_text += f"{msg.role.upper()}: {msg.content}\n"
            context_parts.append(history_text)

        # Add action context
        action_context = f"\nNEXT ACTION: {action['action']}\n"
        context_parts.append(action_context)

        # Build messages for LLM
        system_content = "\n".join(context_parts)

        messages = [
            {"role": "system", "content": system_content},
            {"role": "user", "content": message}
        ]

        # Generate response
        response = self.client.chat.completions.create(
            model=self.llm_model,
            messages=messages,
            temperature=0.8,
            max_tokens=500
        )

        return response.choices[0].message.content

    def process_message(
            self,
            message: str,
            session_id: str
    ) -> Dict[str, Any]:
        """Process user message and return response"""

        # Get session
        session = self._get_or_create_session(session_id)
        state = session["state"]
        conversation_history = session["conversation_history"]

        # Add user message to history
        user_msg = ChatMessage(
            role="user",
            content=message,
            timestamp=datetime.now()
        )
        conversation_history.append(user_msg)

        # Extract entities
        entities = self._extract_entities(message, state)

        # Update state with entities
        if entities:
            state_updates = {k: v for k, v in entities.items()
                             if hasattr(state, k)}
            if state_updates:
                self._update_session_state(session_id, state_updates)
                state = session["state"]

        # Check if this is an FAQ
        if self._is_faq_query(message) and state.phase != "greeting":
            faq_response = self._handle_faq(message)

            # Add FAQ response
            assistant_msg = ChatMessage(
                role="assistant",
                content=faq_response + "\n\nNow, let's continue with your appointment...",
                timestamp=datetime.now()
            )
            conversation_history.append(assistant_msg)

            response = faq_response + "\n\nNow, let's continue with your appointment..."
        else:
            # Determine next action
            action = self._determine_next_action(message, state, conversation_history)

            # Execute action and generate response
            if action["action"] == "faq":
                response = self._handle_faq(message)
            elif action["action"] == "show_slots":
                response = self._show_available_slots(state, session_id)
            elif action["action"] == "confirm_booking":
                response = self._confirm_and_book(state, session_id)
            else:
                response = self._generate_response(
                    message, state, conversation_history, action
                )

            # Update phase
            self._update_session_state(
                session_id,
                {"phase": action["next_phase"]}
            )

        # Add assistant response to history
        assistant_msg = ChatMessage(
            role="assistant",
            content=response,
            timestamp=datetime.now()
        )
        conversation_history.append(assistant_msg)

        return {
            "response": response,
            "session_id": session_id,
            "state": session["state"].dict()
        }

    def _show_available_slots(
            self,
            state: AgentState,
            session_id: str
    ) -> str:
        """Show available appointment slots"""

        if not state.appointment_type:
            return "I need to know what type of appointment you need first. Is this a general consultation, follow-up, physical exam, or specialist consultation?"

        # Determine date to check
        if state.preferred_date:
            check_date = state.preferred_date
        else:
            # Default to tomorrow
            check_date = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

        # Get available slots
        time_pref = state.context.get('time_preference') if state.context else None
        slots = self.availability_tool.get_available_slots(
            check_date,
            state.appointment_type,
            time_pref
        )

        if not slots:
            # Try next few days
            for i in range(1, 8):
                next_date = (datetime.now() + timedelta(days=i)).strftime("%Y-%m-%d")
                slots = self.availability_tool.get_available_slots(
                    next_date,
                    state.appointment_type,
                    time_pref
                )
                if slots:
                    check_date = next_date
                    break

        if not slots:
            return "I apologize, but I don't see any available slots in the next week. Would you like me to check a different time period, or you can call our office at (555) 123-4567 for more options."

        # Format slots for display
        formatted_slots = self.availability_tool.format_slots_for_display(slots, limit=5)

        # Store slots in context
        self._update_session_state(
            session_id,
            {"context": {"available_slots": [s.dict() for s in slots[:5]]}}
        )

        response = f"Great! I have several available times for your {state.appointment_type.value.replace('_', ' ')}:\n\n"
        response += formatted_slots
        response += "\n\nWhich of these works best for you?"

        return response

    def _confirm_and_book(
            self,
            state: AgentState,
            session_id: str
    ) -> str:

        session = self._get_or_create_session(session_id)
        patient_info = state.patient_info or {}

        # Validate we have all required info
        is_valid, error_msg = self.booking_tool.validate_booking_data(
            patient_info.get('name'),
            patient_info.get('email'),
            patient_info.get('phone'),
            state.preferred_date,
            state.selected_slot.get('start_time') if state.selected_slot else None,
            state.appointment_type.value if state.appointment_type else None
        )

        if not is_valid:
            return f"Before I can book your appointment, I need: {error_msg}"

        try:
            # Book the appointment
            booking = self.booking_tool.book_appointment(
                appointment_type=state.appointment_type.value,
                date=state.preferred_date,
                start_time=state.selected_slot['start_time'],
                patient_name=patient_info['name'],
                patient_email=patient_info['email'],
                patient_phone=patient_info['phone'],
                reason=state.reason_for_visit or "General consultation"
            )
            # Format confirmation
            confirmation = self.booking_tool.format_confirmation(booking)

            return confirmation + "\n\nIs there anything else I can help you with?"

        except Exception as e:
            return f"I apologize, but there was an error booking your appointment: {str(e)}. Please try again or call our office at (555) 123-4567."