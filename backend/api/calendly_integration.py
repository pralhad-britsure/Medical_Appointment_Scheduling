import json
import os
from datetime import datetime, timedelta, time as dt_time
from typing import List, Dict, Optional
import random
import string
from pathlib import Path

from backend.models.schemas import (
    AppointmentType, TimeSlot, BookingRequest,
    BookingResponse, AppointmentDurations
)


class CalendlyIntegration:
    def __init__(self, use_mock: bool = True):
        self.use_mock = use_mock
        self.data_path = Path(__file__).parent.parent.parent / "data"
        self.schedule_file = self.data_path / "doctor_schedule.json"
        self.bookings_file = self.data_path / "bookings.json"

        # Load doctor schedule
        with open(self.schedule_file, 'r') as f:
            self.schedule = json.load(f)

        # Initialize bookings storage
        if not self.bookings_file.exists():
            with open(self.bookings_file, 'w') as f:
                json.dump([], f)

        self.bookings = self._load_bookings()

    def _load_bookings(self) -> List[Dict]:
        """Load existing bookings from file"""
        try:
            with open(self.bookings_file, 'r') as f:
                return json.load(f)
        except:
            return []

    def _save_bookings(self):
        """Save bookings to file"""
        with open(self.bookings_file, 'w') as f:
            json.dump(self.bookings, f, indent=2)

    def _generate_confirmation_code(self) -> str:
        """Generate random confirmation code"""
        return ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))

    def _generate_booking_id(self) -> str:
        """Generate booking ID"""
        date_str = datetime.now().strftime("%Y%m")
        num = len(self.bookings) + 1
        return f"APPT-{date_str}-{num:03d}"

    def _is_working_day(self, date_obj: datetime) -> bool:
        """Check if given date is a working day"""
        day_name = date_obj.strftime("%A").lower()

        # Check if it's a blocked date
        date_str = date_obj.strftime("%Y-%m-%d")
        if date_str in self.schedule.get("blocked_dates", []):
            return False

        # Check if working hours exist for this day
        working_hours = self.schedule.get("working_hours", {}).get(day_name)
        return working_hours is not None

    def _get_working_hours(self, date_obj: datetime) -> Optional[Dict[str, str]]:
        """Get working hours for a specific date"""
        day_name = date_obj.strftime("%A").lower()
        return self.schedule.get("working_hours", {}).get(day_name)

    def _parse_time(self, time_str: str) -> dt_time:
        """Parse time string to time object"""
        return datetime.strptime(time_str, "%H:%M").time()

    def _time_to_str(self, time_obj: dt_time) -> str:
        """Convert time object to string"""
        return time_obj.strftime("%H:%M")

    def _is_slot_booked(self, date: str, start_time: str, duration: int) -> bool:
        """Check if a time slot is already booked"""
        start_dt = datetime.strptime(f"{date} {start_time}", "%Y-%m-%d %H:%M")
        end_dt = start_dt + timedelta(minutes=duration)

        for booking in self.bookings:
            if booking['date'] != date:
                continue

            booking_start = datetime.strptime(
                f"{booking['date']} {booking['start_time']}",
                "%Y-%m-%d %H:%M"
            )
            booking_end = datetime.strptime(
                f"{booking['date']} {booking['end_time']}",
                "%Y-%m-%d %H:%M"
            )

            # Check for overlap
            if (start_dt < booking_end and end_dt > booking_start):
                return True

        return False

    def _is_break_time(self, time_obj: dt_time) -> bool:
        """Check if time falls during break"""
        break_times = self.schedule.get("break_times", {})

        for break_period in break_times.values():
            break_start = self._parse_time(break_period["start"])
            break_end = self._parse_time(break_period["end"])

            if break_start <= time_obj < break_end:
                return True

        return False

    def get_availability(
            self,
            date: str,
            appointment_type: AppointmentType
    ) -> List[TimeSlot]:
        """Get available time slots for a specific date and appointment type"""

        date_obj = datetime.strptime(date, "%Y-%m-%d")

        # Check if it's a working day
        if not self._is_working_day(date_obj):
            return []

        # Get working hours
        working_hours = self._get_working_hours(date_obj)
        if not working_hours:
            return []

        # Get appointment duration
        duration = AppointmentDurations.DURATIONS[appointment_type]

        # Generate time slots
        start_time = self._parse_time(working_hours["start"])
        end_time = self._parse_time(working_hours["end"])

        slots = []
        current_time = datetime.combine(date_obj.date(), start_time)
        end_datetime = datetime.combine(date_obj.date(), end_time)

        while current_time + timedelta(minutes=duration) <= end_datetime:
            slot_start = current_time.time()
            slot_end = (current_time + timedelta(minutes=duration)).time()

            # Check if slot is during break time
            if self._is_break_time(slot_start):
                current_time += timedelta(minutes=15)
                continue

            # Check if slot is booked
            is_available = not self._is_slot_booked(
                date,
                self._time_to_str(slot_start),
                duration
            )

            # Don't show past slots for today
            now = datetime.now()
            slot_datetime = datetime.combine(date_obj.date(), slot_start)
            if date_obj.date() == now.date() and slot_datetime <= now:
                current_time += timedelta(minutes=15)
                continue

            slots.append(TimeSlot(
                start_time=self._time_to_str(slot_start),
                end_time=self._time_to_str(slot_end),
                available=is_available,
                date=date
            ))

            current_time += timedelta(minutes=15)

        return slots

    def book_appointment(self, booking_request: BookingRequest) -> BookingResponse:
        """Book an appointment"""

        # Verify slot is still available
        duration = AppointmentDurations.DURATIONS[booking_request.appointment_type]

        if self._is_slot_booked(
                booking_request.date,
                booking_request.start_time,
                duration
        ):
            raise ValueError("Time slot is no longer available")

        # Calculate end time
        start_dt = datetime.strptime(
            f"{booking_request.date} {booking_request.start_time}",
            "%Y-%m-%d %H:%M"
        )
        end_dt = start_dt + timedelta(minutes=duration)

        # Create booking
        booking_id = self._generate_booking_id()
        confirmation_code = self._generate_confirmation_code()

        booking = {
            "booking_id": booking_id,
            "confirmation_code": confirmation_code,
            "status": "confirmed",
            "appointment_type": booking_request.appointment_type.value,
            "date": booking_request.date,
            "start_time": booking_request.start_time,
            "end_time": end_dt.strftime("%H:%M"),
            "patient_name": booking_request.patient.name,
            "patient_email": booking_request.patient.email,
            "patient_phone": booking_request.patient.phone,
            "reason": booking_request.reason,
            "created_at": datetime.now().isoformat()
        }

        # Save booking
        self.bookings.append(booking)
        self._save_bookings()

        return BookingResponse(**booking)

    def cancel_appointment(self, booking_id: str) -> bool:
        """Cancel an appointment"""
        for i, booking in enumerate(self.bookings):
            if booking['booking_id'] == booking_id:
                self.bookings[i]['status'] = 'cancelled'
                self._save_bookings()
                return True
        return False

    def get_booking(self, booking_id: str) -> Optional[Dict]:
        """Get booking details"""
        for booking in self.bookings:
            if booking['booking_id'] == booking_id:
                return booking
        return None
