from pydantic import BaseModel
from datetime import date, datetime
from typing import Optional, List


class EquipmentCreate(BaseModel):
    name: str
    category: str
    purchase_date: Optional[date] = None
    status: str = "Available"
    usage_hours: Optional[int] = 0

    floor: Optional[int] = None
    ward: Optional[str] = None
    room_no: Optional[str] = None


class EquipmentResponse(BaseModel):
    id: int
    name: str
    category: str
    purchase_date: Optional[date]
    status: str
    usage_hours: int
    current_usage_hours: float  # NEW: Current usage hours from bookings

    class Config:
        orm_mode = True


class BookingCreate(BaseModel):
    doctor_name: str
    purpose: str
    priority: str
    booking_date: date
    start_time: str
    end_time: str
    equipment_ids: List[int]
    notes: Optional[str]


class BookingResponse(BaseModel):
    id: int
    doctor_name: str
    purpose: str
    priority: str
    booking_date: date
    start_time: datetime
    end_time: datetime
    notes: Optional[str]
    status: str

    class Config:
        orm_mode = True