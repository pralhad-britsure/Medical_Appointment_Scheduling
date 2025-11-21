import pytest
from datetime import datetime, timedelta
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.agent.scheduling_agent import SchedulingAgent
from backend.models.schemas import AppointmentType
from backend.api.calendly_integration import CalendlyIntegration
from backend.rag.faq_rag import FAQRAG


@pytest.fixture
def agent():
    return SchedulingAgent()


@pytest.fixture
def calendly():
    return CalendlyIntegration(use_mock=True)


@pytest.fixture
def faq_rag():
    return FAQRAG()


class TestCalendlyIntegration:

    def test_get_availability(self, calendly):
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

        slots = calendly.get_availability(tomorrow, AppointmentType.GENERAL)

        assert isinstance(slots, list)
        assert len(slots) > 0

    def test_booking(self, calendly):
        from backend.models.schemas import BookingRequest, PatientInfo

        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

        # Get available slot
        slots = calendly.get_availability(tomorrow, AppointmentType.GENERAL)
        available_slot = next((s for s in slots if s.available), None)

        assert available_slot is not None

        # Book appointment
        patient = PatientInfo(
            name="John Doe",
            email="john@example.com",
            phone="+15550100"
        )

        booking_request = BookingRequest(
            appointment_type=AppointmentType.GENERAL,
            date=tomorrow,
            start_time=available_slot.start_time,
            patient=patient,
            reason="Test appointment"
        )

        booking = calendly.book_appointment(booking_request)

        assert booking.status == "confirmed"
        assert booking.booking_id is not None
        assert booking.confirmation_code is not None


class TestFAQRAG:

    def test_query_insurance(self, faq_rag):
        results = faq_rag.query("What insurance do you accept?")

        assert len(results) > 0
        assert any("insurance" in r['content'].lower() for r in results)

    def test_query_hours(self, faq_rag):
        results = faq_rag.query("What are your hours?")

        assert len(results) > 0
        assert any("hours" in r['content'].lower() for r in results)

    def test_query_parking(self, faq_rag):
        results = faq_rag.query("Where can I park?")

        assert len(results) > 0
        assert any("parking" in r['content'].lower() for r in results)


class TestSchedulingAgent:

    def test_greeting(self, agent):
        """Test initial greeting"""
        response = agent.process_message(
            "Hello",
            session_id="test_session_1"
        )

        assert "response" in response
        assert len(response["response"]) > 0

    def test_booking_flow(self, agent):
        session_id = "test_session_2"

        # Step 1: Initiate booking
        response1 = agent.process_message(
            "I need to schedule an appointment",
            session_id=session_id
        )
        assert "response" in response1

        # Step 2: Specify reason
        response2 = agent.process_message(
            "I need a general checkup",
            session_id=session_id
        )
        assert "response" in response2

        # Step 3: Specify time preference
        response3 = agent.process_message(
            "Tomorrow afternoon would be great",
            session_id=session_id
        )
        assert "response" in response3

    def test_faq_query(self, agent):
        """Test FAQ query"""
        response = agent.process_message(
            "What insurance do you accept?",
            session_id="test_session_3"
        )

        assert "response" in response
        assert len(response["response"]) > 0

    def test_context_switching(self, agent):
        """Test switching between booking and FAQ"""
        session_id = "test_session_4"

        # Start booking
        response1 = agent.process_message(
            "I want to book an appointment",
            session_id=session_id
        )
        assert "response" in response1

        # Ask FAQ
        response2 = agent.process_message(
            "What are your hours?",
            session_id=session_id
        )
        assert "response" in response2

        # Continue booking
        response3 = agent.process_message(
            "I need a consultation for headaches",
            session_id=session_id
        )
        assert "response" in response3


def test_conversation_example_1():
    """Test conversation example from requirements"""
    agent = SchedulingAgent()
    session_id = "example_1"

    messages = [
        "I need to see the doctor",
        "I've been having headaches",
        "General consultation is fine",
        "Afternoon if possible, sometime this week"
    ]

    responses = []
    for msg in messages:
        response = agent.process_message(msg, session_id)
        responses.append(response["response"])

    # Check that we got responses
    assert len(responses) == len(messages)
    assert all(len(r) > 0 for r in responses)


def test_conversation_example_2():
    """Test FAQ during booking"""
    agent = SchedulingAgent()
    session_id = "example_2"

    messages = [
        "I want to book an appointment",
        "Actually, first - what insurance do you accept?",
        "Yes, I have Blue Cross. Okay, I'd like to schedule a checkup"
    ]

    responses = []
    for msg in messages:
        response = agent.process_message(msg, session_id)
        responses.append(response["response"])

    # Check responses
    assert len(responses) == len(messages)

    # Insurance response should mention insurance
    assert "insurance" in responses[1].lower() or "blue cross" in responses[1].lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])