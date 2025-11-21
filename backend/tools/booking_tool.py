from typing import Dict, Optional
from backend.api.calendly_integration import CalendlyIntegration
from backend.models.schemas import (
    BookingRequest, BookingResponse,
    PatientInfo, AppointmentType
)


class BookingTool:
    def __init__(self, calendly: CalendlyIntegration):
        self.calendly = calendly

    def book_appointment(
            self,
            appointment_type: str,
            date: str,
            start_time: str,
            patient_name: str,
            patient_email: str,
            patient_phone: str,
            reason: str
    ) -> BookingResponse:
        """
        Book an appointment

        Args:
            appointment_type: Type of appointment
            date: Date in YYYY-MM-DD format
            start_time: Start time in HH:MM format
            patient_name: Patient's full name
            patient_email: Patient's email
            patient_phone: Patient's phone number
            reason: Reason for visit

        Returns:
            BookingResponse with confirmation details
        """
        try:
            # Create patient info
            patient = PatientInfo(
                name=patient_name,
                email=patient_email,
                phone=patient_phone,
                reason=reason
            )

            # Convert appointment type string to enum
            appt_type = AppointmentType(appointment_type)

            # Create booking request
            booking_request = BookingRequest(
                appointment_type=appt_type,
                date=date,
                start_time=start_time,
                patient=patient,
                reason=reason
            )

            # Book through Calendly
            response = self.calendly.book_appointment(booking_request)

            return response

        except ValueError as e:
            raise ValueError(f"Invalid booking data: {str(e)}")
        except Exception as e:
            raise Exception(f"Booking failed: {str(e)}")

    def cancel_appointment(self, booking_id: str) -> bool:
        """Cancel an appointment"""
        try:
            return self.calendly.cancel_appointment(booking_id)
        except Exception as e:
            print(f"Cancellation error: {e}")
            return False

    def get_booking_details(self, booking_id: str) -> Optional[Dict]:
        """Get details of a booking"""
        try:
            return self.calendly.get_booking(booking_id)
        except Exception as e:
            print(f"Error retrieving booking: {e}")
            return None

    def validate_booking_data(
            self,
            patient_name: Optional[str],
            patient_email: Optional[str],
            patient_phone: Optional[str],
            date: Optional[str],
            time: Optional[str],
            appointment_type: Optional[str]
    ) -> tuple[bool, str]:
        """
        Validate that all required booking data is present

        Returns:
            (is_valid, missing_fields_message)
        """
        missing = []

        if not patient_name:
            missing.append("patient name")
        if not patient_email:
            missing.append("email address")
        if not patient_phone:
            missing.append("phone number")
        if not date:
            missing.append("appointment date")
        if not time:
            missing.append("appointment time")
        if not appointment_type:
            missing.append("appointment type")

        if missing:
            fields = ", ".join(missing)
            return False, f"Missing required information: {fields}"

        return True, ""

    def format_confirmation(self, booking: BookingResponse) -> str:
        """Format booking confirmation for display"""
        from datetime import datetime

        # Parse date
        date_obj = datetime.strptime(booking.date, "%Y-%m-%d")
        date_formatted = date_obj.strftime("%A, %B %d, %Y")

        # Parse time
        time_obj = datetime.strptime(booking.start_time, "%H:%M")
        time_formatted = time_obj.strftime("%I:%M %p").lstrip('0')

        # Format appointment type
        appt_type_formatted = booking.appointment_type.replace('_', ' ').title()

        confirmation = f"""
✓ Appointment Confirmed!

Confirmation Code: {booking.confirmation_code}
Booking ID: {booking.booking_id}

Date: {date_formatted}
Time: {time_formatted}
Type: {appt_type_formatted}
Duration: {booking.end_time}

Patient: {booking.patient_name}
Email: {booking.patient_email}
Phone: {booking.patient_phone}

You will receive a confirmation email shortly at {booking.patient_email}.

Please arrive 10-15 minutes early for check-in.
        """.strip()

        return confirmation