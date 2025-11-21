from datetime import datetime, timedelta
from typing import List, Dict, Optional
from backend.api.calendly_integration import CalendlyIntegration
from backend.models.schemas import AppointmentType, TimeSlot


class AvailabilityTool:
    def __init__(self, calendly: CalendlyIntegration):
        self.calendly = calendly

    def get_available_slots(
            self,
            date: str,
            appointment_type: AppointmentType,
            preference: Optional[str] = None
    ) -> List[TimeSlot]:
        """
        Get available slots for a specific date and appointment type

        Args:
            date: Date in YYYY-MM-DD format
            appointment_type: Type of appointment
            preference: Time preference (morning, afternoon, evening)

        Returns:
            List of available time slots
        """
        try:
            # Get all slots for the date
            all_slots = self.calendly.get_availability(date, appointment_type)

            # Filter by availability
            available_slots = [slot for slot in all_slots if slot.available]

            # Filter by preference if provided
            if preference:
                available_slots = self._filter_by_preference(
                    available_slots,
                    preference
                )

            return available_slots

        except Exception as e:
            print(f"Error getting availability: {e}")
            return []

    def _filter_by_preference(
            self,
            slots: List[TimeSlot],
            preference: str
    ) -> List[TimeSlot]:
        """Filter slots by time preference"""
        preference = preference.lower()

        filtered = []
        for slot in slots:
            hour = int(slot.start_time.split(':')[0])

            if preference in ['morning', 'am']:
                if 8 <= hour < 12:
                    filtered.append(slot)
            elif preference in ['afternoon', 'pm']:
                if 12 <= hour < 17:
                    filtered.append(slot)
            elif preference == 'evening':
                if 17 <= hour < 20:
                    filtered.append(slot)
            else:
                filtered.append(slot)

        return filtered

    def get_next_available_date(
            self,
            appointment_type: AppointmentType,
            start_date: Optional[str] = None,
            max_days: int = 30
    ) -> Optional[str]:
        """Find the next date with available slots"""

        if start_date:
            current_date = datetime.strptime(start_date, "%Y-%m-%d")
        else:
            current_date = datetime.now()

        for i in range(max_days):
            check_date = current_date + timedelta(days=i)
            date_str = check_date.strftime("%Y-%m-%d")

            slots = self.get_available_slots(date_str, appointment_type)
            if slots:
                return date_str

        return None

    def get_slots_for_week(
            self,
            start_date: str,
            appointment_type: AppointmentType
    ) -> Dict[str, List[TimeSlot]]:
        """Get available slots for a week"""

        start = datetime.strptime(start_date, "%Y-%m-%d")
        week_slots = {}

        for i in range(7):
            date = start + timedelta(days=i)
            date_str = date.strftime("%Y-%m-%d")

            slots = self.get_available_slots(date_str, appointment_type)
            if slots:
                week_slots[date_str] = slots

        return week_slots

    def format_slots_for_display(
            self,
            slots: List[TimeSlot],
            limit: int = 5
    ) -> str:
        """Format slots for user-friendly display"""

        if not slots:
            return "No available slots found."

        # Limit number of slots shown
        display_slots = slots[:limit]

        formatted = []
        for slot in display_slots:
            # Parse the date and time
            date_obj = datetime.strptime(slot.date, "%Y-%m-%d")
            day_name = date_obj.strftime("%A")
            date_formatted = date_obj.strftime("%B %d")

            # Convert 24-hour to 12-hour format
            time_obj = datetime.strptime(slot.start_time, "%H:%M")
            time_formatted = time_obj.strftime("%I:%M %p").lstrip('0')

            formatted.append(
                f"- {day_name}, {date_formatted} at {time_formatted}"
            )

        return "\n".join(formatted)