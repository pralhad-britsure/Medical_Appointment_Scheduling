from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
import os
from pathlib import Path

# Load environment variables
load_dotenv()

# Import routers
from backend.api.chat import router as chat_router
from backend.api.calendly_integration import CalendlyIntegration
from backend.models.schemas import AvailabilityRequest, AvailabilityResponse

# Create FastAPI app
app = FastAPI(
    title="Medical Appointment Scheduling Agent",
    description="Intelligent conversational agent for scheduling medical appointments",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(chat_router, prefix="/api", tags=["chat"])

# Initialize Calendly integration
calendly = CalendlyIntegration(use_mock=True)


# Calendly endpoints
@app.get(
    "/api/calendly/availability",
    response_model=AvailabilityResponse,
    tags=["calendly"]
)
async def get_availability(
        date: str,
        appointment_type: str
):
    try:
        from backend.models.schemas import AppointmentType

        # Convert appointment type
        appt_type = AppointmentType(appointment_type)

        # Get availability
        slots = calendly.get_availability(date, appt_type)

        return AvailabilityResponse(
            date=date,
            available_slots=slots,
            appointment_type=appointment_type
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting availability: {str(e)}")


@app.post("/api/calendly/book", tags=["calendly"])
async def book_appointment(request: dict):
    try:
        from backend.models.schemas import BookingRequest

        booking_request = BookingRequest(**request)
        booking = calendly.book_appointment(booking_request)

        return booking.dict()

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error booking appointment: {str(e)}")


@app.delete("/api/calendly/cancel/{booking_id}", tags=["calendly"])
async def cancel_appointment(booking_id: str):
    try:
        success = calendly.cancel_appointment(booking_id)

        if success:
            return {"message": "Appointment cancelled successfully", "booking_id": booking_id}
        else:
            raise HTTPException(status_code=404, detail="Booking not found")

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error cancelling appointment: {str(e)}")


@app.get("/api/calendly/booking/{booking_id}", tags=["calendly"])
async def get_booking(booking_id: str):
    try:
        booking = calendly.get_booking(booking_id)

        if booking:
            return booking
        else:
            raise HTTPException(status_code=404, detail="Booking not found")

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving booking: {str(e)}")


# Exception handlers
@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    return JSONResponse(
        status_code=500,
        content={
            "detail": "An internal error occurred",
            "error": str(exc)
        }
    )


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("BACKEND_PORT", 8000))

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=port,
        reload=True
    )