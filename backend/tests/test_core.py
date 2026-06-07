from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from datetime import date, time, timedelta

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import Base
from app import models
from app.services.reservation_service import ReservationService

SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)

def setup_module(module):
    db = TestingSessionLocal()
    # Seed data for tests
    user = models.User(id=1, full_name="Test User", email="test@test.com", password_hash="test", role="user")
    db.add(user)
    
    vehicle = models.Vehicle(owner_id=1, plate="TEST-123", model="Test", color="Test")
    db.add(vehicle)
    
    spot = models.Spot(id=1, number="A01", zone="A", status="free")
    db.add(spot)
    
    db.commit()
    db.close()

def teardown_module(module):
    Base.metadata.drop_all(bind=engine)
    if os.path.exists("./test.db"):
        try:
            os.remove("./test.db")
        except:
            pass

def test_check_availability():
    db = TestingSessionLocal()
    service = ReservationService(db)
    
    res_date = date.today()
    start = time(9, 0)
    end = time(11, 0)
    
    # Should be available initially
    assert service.check_availability(1, res_date, start, end) == True

def test_create_reservation_success():
    db = TestingSessionLocal()
    service = ReservationService(db)
    
    res_date = date.today()
    start = time(9, 0)
    end = time(11, 0)
    
    # Create reservation
    res = service.create_reservation(1, 1, res_date, start, end)
    assert res is not None
    assert res.status == "pending"
    assert res.code is not None

def test_create_reservation_conflict():
    db = TestingSessionLocal()
    service = ReservationService(db)
    
    res_date = date.today()
    start = time(10, 0) # Overlaps with previous 9:00 - 11:00
    end = time(12, 0)
    
    try:
        service.create_reservation(1, 1, res_date, start, end)
        assert False, "Should have raised ValueError due to conflict"
    except ValueError as e:
        assert str(e) == "El puesto no está disponible en este horario."
