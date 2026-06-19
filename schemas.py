from pydantic import BaseModel
from typing import Optional, List
from enum import Enum


class Intent(str, Enum):
    BOOK = "book"
    CHECK = "check"
    ASK = "ask"
    REFUSE = "refuse"


class BookingResponse(BaseModel):
    intent: Intent
    success: bool
    slot_id: Optional[str] = None
    service: Optional[str] = None
    day: Optional[str] = None
    time: Optional[str] = None
    booking_ref: Optional[str] = None
    message: str


class CheckResponse(BaseModel):
    intent: Intent
    bookings: List[dict]
    message: str


class AskResponse(BaseModel):
    intent: Intent
    service: Optional[str] = None
    price_gbp: Optional[float] = None
    duration_min: Optional[int] = None
    message: str


class RefuseResponse(BaseModel):
    intent: Intent
    reason: str
    clarification: str


class AssistantResponse(BaseModel):
    """Wrapper for all response types"""
    intent: Intent
    data: dict
    message: str
