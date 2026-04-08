import logging
from sqlalchemy import Column, Integer, String, Date, DateTime, ForeignKey, Boolean, Float, text
from sqlalchemy.orm import relationship
from database import Base, engine
from sqlalchemy.sql import func

# Set up logging for schema updates
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class Equipment(Base):
    __tablename__ = "equipment"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100))
    category = Column(String(50))
    brand = Column(String(100), nullable=True)
    is_portable = Column(Boolean, default=True)
    purchase_date = Column(Date, nullable=True)
    status = Column(String(50), default="Available")
    usage_hours = Column(Integer, default=0)
    
    # NEW: Tracks actual usage hours from completed bookings
    current_usage_hours = Column(Float, default=0.0)

    location = relationship("Location", back_populates="equipment", uselist=False)
    bookings = relationship("BookingEquipment", back_populates="equipment")
    booking_locations = relationship("BookingLocation", back_populates="equipment")

    @property
    def realtime_status(self):
        from datetime import datetime
        
        # Rule 1: Maintenance overrides
        if self.status == "Under Maintenance" or (self.current_usage_hours or 0) >= (self.usage_hours or 1):
            return "Under Maintenance"
            
        # Rule 2: Active bookings override availability
        has_active = False
        current_time = datetime.now()
        
        # Check loaded bookings (avoids n+1 if joinedload is used)
        if self.bookings:
            for be in self.bookings:
                b = be.booking
                if b and b.start_time and b.end_time and b.status in ("Pending", "Active"):
                    if b.start_time <= current_time <= b.end_time:
                        has_active = True
                        break
                        
        return "In Use" if has_active else "Available"


class Location(Base):
    """Static location table - default/permanent location of equipment"""
    __tablename__ = "location"

    id = Column(Integer, primary_key=True, index=True)
    equipment_id = Column(Integer, ForeignKey("equipment.id"))

    floor = Column(Integer, nullable=True)
    ward = Column(String(100))
    room_no = Column(String(50))

    equipment = relationship("Equipment", back_populates="location")


class Booking(Base):
    __tablename__ = "booking"

    id = Column(Integer, primary_key=True, index=True)

    doctor_name = Column(String(100))
    purpose = Column(String(200))
    priority = Column(String(50))

    booking_date = Column(Date)
    start_time = Column(DateTime)
    end_time = Column(DateTime)

    notes = Column(String(500), nullable=True)

    status = Column(String(50), default="Pending")  
    # Pending → Active → Completed / Rejected

    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    equipments = relationship("BookingEquipment", back_populates="booking")
    booking_locations = relationship("BookingLocation", back_populates="booking")


class BookingEquipment(Base):
    """Junction table for many-to-many relationship between Booking and Equipment"""
    __tablename__ = "booking_equipment"

    id = Column(Integer, primary_key=True, index=True)

    booking_id = Column(Integer, ForeignKey("booking.id"))
    equipment_id = Column(Integer, ForeignKey("equipment.id"))

    booking = relationship("Booking", back_populates="equipments")
    equipment = relationship("Equipment", back_populates="bookings")


class BookingLocation(Base):
    """
    Stores location details for equipment during active bookings.
    When equipment is booked, the user-provided location is stored here.
    This allows tracking where equipment will be during the booking.
    When booking becomes active (start_time reached), location table updates.
    """
    __tablename__ = "booking_location"

    id = Column(Integer, primary_key=True, index=True)

    booking_id = Column(Integer, ForeignKey("booking.id"), nullable=False)
    equipment_id = Column(Integer, ForeignKey("equipment.id"), nullable=False)

    # Location details provided by user during booking
    ward = Column(String(100))
    floor = Column(Integer, nullable=True)
    room_no = Column(String(50))

    # Track if this location has been applied to static table
    applied_to_static = Column(Boolean, default=False)

    # When location was recorded
    created_at = Column(DateTime, server_default=func.now())
    # When location was applied to static location table
    applied_at = Column(DateTime, nullable=True)

    booking = relationship("Booking", back_populates="booking_locations")
    equipment = relationship("Equipment", back_populates="booking_locations")

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    password_hash = Column(String(200), nullable=False)
    role = Column(String(20), default="Doctor") # "Admin" or "Doctor"
    
    first_name = Column(String(50))
    last_name = Column(String(50))
    reg_no = Column(String(50), nullable=True)
    department = Column(String(50), nullable=True)
    specialty = Column(String(50), nullable=True)

    is_active = Column(Boolean, default=True)
    is_approved = Column(Boolean, default=False) # Requires admin approval for doctors
    created_at = Column(DateTime, server_default=func.now())

def sync_db_schema():
    """Manually add missing columns to existing tables without migration tools like Alembic."""
    # Create tables if they don't exist (handles new 'users' table)
    Base.metadata.create_all(bind=engine)
    
    with engine.connect() as conn:
        logger.info("Checking for missing columns in 'equipment' table...")
        
        columns_to_add = [
            ("brand", "VARCHAR(100) NULL"),
            ("is_portable", "BOOLEAN DEFAULT TRUE"),
            ("purchase_date", "DATE NULL"),
            ("current_usage_hours", "FLOAT DEFAULT 0.0")
        ]
        
        for col_name, col_type in columns_to_add:
            try:
                # Attempt to add column
                conn.execute(text(f"ALTER TABLE equipment ADD COLUMN {col_name} {col_type}"))
                conn.commit()
                logger.info(f"Successfully added column '{col_name}'.")
            except Exception as e:
                # Catch "duplicate column" errors
                err_str = str(e).lower()
                if "duplicate" in err_str or "already exists" in err_str:
                    logger.debug(f"Column '{col_name}' already exists.")
                else:
                    logger.error(f"Error adding '{col_name}': {e}")
        
        # --- NEW: Add columns to 'booking' table ---
        logger.info("Checking for missing columns in 'booking' table...")
        booking_columns = [
            ("user_id", "INTEGER NULL REFERENCES users(id)")
        ]
        for col_name, col_type in booking_columns:
            try:
                conn.execute(text(f"ALTER TABLE booking ADD COLUMN {col_name} {col_type}"))
                conn.commit()
                logger.info(f"Successfully added column '{col_name}' to 'booking'.")
            except Exception as e:
                err_str = str(e).lower()
                if "duplicate" in err_str or "already exists" in err_str:
                    logger.debug(f"Column '{col_name}' already exists in 'booking'.")
                else:
                    logger.error(f"Error adding '{col_name}' to 'booking': {e}")

        logger.info("Schema synchronization complete.")

if __name__ == "__main__":
    # Create tables if they don't exist
    Base.metadata.create_all(bind=engine)
    # Sync columns for existing tables
    sync_db_schema()