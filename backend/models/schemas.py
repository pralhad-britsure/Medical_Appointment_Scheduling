from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, date, time
from enum import Enum


class AppointmentType(str, Enum):
    GENERAL = "general_consultation"
    FOLLOWUP = "followup"
    PHYSICAL = "physical_exam"
    SPECIALIST = "specialist_consultation"


class AppointmentDurations:
    DURATIONS = {
        AppointmentType.GENERAL: 30,
        AppointmentType.FOLLOWUP: 15,
        AppointmentType.PHYSICAL: 45,
        AppointmentType.SPECIALIST: 60
    }


class TimeSlot(BaseModel):
    start_time: str
    end_time: str
    available: bool
    date: str


class PatientInfo(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    phone: str = Field(..., pattern=r'^\+?1?\d{9,15}$')
    reason: Optional[str] = None


class BookingRequest(BaseModel):
    appointment_type: AppointmentType
    date: str
    start_time: str
    patient: PatientInfo
    reason: str


class BookingResponse(BaseModel):
    booking_id: str
    status: str
    confirmation_code: str
    appointment_type: str
    date: str
    start_time: str
    end_time: str
    patient_name: str
    patient_email: str
    patient_phone: str
    reason: str


class ChatMessage(BaseModel):
    role: str  # 'user' or 'assistant'
    content: str
    timestamp: Optional[datetime] = None


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    conversation_history: Optional[List[ChatMessage]] = []


class ChatResponse(BaseModel):
    response: str
    session_id: str
    requires_action: Optional[str] = None
    action_data: Optional[Dict[str, Any]] = None


class AvailabilityRequest(BaseModel):
    date: str
    appointment_type: AppointmentType


class AvailabilityResponse(BaseModel):
    date: str
    available_slots: List[TimeSlot]
    appointment_type: str


class AgentState(BaseModel):
    phase: str = "greeting"
    appointment_type: Optional[AppointmentType] = None
    preferred_date: Optional[str] = None
    preferred_time: Optional[str] = None
    selected_slot: Optional[Dict[str, str]] = None
    patient_info: Optional[Dict[str, str]] = None
    reason_for_visit: Optional[str] = None
    context: Dict[str, Any] = {}
