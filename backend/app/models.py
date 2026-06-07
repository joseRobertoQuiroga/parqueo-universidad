from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Date, Time, JSON, LargeBinary
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), default="user") # user, admin, guard, authority
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    vehicles = relationship("Vehicle", back_populates="owner")
    reservations = relationship("Reservation", back_populates="user")

class Vehicle(Base):
    __tablename__ = "vehicles"
    
    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(Integer, ForeignKey("users.id"))
    plate = Column(String(20), unique=True, nullable=False)
    model = Column(String(100))
    color = Column(String(50))
    
    owner = relationship("User", back_populates="vehicles")

class Spot(Base):
    __tablename__ = "spots"
    
    id = Column(Integer, primary_key=True, index=True)
    number = Column(String(10), unique=True, nullable=False)
    zone = Column(String(10)) # A, B, C
    status = Column(String(20), default="free") # free, occupied, reserved
    spot_type = Column(String(20), default="normal") # normal, disabled, authority
    
    reservations = relationship("Reservation", back_populates="spot")

class Reservation(Base):
    __tablename__ = "reservations"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    spot_id = Column(Integer, ForeignKey("spots.id"))
    date = Column(Date, nullable=False)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    status = Column(String(20), default="pending") # pending, active, completed, cancelled
    code = Column(String(50), unique=True)
    
    user = relationship("User", back_populates="reservations")
    spot = relationship("Spot", back_populates="reservations")

class Fingerprint(Base):
    __tablename__ = "fingerprints"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    fp_data = Column(String(255), unique=True, nullable=False)
    finger_type = Column(String(20), default="right_index")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", backref="fingerprints")

class NfcCard(Base):
    __tablename__ = "nfc_cards"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    uid = Column(String(50), unique=True, nullable=False)
    label = Column(String(100), default="")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", backref="nfc_cards")

class TelegramLink(Base):
    __tablename__ = "telegram_links"

    id = Column(Integer, primary_key=True, index=True)
    chat_id = Column(Integer, unique=True, nullable=True, index=True)
    phone = Column(String(20), unique=True, nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    linked_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", backref="telegram_links")
