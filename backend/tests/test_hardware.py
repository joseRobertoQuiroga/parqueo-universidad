from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import Base, get_db
from app import models
from app.main import app

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_hardware.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)

def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)

def setup_module(module):
    db = TestingSessionLocal()
    user = models.User(id=1, full_name="Juan Perez", email="juan@test.com", password_hash="x", role="user")
    db.add(user)
    vehicle = models.Vehicle(owner_id=1, plate="ABC-123", model="Sedan", color="Rojo")
    db.add(vehicle)
    nfc = models.NfcCard(id=1, uid="A1B2C3D4", user_id=1)
    db.add(nfc)
    spot = models.Spot(id=1, number="A01", zone="A", status="free")
    db.add(spot)
    db.commit()
    db.close()

def teardown_module(module):
    Base.metadata.drop_all(bind=engine)
    if os.path.exists("./test_hardware.db"):
        try:
            os.remove("./test_hardware.db")
        except:
            pass

class TestPlateArrival:
    def test_plate_registered(self):
        resp = client.post("/api/hardware/plate-arrival", json={"plate": "ABC-123"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["plate_verified"] == True

    def test_plate_unregistered(self):
        resp = client.post("/api/hardware/plate-arrival", json={"plate": "ZZZ-999"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["authorized"] == False

    def test_plate_empty(self):
        resp = client.post("/api/hardware/plate-arrival", json={"plate": ""})
        assert resp.status_code == 200

class TestNfcArrival:
    def test_nfc_without_plate_first(self):
        resp = client.post("/api/hardware/nfc-arrival", json={"uid": "A1B2C3D4"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["authorized"] == False

    def test_nfc_with_plate_then_nfc(self):
        client.post("/api/hardware/plate-arrival", json={"plate": "ABC-123"})
        resp = client.post("/api/hardware/nfc-arrival", json={"uid": "A1B2C3D4"})
        assert resp.status_code == 200
        data = resp.json()
        assert "authorized" in data

    def test_nfc_unregistered(self):
        resp = client.post("/api/hardware/nfc-arrival", json={"uid": "UNKNOWN"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["authorized"] == False

class TestNfcExit:
    def test_exit_no_reservation(self):
        resp = client.post("/api/hardware/nfc-exit", json={"uid": "A1B2C3D4"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] == False

    def test_exit_unregistered_card(self):
        resp = client.post("/api/hardware/nfc-exit", json={"uid": "UNKNOWN"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] == False

class TestSpotStatus:
    def test_update_spot(self):
        resp = client.post("/api/spots/1/status", json={"status": "occupied"})
        assert resp.status_code == 200
        data = resp.json()
        assert "cambiado" in data.get("message", "")

    def test_spot_not_found(self):
        resp = client.post("/api/spots/999/status", json={"status": "free"})
        assert resp.status_code == 200
        data = resp.json()
        assert "error" in data

class TestPlateExit:
    def test_exit_registered_plate(self):
        resp = client.post("/api/hardware/plate-exit", json={"plate": "ABC-123"})
        assert resp.status_code == 200
        data = resp.json()
        assert "success" in data

    def test_exit_unregistered_plate(self):
        resp = client.post("/api/hardware/plate-exit", json={"plate": "ZZZ-999"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] == False

class TestDualVerificationFlow:
    def test_full_flow_plate_then_nfc(self):
        client.post("/api/spots/1/status", json={"status": "free"})

        resp1 = client.post("/api/hardware/plate-arrival", json={"plate": "ABC-123"})
        assert resp1.json()["plate_verified"] == True

        from app.main import _pending_plates
        assert "ABC-123" in _pending_plates

        resp2 = client.post("/api/hardware/nfc-arrival", json={"uid": "A1B2C3D4"})
        data = resp2.json()
        assert "ABC-123" not in _pending_plates
