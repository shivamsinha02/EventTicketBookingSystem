
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.bookings import event_booking_router, router as bookings_router
from app.api.events import router as events_router


app = FastAPI(title="Event Ticket Booking System")

frontend_url = os.getenv("FRONTEND_URL", "")

allowed_origins = [
    origin.strip()
    for origin in frontend_url.split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(events_router)
app.include_router(bookings_router)

app.include_router(auth_router, prefix="/api")
app.include_router(events_router, prefix="/api")
app.include_router(bookings_router, prefix="/api")
app.include_router(event_booking_router, prefix="/api")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
