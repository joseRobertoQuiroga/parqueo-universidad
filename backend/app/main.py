from fastapi import FastAPI, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from app.database import get_db, engine, SessionLocal
from app import models
from app.services.reservation_service import ReservationService
from typing import List
from datetime import datetime, timedelta
import json
import asyncio
import requests
import time
import base64
import io
import re

import cv2
import numpy as np
import easyocr

# Crear tablas en desarrollo (en prod usar Alembic)
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="SmartPark API", version="3.0")

# --- WebSocket Manager ---
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except:
                pass

manager = ConnectionManager()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {"message": "SmartPark API v3.0 is running", "status": "online"}

# --- Endpoints de Negocio ---

@app.get("/api/puestos")
def get_puestos(db: Session = Depends(get_db)):
    """Retorna el estado de todos los puestos"""
    return db.query(models.Spot).all()

@app.get("/api/stats")
def get_stats(db: Session = Depends(get_db)):
    """Retorna KPIs generales del sistema"""
    total   = db.query(models.Spot).count()
    free    = db.query(models.Spot).filter(models.Spot.status == "free").count()
    occupied= db.query(models.Spot).filter(models.Spot.status == "occupied").count()
    reserved= db.query(models.Spot).filter(models.Spot.status == "reserved").count()
    disabled= db.query(models.Spot).filter(models.Spot.status == "disabled").count()
    total_users        = db.query(models.User).count()
    total_reservations = db.query(models.Reservation).count()
    active_reservations= db.query(models.Reservation).filter(
        models.Reservation.status.in_(["pending","active"])
    ).count()
    occupancy_rate = round((occupied / total) * 100, 1) if total else 0
    return {
        "total": total,
        "free": free,
        "occupied": occupied,
        "reserved": reserved,
        "disabled": disabled,
        "occupancy_rate": occupancy_rate,
        "total_users": total_users,
        "total_reservations": total_reservations,
        "active_reservations": active_reservations,
    }

@app.get("/api/activity")
def get_activity(db: Session = Depends(get_db), date: str = None):
    """Retorna el registro de movimientos del día (o de la fecha indicada)"""
    from datetime import date as date_type
    target_date = datetime.strptime(date, "%Y-%m-%d").date() if date else datetime.now().date()

    reservations = (
        db.query(models.Reservation)
        .filter(models.Reservation.date == target_date)
        .order_by(models.Reservation.start_time.desc())
        .all()
    )

    result = []
    for r in reservations:
        user  = db.query(models.User).filter(models.User.id == r.user_id).first()
        spot  = db.query(models.Spot).filter(models.Spot.id == r.spot_id).first()
        # Buscar la placa del usuario (primer vehículo registrado)
        vehicle = (
            db.query(models.Vehicle).filter(models.Vehicle.owner_id == r.user_id).first()
            if r.user_id else None
        )
        result.append({
            "id":         r.id,
            "code":       r.code,
            "date":       str(r.date),
            "entry_time": str(r.start_time)[:5],   # HH:MM
            "exit_time":  str(r.end_time)[:5],
            "status":     r.status,
            "spot":       spot.number if spot else "—",
            "user_name":  user.full_name if user else "Visitante",
            "user_role":  user.role if user else "visitor",
            "plate":      vehicle.plate if vehicle else "Sin matrícula",
        })
    return result

@app.post("/api/hardware/plate-exit")
async def plate_exit(data: dict, db: Session = Depends(get_db)):
    """Simula la salida de un vehículo por placa"""
    plate = data.get("plate", "").upper()
    vehicle = db.query(models.Vehicle).filter(models.Vehicle.plate == plate).first()
    if not vehicle:
        return {"success": False, "message": f"Placa {plate} no registrada."}
    reservation = db.query(models.Reservation).filter(
        models.Reservation.user_id == vehicle.owner_id,
        models.Reservation.status == "active"
    ).first()
    if reservation:
        spot = db.query(models.Spot).filter(models.Spot.id == reservation.spot_id).first()
        reservation.status = "completed"
        from datetime import datetime
        now = datetime.now()
        reservation.end_time = now.time()
        
        if spot:
            spot.status = "free"
        db.commit()
        if spot:
            await manager.broadcast({"type": "spot_update", "spot_id": spot.id, "status": "free", "number": spot.number})
        await manager.broadcast({"type": "alert", "level": "success", "message": f"Salida registrada: Placa {plate} liberó el puesto {spot.number if spot else ''}"})
        return {"success": True, "message": f"Salida registrada. Puesto {spot.number if spot else ''} libre."}
    return {"success": False, "message": "No se encontró reserva activa para esta placa."}

@app.post("/reservations/")
async def create_reservation(user_id: int, spot_id: int, date: str, start: str, end: str, db: Session = Depends(get_db)):
    from datetime import datetime
    
    service = ReservationService(db)
    try:
        d = datetime.strptime(date, "%Y-%m-%d").date()
        s = datetime.strptime(start, "%H:%M").time()
        e = datetime.strptime(end, "%H:%M").time()
        
        res = service.create_reservation(user_id, spot_id, d, s, e)
        
        # Actualizar estado físico del puesto en DB
        spot = db.query(models.Spot).filter(models.Spot.id == spot_id).first()
        spot.status = "reserved"
        db.commit()
        
        # Notificar cambio por WebSocket
        await manager.broadcast({
            "type": "spot_update",
            "spot_id": spot_id,
            "status": "reserved"
        })
        
        return res
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

# --- BUFFER DE VERIFICACION DUAL (Placa + NFC) ---
_pending_plates = {}  # plate -> {"user_id": int, "timestamp": time}
_active_entries = {}  # plate -> {"user_id": int, "timestamp": time} — autos dentro del parqueo

def _get_and_clear_active_pending_plate() -> str:
    """Retorna y limpia la placa pendiente más reciente (ultimos 30 seg)"""
    for plate, data in list(_pending_plates.items()):
        if (time.time() - data["timestamp"]) < 30:
            del _pending_plates[plate]
            return plate
        else:
            del _pending_plates[plate]
    return None

# ============================================================
# ALPR (Reconocimiento de Placas via Browser)
# ============================================================
_ALPR_PATTERNS = [
    r"^[A-Z]{1,3}[-\s]?\d{3,4}$",
    r"^\d{3,4}[-\s]?[A-Z]{1,3}$",
    r"^[A-Z]{2}\d{4}[A-Z]?$",
    r"^\d{4}[A-Z]{3}$",
]

def _clean_plate(text: str) -> str:
    return re.sub(r"[^A-Z0-9\-]", "", text.upper().strip())

def _correct_chars(text: str) -> str:
    l_to_d = {'I':'1','L':'1','l':'1','|':'1','/':'1','\\':'1','T':'1','O':'0','Q':'0','D':'0','S':'5','G':'6','Z':'2','B':'8','A':'4','Y':'4'}
    d_to_l = {'1':'I','0':'O','5':'S','6':'G','2':'Z','8':'B','4':'A'}
    clean = text.upper().replace(" ", "").replace("-", "")
    if len(clean) < 4: return text
    half = len(clean) // 2
    first_half = clean[:half]; second_half = clean[half:]
    digits_first = sum(1 for c in first_half if c.isdigit())
    res_list = list(clean)
    if digits_first > sum(1 for c in second_half if c.isdigit()):
        for i in range(half):
            if res_list[i] in l_to_d: res_list[i] = l_to_d[res_list[i]]
        for i in range(half, len(clean)):
            if res_list[i] in d_to_l: res_list[i] = d_to_l[res_list[i]]
    else:
        for i in range(half):
            if res_list[i] in d_to_l: res_list[i] = d_to_l[res_list[i]]
        for i in range(half, len(clean)):
            if res_list[i] in l_to_d: res_list[i] = l_to_d[res_list[i]]
    res = "".join(res_list)
    if len(res) >= 6:
        if res[:3].isalpha() and res[3:].isdigit(): return f"{res[:3]}-{res[3:]}"
        elif res[:-3].isdigit() and res[-3:].isalpha(): return f"{res[:-3]}-{res[-3:]}"
    return res

def _is_valid_plate(text: str) -> bool:
    if len(text) < 5 or len(text) > 9: return False
    return any(re.match(p, text) for p in _ALPR_PATTERNS)

_alpr_reader = None

def _get_alpr_reader():
    global _alpr_reader
    if _alpr_reader is None:
        _alpr_reader = easyocr.Reader(['es', 'en'], gpu=False, verbose=False)
    return _alpr_reader

@app.post("/api/alpr/detect")
async def alpr_detect(data: dict, db: Session = Depends(get_db)):
    """Recibe frame base64 del browser, ejecuta EasyOCR, retorna placa detectada."""
    image_b64 = data.get("image")
    if not image_b64:
        return {"plate": "", "confidence": 0.0}
    try:
        img_bytes = base64.b64decode(image_b64)
        np_arr = np.frombuffer(img_bytes, np.uint8)
        frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        if frame is None:
            return {"plate": "", "confidence": 0.0}
        h, w = frame.shape[:2]
        cx, cy = w // 2, h // 2
        # Ensure we don't use negative indices when cropping
        crop = frame[max(0, cy-120):min(h, cy+120), max(0, cx-300):min(w, cx+300)]
        if crop.size == 0:
            return {"plate": "", "confidence": 0.0}
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        gray = cv2.equalizeHist(gray)
        processed = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
        reader = _get_alpr_reader()
        results = reader.readtext(processed)
        best_plate = ""
        best_conf = 0.0
        for _, text, conf in results:
            if conf < 0.35: continue
            cleaned = _clean_plate(_correct_chars(text))
            if _is_valid_plate(cleaned) and conf > best_conf:
                best_plate = cleaned
                best_conf = conf
        if best_plate:
            vehicle = db.query(models.Vehicle).filter(models.Vehicle.plate == best_plate).first()
            user = db.query(models.User).filter(models.User.id == vehicle.owner_id).first() if vehicle else None
            if vehicle:
                if best_plate in _active_entries or db.query(models.Reservation).filter(
                    models.Reservation.user_id == vehicle.owner_id,
                    models.Reservation.status == "active"
                ).first():
                    await manager.broadcast({
                        "type": "plate_detected",
                        "plate": best_plate,
                        "status": "denied",
                        "user": user.full_name if user else None
                    })
                    return {"plate": best_plate, "confidence": best_conf, "status": "already_inside"}

                _pending_plates[best_plate] = {"user_id": vehicle.owner_id, "timestamp": time.time()}
                await manager.broadcast({
                    "type": "plate_detected",
                    "plate": best_plate,
                    "status": "pending_nfc",
                    "user": user.full_name if user else None
                })
                return {"plate": best_plate, "confidence": best_conf, "status": "pending_nfc", "user": user.full_name if user else None}
            else:
                await manager.broadcast({
                    "type": "plate_detected",
                    "plate": best_plate,
                    "status": "unregistered",
                    "user": None
                })
                return {"plate": best_plate, "confidence": best_conf, "status": "unregistered", "user": None}
        return {"plate": best_plate, "confidence": best_conf, "status": "none", "user": None}
    except Exception as e:
        return {"plate": "", "confidence": 0.0, "error": str(e)}

@app.post("/api/hardware/plate-arrival")
async def plate_arrival(data: dict, db: Session = Depends(get_db)):
    """1er paso: la camara detecta la placa y la guarda como pendiente"""
    plate = data.get("plate", "").upper()
    vehicle = db.query(models.Vehicle).filter(models.Vehicle.plate == plate).first()
    user = db.query(models.User).filter(models.User.id == vehicle.owner_id).first() if vehicle else None
    if not vehicle:
        await manager.broadcast({"type": "alert", "level": "error", "message": f"Placa {plate} no registrada"})
        await manager.broadcast({"type": "plate_detected", "plate": plate, "status": "unregistered", "user": None})
        return {"authorized": False, "message": f"Placa {plate} no registrada."}
    _pending_plates[plate] = {"user_id": vehicle.owner_id, "timestamp": time.time()}
    await manager.broadcast({"type": "alert", "level": "info", "message": f"Placa {plate} detectada. Esperando NFC..."})
    await manager.broadcast({"type": "plate_detected", "plate": plate, "status": "pending_nfc", "user": user.full_name if user else None})
    return {"plate_verified": True, "message": "Placa verificada. Esperando NFC para completar ingreso."}

NFC_LEGACY_MAPPING = {
    "8A3F229C": "ABC-123",
    "12345678": "XYZ-987",
}

def get_uid_variants(uid_str: str) -> list[str]:
    """Genera variantes Hexadecimal, Decimal, Reversa de un UID para asegurar coincidencia"""
    uid_str = uid_str.strip().upper()
    variants = {uid_str}
    try:
        if uid_str.isdigit():
            dec_val = int(uid_str)
            hex_val = f"{dec_val:08X}"
        else:
            hex_val = uid_str
            dec_val = int(uid_str, 16)
            
        if len(hex_val) % 2 != 0:
            hex_val = "0" + hex_val
            
        variants.add(hex_val)
        variants.add(str(dec_val))
        variants.add(f"{dec_val:010d}")
        
        if len(hex_val) >= 2:
            bytes_list = [hex_val[i:i+2] for i in range(0, len(hex_val), 2)]
            reversed_hex = "".join(reversed(bytes_list))
            variants.add(reversed_hex)
            
            reversed_dec = int(reversed_hex, 16)
            variants.add(str(reversed_dec))
            variants.add(f"{reversed_dec:010d}")
    except ValueError:
        pass
    return list(variants)

@app.post("/api/hardware/nfc-arrival")
async def nfc_arrival(data: dict, db: Session = Depends(get_db)):
    """2do paso: NFC confirma la identidad. Verifica que coincida con la placa detectada"""
    uid = data.get("uid", "").upper()
    uid_variants = get_uid_variants(uid)
    nfc_card = db.query(models.NfcCard).filter(models.NfcCard.uid.in_(uid_variants)).first()

    if nfc_card:
        user = db.query(models.User).filter(models.User.id == nfc_card.user_id).first()
        vehicle = db.query(models.Vehicle).filter(models.Vehicle.owner_id == nfc_card.user_id).first()
        plate = vehicle.plate if vehicle else "Sin placa"
    else:
        plate = next((NFC_LEGACY_MAPPING[v] for v in uid_variants if v in NFC_LEGACY_MAPPING), None)
    active_plate = _get_and_clear_active_pending_plate()

    if not plate:
        await manager.broadcast({"type": "alert", "level": "error", "message": f"NFC DENEGADO: Tarjeta {uid} no registrada"})
        await manager.broadcast({"type": "deny_entry_barrier"})
        if active_plate:
            await manager.broadcast({"type": "plate_detected", "plate": active_plate, "status": "denied", "user": None})
        return {"authorized": False, "message": f"Tarjeta NFC {uid} no registrada."}

    vehicle = db.query(models.Vehicle).filter(models.Vehicle.plate == plate).first()
    user = db.query(models.User).filter(models.User.id == vehicle.owner_id).first() if vehicle else None

    if not vehicle or not user:
        await manager.broadcast({"type": "deny_entry_barrier"})
        if active_plate:
            await manager.broadcast({"type": "plate_detected", "plate": active_plate, "status": "denied", "user": None})
        return {"authorized": False, "message": f"No se encontró vehículo asociado a la tarjeta {uid}."}

    # VERIFICACION DUAL: ¿la placa detectada coincide con el dueño de esta NFC?
    user_id = vehicle.owner_id
    if active_plate and vehicle.plate != active_plate:
        await manager.broadcast({"type": "deny_entry_barrier"})
        await manager.broadcast({"type": "alert", "level": "error", "message": f"NFC DENEGADO: {user.full_name} — Tarjeta no coincide con placa {active_plate}"})
        await manager.broadcast({"type": "plate_detected", "plate": active_plate, "status": "denied", "user": user.full_name})
        return {"authorized": False, "message": "La tarjeta no coincide con la placa detectada."}

    from datetime import datetime, timedelta
    now = datetime.now()
    reservation = db.query(models.Reservation).filter(
        models.Reservation.user_id == user_id,
        models.Reservation.date == now.date(),
        models.Reservation.status.in_(["pending", "active"])
    ).first()

    # Si ya está dentro y no hay placa pendiente → SALIDA desde entrada (JT308)
    if not active_plate and plate in _active_entries and reservation and reservation.status == "active":
        spot = db.query(models.Spot).filter(models.Spot.id == reservation.spot_id).first()
        reservation.status = "completed"
        reservation.end_time = now.time()
        if spot:
            spot.status = "free"
        db.commit()
        if plate in _active_entries:
            del _active_entries[plate]
        if spot:
            await manager.broadcast({"type": "spot_update", "spot_id": spot.id, "status": "free", "number": spot.number})
        await manager.broadcast({"type": "alert", "level": "success", "message": f"SALIDA: {user.full_name} liberó puesto {spot.number if spot else ''}"})
        await manager.broadcast({"type": "open_entry_barrier"})
        return {"authorized": True, "message": f"Salida registrada. Puesto {spot.number if spot else ''} libre.", "mode": "exit"}

    # Si ya está dentro PERO hay placa pendiente → doble intento de ingreso
    if plate in _active_entries or (reservation and reservation.status == "active"):
        await manager.broadcast({"type": "deny_entry_barrier"})
        await manager.broadcast({"type": "alert", "level": "error", "message": f"ACCESO DENEGADO: {user.full_name} — Vehículo ya se encuentra en el estacionamiento"})
        await manager.broadcast({"type": "plate_detected", "plate": plate, "status": "denied", "user": user.full_name})
        return {"authorized": False, "message": "El vehículo ya se encuentra dentro del estacionamiento."}

    if not active_plate:
        await manager.broadcast({"type": "deny_entry_barrier"})
        await manager.broadcast({"type": "alert", "level": "error", "message": f"NFC DENEGADO: {user.full_name} — No se detectó placa primero"})
        return {"authorized": False, "message": "Debe detectarse la placa por cámara antes del NFC."}

    if not reservation:
        # Auto-asignar puesto si no tiene reserva
        free_spot = db.query(models.Spot).filter(
            models.Spot.status == "free",
            models.Spot.spot_type == "normal"
        ).first()

        if not free_spot:
            await manager.broadcast({"type": "deny_entry_barrier"})
            await manager.broadcast({"type": "alert", "level": "error", "message": f"ACCESO DENEGADO: {user.full_name} — Parqueo lleno"})
            await manager.broadcast({"type": "plate_detected", "plate": plate, "status": "denied", "user": user.full_name})
            return {"authorized": False, "message": "Parqueo lleno, no hay puestos disponibles."}
            
        try:
            service = ReservationService(db)
            reservation = service.create_reservation(
                user_id=user_id,
                spot_id=free_spot.id,
                res_date=now.date(),
                start=now.time(),
                end=(now + timedelta(hours=4)).time()
            )
        except Exception as e:
            await manager.broadcast({"type": "deny_entry_barrier"})
            await manager.broadcast({"type": "alert", "level": "error", "message": f"Error interno: {e}"})
            await manager.broadcast({"type": "plate_detected", "plate": plate, "status": "denied", "user": user.full_name})
            return {"authorized": False, "message": str(e)}

    # AUTORIZADO: ambas credenciales coinciden + reserva valida
    spot = db.query(models.Spot).filter(models.Spot.id == reservation.spot_id).first()
    reservation.status = "active"
    if spot:
        spot.status = "occupied"
    db.commit()

    if spot:
        await manager.broadcast({"type": "spot_update", "spot_id": spot.id, "status": "occupied", "number": spot.number})
    _active_entries[plate] = {"user_id": user_id, "timestamp": time.time()}
    await manager.broadcast({"type": "alert", "level": "success", "message": f"ACCESO AUTORIZADO: {user.full_name} - Placa {plate} - Puesto {spot.number if spot else ''}"})
    await manager.broadcast({"type": "plate_detected", "plate": plate, "status": "verified", "user": user.full_name})
    await manager.broadcast({"type": "open_entry_barrier"})
    return {"authorized": True, "message": f"Acceso permitido. Puesto {spot.number if spot else ''} ocupado.", "user": user.full_name, "plate": plate}

@app.post("/api/hardware/nfc-exit")
async def nfc_exit(data: dict, db: Session = Depends(get_db)):
    """Salida por NFC: busca reserva activa del usuario y la cierra"""
    uid = data.get("uid", "").upper()
    uid_variants = get_uid_variants(uid)
    nfc_card = db.query(models.NfcCard).filter(models.NfcCard.uid.in_(uid_variants)).first()
    if not nfc_card:
        return {"success": False, "message": f"Tarjeta NFC {uid} no registrada."}

    reservation = db.query(models.Reservation).filter(
        models.Reservation.user_id == nfc_card.user_id,
        models.Reservation.status == "active"
    ).first()

    if not reservation:
        return {"success": False, "message": "No hay reserva activa para esta tarjeta."}

    spot = db.query(models.Spot).filter(models.Spot.id == reservation.spot_id).first()
    reservation.status = "completed"
    from datetime import datetime
    now = datetime.now()
    reservation.end_time = now.time()
    
    if spot:
        spot.status = "free"
    db.commit()

    vehicle = db.query(models.Vehicle).filter(models.Vehicle.owner_id == nfc_card.user_id).first()
    if vehicle and vehicle.plate in _active_entries:
        del _active_entries[vehicle.plate]

    if spot:
        await manager.broadcast({"type": "spot_update", "spot_id": spot.id, "status": "free", "number": spot.number})
    user = db.query(models.User).filter(models.User.id == nfc_card.user_id).first()
    
    from datetime import datetime
    now = datetime.now()
    try:
        res_start_dt = datetime.combine(reservation.date, reservation.start_time)
        duration = now - res_start_dt
        hours, remainder = divmod(duration.total_seconds(), 3600)
        minutes, _ = divmod(remainder, 60)
        duration_str = f"{int(hours)}h {int(minutes)}m"
    except Exception:
        duration_str = "N/A"

    msg = f"SALIDA: {user.full_name if user else uid} liberó puesto {spot.number if spot else ''}. Tiempo: {duration_str}"
    await manager.broadcast({"type": "alert", "level": "success", "message": msg})
    return {"success": True, "message": f"Salida registrada. Puesto {spot.number if spot else ''} libre."}

# === FINGERPRINT (COMENTADO — se implementará en futuro) ===
# @app.post("/api/hardware/fingerprint-arrival")
# async def fingerprint_arrival(data: dict, db: Session = Depends(get_db)):
#     fp_id = data.get("fingerprint_id", "")
#     fp_record = db.query(models.Fingerprint).filter(models.Fingerprint.fp_data == fp_id).first()
#     if not fp_record:
#         await manager.broadcast({"type": "alert", "level": "error", "message": f"Huella no registrada: {fp_id}"})
#         return {"authorized": False, "message": "Huella no registrada"}
#     user = db.query(models.User).filter(models.User.id == fp_record.user_id).first()
#     if not user:
#         return {"authorized": False, "message": "Usuario no encontrado"}
#     vehicle = db.query(models.Vehicle).filter(models.Vehicle.owner_id == user.id).first()
#     from datetime import datetime
#     now = datetime.now()
#     reservation = db.query(models.Reservation).filter(
#         models.Reservation.user_id == user.id,
#         models.Reservation.date == now.date(),
#         models.Reservation.status.in_(["pending", "active"])
#     ).first()
#     if not reservation:
#         await manager.broadcast({"type": "alert", "level": "warning", "message": f"Huella válida pero SIN RESERVA: {user.full_name}"})
#         return {"authorized": False, "message": f"{user.full_name} no tiene reserva activa"}
#     spot = db.query(models.Spot).filter(models.Spot.id == reservation.spot_id).first()
#     reservation.status = "active"
#     if spot:
#         spot.status = "occupied"
#     db.commit()
#     if spot:
#         await manager.broadcast({"type": "spot_update", "spot_id": spot.id, "status": "occupied", "number": spot.number})
#     plate = vehicle.plate if vehicle else "Sin vehículo"
#     await manager.broadcast({"type": "alert", "level": "success", "message": f"Acceso por HUELLA: {user.full_name} - Puesto {spot.number if spot else ''}"})
#     return {"authorized": True, "message": f"Acceso permitido. Puesto {spot.number if spot else ''} ocupado.", "user": user.full_name, "plate": plate}

# @app.post("/api/users/{user_id}/fingerprint")
# async def register_fingerprint(user_id: int, data: dict, db: Session = Depends(get_db)):
#     fp_data = data.get("fp_data", "")
#     existing = db.query(models.Fingerprint).filter(models.Fingerprint.fp_data == fp_data).first()
#     if existing:
#         return {"error": "Esta huella ya está registrada"}
#     fp = models.Fingerprint(user_id=user_id, fp_data=fp_data, finger_type=data.get("finger_type", "right_index"))
#     db.add(fp)
#     db.commit()
#     db.refresh(fp)
#     return {"message": "Huella registrada", "id": fp.id}

# --- Sensor Readings (Captura para Enrollment desde Admin) ---
_sensor_readings = {}

@app.post("/api/hardware/sensor-reading")
async def sensor_reading(data: dict):
    """El agente envía lecturas de NFC/huella aquí para que Admin las capture"""
    rtype = data.get("type", "")
    rvalue = data.get("value", "")
    if rtype in ("nfc", "fingerprint", "plate"):
        _sensor_readings[rtype] = {"value": rvalue, "timestamp": time.time()}
        return {"success": True}
    return {"success": False, "error": f"Tipo desconocido: {rtype}"}

@app.get("/api/hardware/latest-reading")
async def get_latest_reading(type: str = ""):
    """Admin consulta la última lectura de sensor y la consume"""
    if type in _sensor_readings and _sensor_readings[type] is not None:
        data = _sensor_readings[type]
        _sensor_readings[type] = None
        return {"found": True, "value": data["value"]}
    return {"found": False, "value": None}

# --- Guest Entry (Guardia) ---
@app.post("/api/guard/guest-entry")
async def guest_entry(data: dict, db: Session = Depends(get_db)):
    guest_name = data.get("guest_name", "Visitante").strip()
    plate = data.get("plate", "").upper().strip()
    if not plate:
        return {"authorized": False, "message": "Se requiere la placa"}
    existing_vehicle = db.query(models.Vehicle).filter(models.Vehicle.plate == plate).first()
    if existing_vehicle:
        return {"authorized": False, "message": f"La placa {plate} ya está registrada"}
    guest_email = f"invitado_{plate.lower().replace('-','')}@smartpark.com"
    guest = models.User(full_name=guest_name, email=guest_email, password_hash="guest", role="guest", is_active=True)
    db.add(guest)
    db.commit()
    db.refresh(guest)
    vehicle = models.Vehicle(owner_id=guest.id, plate=plate, model="Visitante", color="N/A")
    db.add(vehicle)
    db.commit()
    free_spot = db.query(models.Spot).filter(models.Spot.status == "free", models.Spot.spot_type == "normal").first()
    if not free_spot:
        return {"authorized": False, "message": "No hay puestos disponibles"}
    from datetime import datetime, timedelta
    now = datetime.now()
    service = ReservationService(db)
    reservation = service.create_reservation(user_id=guest.id, spot_id=free_spot.id, res_date=now.date(), start=now.time(), end=(now + timedelta(hours=2)).time())
    reservation.status = "active"
    free_spot.status = "occupied"
    db.commit()
    await manager.broadcast({"type": "spot_update", "spot_id": free_spot.id, "status": "occupied", "number": free_spot.number})
    await manager.broadcast({"type": "alert", "level": "success", "message": f"Invitado autorizado: {guest_name} - Placa {plate} - Puesto {free_spot.number}"})
    await manager.broadcast({"type": "open_entry_barrier"})
    await manager.broadcast({"type": "plate_detected", "plate": plate, "status": "verified", "user": guest_name})
    return {"authorized": True, "message": f"Acceso de invitado concedido. Puesto {free_spot.number}.", "spot": free_spot.number, "code": reservation.code}

@app.post("/api/hardware/open-barrier")
async def open_barrier():
    """Manual override para abrir la barrera desde la UI del guardia."""
    await manager.broadcast({"type": "open_entry_barrier"})
    await manager.broadcast({"type": "alert", "level": "warning", "message": "Barrera de entrada abierta manualmente"})
    return {"success": True, "message": "Señal de apertura enviada al agente"}

# --- WebSocket Endpoint ---
@app.websocket("/ws/mapa")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except Exception:
        pass
    finally:
        manager.disconnect(websocket)

# --- Bot Webhook (WhatsApp / API) ---
@app.post("/api/bot/webhook")
async def bot_webhook(data: dict, db: Session = Depends(get_db)):
    """Simula la recepción de un mensaje de WhatsApp"""
    msg = data.get("text", "").lower()
    phone = data.get("from")

    # Registrar número de teléfono
    if msg.startswith("registrar"):
        parts = msg.split()
        if len(parts) < 2 or not phone:
            return {"reply": "❌ Escribe: registrar [email]"}
        email = parts[1]
        user = db.query(models.User).filter(models.User.email == email).first()
        if not user:
            return {"reply": f"❌ No existe usuario con el correo '{email}'."}
        existing = db.query(models.TelegramLink).filter(models.TelegramLink.phone == phone).first()
        if existing:
            existing.user_id = user.id
        else:
            db.add(models.TelegramLink(phone=phone, user_id=user.id))
        db.commit()
        return {"reply": f"✅ Número vinculado a {user.full_name}. Ya puedes reservar."}

    # Buscar usuario vinculado a este número
    link = db.query(models.TelegramLink).filter(models.TelegramLink.phone == phone).first()
    user = db.query(models.User).filter(models.User.id == link.user_id).first() if link else None

    if "reservar" in msg:
        if not user:
            return {"reply": "❌ Primero vincula tu número: registrar [email]"}
        parts = msg.split()
        if len(parts) < 2:
            return {"reply": "❌ Formato: reservar A01"}
        spot_number = parts[1].upper()
        spot = db.query(models.Spot).filter(models.Spot.number == spot_number).first()
        if not spot:
            return {"reply": f"❌ No encuentro el puesto {spot_number}"}
        service = ReservationService(db)
        now = datetime.now()
        try:
            res = service.create_reservation(
                user_id=user.id,
                spot_id=spot.id,
                res_date=now.date(),
                start=now.time(),
                end=(now + timedelta(hours=1)).time()
            )
            spot.status = "reserved"
            db.commit()
            await manager.broadcast({
                "type": "spot_update",
                "spot_id": spot.id,
                "status": "reserved",
                "number": spot.number
            })
            return {"reply": f"✅ Reserva confirmada para {spot_number} por {user.full_name}. Código: {res.code}"}
        except Exception as e:
            return {"reply": f"❌ Error: {str(e)}"}

    if "estado" in msg or "disponibilidad" in msg:
        free = db.query(models.Spot).filter(models.Spot.status == "free").count()
        occupied = db.query(models.Spot).filter(models.Spot.status == "occupied").count()
        disabled = db.query(models.Spot).filter(models.Spot.status == "disabled").count()
        reserved = db.query(models.Spot).filter(models.Spot.status == "reserved").count()
        return {"reply": (f"📊 Estado del Parqueo\n✅ Libres: {free}\n🔵 Reservados: {reserved}\n"
                          f"🔴 Ocupados: {occupied}\n⛔ Inhabilitados: {disabled}")}

    if user:
        return {"reply": f"Hola {user.full_name}. Usa: reservar [PUESTO], estado, o registrar [email]"}
    return {"reply": "Comandos: registrar [email], reservar [PUESTO], estado"}

# --- ENDPOINTS ADMINISTRATIVOS (FASE 4) ---

from pydantic import BaseModel

class UserCreate(BaseModel):
    full_name: str
    email: str
    role: str = "user"

class ManualReservation(BaseModel):
    user_id: int
    spot_id: int

class FullRegistration(BaseModel):
    full_name: str
    email: str
    role: str = "user"
    plate: str = ""
    vehicle_model: str = ""
    vehicle_color: str = ""
    nfc_uid: str = ""
    nfc_label: str = ""

class VehicleCreate(BaseModel):
    owner_id: int
    plate: str
    model: str = ""
    color: str = ""

class NfcRegister(BaseModel):
    user_id: int
    uid: str
    label: str = ""

class SpotStatusUpdate(BaseModel):
    status: str

@app.get("/api/users")
async def get_users(db: Session = Depends(get_db)):
    users = db.query(models.User).all()
    result = []
    for u in users:
        vehicle = db.query(models.Vehicle).filter(models.Vehicle.owner_id == u.id).first()
        nfc = db.query(models.NfcCard).filter(models.NfcCard.user_id == u.id).first()
        result.append({
            "id": u.id,
            "full_name": u.full_name,
            "email": u.email,
            "role": u.role,
            "plate": vehicle.plate if vehicle else None,
            "nfc_uid": nfc.uid if nfc else None
        })
    return result

@app.post("/api/users")
async def create_user(user: UserCreate, db: Session = Depends(get_db)):
    db_user = models.User(
        full_name=user.full_name,
        email=user.email,
        password_hash="simulated",
        role=user.role
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return {"id": db_user.id, "full_name": db_user.full_name, "email": db_user.email}

# --- ENDPOINTS DE REGISTRO UNIFICADO ---

@app.post("/api/register")
async def full_registration(data: FullRegistration, db: Session = Depends(get_db)):
    """Registra un usuario con todos sus datos: placa, huella y NFC en una sola llamada"""
    # 1. Crear usuario
    existing_user = db.query(models.User).filter(models.User.email == data.email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail=f"El email {data.email} ya está registrado")
    
    db_user = models.User(
        full_name=data.full_name,
        email=data.email,
        password_hash="simulated",
        role=data.role
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    result = {"user": {"id": db_user.id, "full_name": db_user.full_name, "email": db_user.email, "role": db_user.role}}

    # 2. Registrar placa si se proporcionó
    if data.plate:
        existing_plate = db.query(models.Vehicle).filter(models.Vehicle.plate == data.plate).first()
        if existing_plate:
            db.delete(db_user)
            db.commit()
            raise HTTPException(status_code=400, detail=f"La placa {data.plate} ya está registrada")
        vehicle = models.Vehicle(
            owner_id=db_user.id,
            plate=data.plate.upper(),
            model=data.vehicle_model,
            color=data.vehicle_color
        )
        db.add(vehicle)
        db.commit()
        db.refresh(vehicle)
        result["vehicle"] = {"id": vehicle.id, "plate": vehicle.plate}

    # 3. Registrar tarjeta NFC si se proporcionó
    if data.nfc_uid:
        existing_nfc = db.query(models.NfcCard).filter(models.NfcCard.uid == data.nfc_uid).first()
        if existing_nfc:
            db.delete(db_user)
            db.commit()
            raise HTTPException(status_code=400, detail=f"La tarjeta NFC {data.nfc_uid} ya está registrada")
        nfc = models.NfcCard(
            user_id=db_user.id,
            uid=data.nfc_uid.upper(),
            label=data.nfc_label
        )
        db.add(nfc)
        db.commit()
        db.refresh(nfc)
        result["nfc"] = {"id": nfc.id, "uid": nfc.uid}

    return {"success": True, "message": f"Usuario {data.full_name} registrado exitosamente", "data": result}


# --- ENDPOINTS INDIVIDUALES ---

@app.get("/api/vehicles")
async def get_vehicles(db: Session = Depends(get_db)):
    """Lista todos los vehículos registrados"""
    vehicles = db.query(models.Vehicle).all()
    return [{"id": v.id, "owner_id": v.owner_id, "plate": v.plate, "model": v.model, "color": v.color} for v in vehicles]

@app.post("/api/vehicles")
async def create_vehicle(data: VehicleCreate, db: Session = Depends(get_db)):
    """Registra un vehículo para un usuario existente"""
    existing = db.query(models.Vehicle).filter(models.Vehicle.plate == data.plate.upper()).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"La placa {data.plate} ya está registrada")
    user = db.query(models.User).filter(models.User.id == data.owner_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    vehicle = models.Vehicle(
        owner_id=data.owner_id,
        plate=data.plate.upper(),
        model=data.model,
        color=data.color
    )
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    return {"success": True, "message": f"Vehículo {vehicle.plate} registrado", "id": vehicle.id}

@app.get("/api/nfc/cards")
async def get_nfc_cards(db: Session = Depends(get_db)):
    """Lista todas las tarjetas NFC registradas"""
    cards = db.query(models.NfcCard).all()
    return [{"id": c.id, "user_id": c.user_id, "uid": c.uid, "label": c.label} for c in cards]

@app.post("/api/nfc/register")
async def register_nfc(data: NfcRegister, db: Session = Depends(get_db)):
    """Registra una tarjeta NFC para un usuario existente"""
    existing = db.query(models.NfcCard).filter(models.NfcCard.uid == data.uid.upper()).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"La tarjeta NFC {data.uid} ya está registrada")
    user = db.query(models.User).filter(models.User.id == data.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    nfc = models.NfcCard(
        user_id=data.user_id,
        uid=data.uid.upper(),
        label=data.label
    )
    db.add(nfc)
    db.commit()
    db.refresh(nfc)
    return {"success": True, "message": f"Tarjeta NFC {nfc.uid} registrada para {user.full_name}", "id": nfc.id}

@app.get("/api/fingerprints")
async def get_fingerprints(db: Session = Depends(get_db)):
    """Lista todas las huellas registradas"""
    fps = db.query(models.Fingerprint).all()
    return [{"id": f.id, "user_id": f.user_id, "fp_data": f.fp_data, "finger_type": f.finger_type} for f in fps]


@app.post("/api/spots/{spot_id}/disable")
async def disable_spot(spot_id: int, db: Session = Depends(get_db)):
    spot = db.query(models.Spot).filter(models.Spot.id == spot_id).first()
    if not spot:
        return {"error": "Puesto no encontrado"}
    spot.status = "disabled"
    db.commit()
    await manager.broadcast({"type": "spot_update", "spot_id": spot.id, "status": "disabled", "number": spot.number})
    return {"message": f"Puesto {spot.number} inhabilitado"}

@app.post("/api/spots/{spot_id}/enable")
async def enable_spot(spot_id: int, db: Session = Depends(get_db)):
    spot = db.query(models.Spot).filter(models.Spot.id == spot_id).first()
    if not spot:
        return {"error": "Puesto no encontrado"}
    spot.status = "free"
    db.commit()
    await manager.broadcast({"type": "spot_update", "spot_id": spot.id, "status": "free", "number": spot.number})
    return {"message": f"Puesto {spot.number} habilitado"}

@app.post("/api/admin/reservations")
async def create_manual_reservation(res: ManualReservation, db: Session = Depends(get_db)):
    service = ReservationService(db)
    now = datetime.now()
    try:
        spot = db.query(models.Spot).filter(models.Spot.id == res.spot_id).first()
        if not spot or spot.status == "disabled":
            return {"error": "El puesto está inhabilitado o no existe"}
            
        reservation = service.create_reservation(
            user_id=res.user_id,
            spot_id=res.spot_id,
            res_date=now.date(),
            start=now.time(),
            end=(now + timedelta(hours=2)).time()
        )
        spot.status = "reserved"
        db.commit()
        await manager.broadcast({"type": "spot_update", "spot_id": spot.id, "status": "reserved", "number": spot.number})
        return {"message": "Reserva manual creada exitosamente", "code": reservation.code}
    except Exception as e:
        return {"error": str(e)}

@app.post("/api/spots/{spot_id}/status")
async def update_spot_status(spot_id: int, update: SpotStatusUpdate, db: Session = Depends(get_db)):
    spot = db.query(models.Spot).filter(models.Spot.id == spot_id).first()
    if not spot:
        return {"error": "Puesto no encontrado"}
    # Solo actualizar si el estado realmente cambió
    if spot.status == update.status:
        return {"message": f"Puesto {spot.number} ya está en {spot.status} (sin cambio)"}
    old = spot.status
    spot.status = update.status
    db.commit()
    await manager.broadcast({
        "type": "spot_update",
        "spot_id": spot.id,
        "status": spot.status,
        "number": spot.number
    })
    return {"message": f"Puesto {spot.number} cambiado de {old} a {spot.status}"}

@app.post("/api/simulator/reset_latest_exit")
async def reset_latest_exit(db: Session = Depends(get_db)):
    """Libera el puesto del vehículo con la reserva activa más vieja (para simular salida física sin cámara)"""
    res = db.query(models.Reservation).filter(
        models.Reservation.status == "active"
    ).order_by(models.Reservation.id.asc()).first()
    
    if res:
        res.status = "completed"
        from datetime import datetime
        now = datetime.now()
        res.end_time = now.time()
        
        spot = db.query(models.Spot).filter(models.Spot.id == res.spot_id).first()
        if spot:
            spot.status = "free"
        db.commit()
        
        if spot:
            await manager.broadcast({
                "type": "spot_update",
                "spot_id": spot.id,
                "status": "free",
                "number": spot.number
            })
            
        await manager.broadcast({
            "type": "alert",
            "level": "success",
            "message": f"Salida registrada: Vehículo liberó el puesto {spot.number if spot else ''}"
        })
        return {"success": True, "message": f"Salida registrada. Puesto {spot.number if spot else ''} libre."}
    return {"success": False, "message": "No se encontraron vehículos activos dentro del parqueo."}

@app.post("/api/simulator/reset")
async def reset_simulator(db: Session = Depends(get_db)):
    """Reinicia la simulación a su estado base"""
    # Eliminar reservas
    db.query(models.Reservation).delete()
    
    # Liberar todos los puestos
    db.query(models.Spot).update({models.Spot.status: "free"})
    
    db.commit()
    
    # Notificar a los clientes
    spots = db.query(models.Spot).all()
    for spot in spots:
        await manager.broadcast({
            "type": "spot_update",
            "spot_id": spot.id,
            "status": "free",
            "number": spot.number
        })
        
    return {"message": "Simulador reiniciado correctamente"}

TELEGRAM_TOKEN = "8648214035:AAFA5kWPJ6rf1U3nOC3SiYDV-hSFoZziLUU"

async def telegram_polling_loop():
    offset = 0
    await asyncio.sleep(5)  # Esperar a que el servidor FastAPI inicie completamente
    print("[INFO] Telegram Bot polling loop iniciado.")
    
    while True:
        try:
            url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/getUpdates?offset={offset}&timeout=5"
            loop = asyncio.get_running_loop()
            
            # Petición HTTP no bloqueante usando el executor por defecto
            response = await loop.run_in_executor(None, lambda: requests.get(url, timeout=10))
            
            if response.status_code == 200:
                data = response.json()
                if data.get("ok"):
                    for update in data.get("result", []):
                        offset = update["update_id"] + 1
                        message = update.get("message")
                        if not message or "text" not in message:
                            continue
                        
                        chat_id = message["chat"]["id"]
                        text = message["text"].strip()
                        
                        await process_telegram_message(chat_id, text)
        except Exception as e:
            print(f"[WARNING] Telegram polling error: {e}")
            
        await asyncio.sleep(1)

def get_linked_user(db: Session, chat_id: int):
    link = db.query(models.TelegramLink).filter(models.TelegramLink.chat_id == chat_id).first()
    if not link:
        return None
    return db.query(models.User).filter(models.User.id == link.user_id).first()

async def process_telegram_message(chat_id: int, text: str):
    db = SessionLocal()
    try:
        msg = text.lower()
        
        def send_tg(msg_text):
            requests.post(
                f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
                json={"chat_id": chat_id, "text": msg_text, "parse_mode": "Markdown"}
            )

        # 1. Ayuda / Inicio
        if msg in ["/start", "/help", "ayuda", "/ayuda"]:
            send_tg(
                "🤖 *¡Bienvenido al Bot de SmartPark!*\n\n"
                "Comandos disponibles:\n"
                "• `registrar [email]` — Vincular tu cuenta de Telegram\n"
                "• `reservar [PUESTO]` — Reservar un puesto\n"
                "• `estado` — Ver disponibilidad\n"
                "• `perfil` — Ver tu cuenta vinculada"
            )
            return

        # 2. Vincular cuenta
        if msg.startswith("registrar") or msg.startswith("/registrar"):
            parts = msg.split()
            if len(parts) < 2:
                send_tg("❌ Escribe tu correo: `registrar correo@ejemplo.com`")
                return
            email = parts[1].replace("/", "")
            user = db.query(models.User).filter(models.User.email == email).first()
            if not user:
                send_tg(f"❌ No existe un usuario con el correo '{email}'.")
                return

            existing = db.query(models.TelegramLink).filter(models.TelegramLink.chat_id == chat_id).first()
            if existing:
                existing.user_id = user.id
            else:
                db.add(models.TelegramLink(chat_id=chat_id, user_id=user.id))
            db.commit()
            send_tg(
                f"✅ *Cuenta vinculada exitosamente*\n"
                f"• *Usuario:* {user.full_name}\n"
                f"• *Email:* {user.email}\n\n"
                f"Ahora puedes usar `reservar [PUESTO]` con tu cuenta."
            )
            return

        # 3. Perfil
        if msg in ["perfil", "/perfil", "cuenta"]:
            link = db.query(models.TelegramLink).filter(models.TelegramLink.chat_id == chat_id).first()
            if not link:
                send_tg("❌ No tienes una cuenta vinculada. Usa `registrar [email]`.")
                return
            user = db.query(models.User).filter(models.User.id == link.user_id).first()
            vehicle = db.query(models.Vehicle).filter(models.Vehicle.owner_id == user.id).first()
            nfc = db.query(models.NfcCard).filter(models.NfcCard.user_id == user.id).first()
            send_tg(
                f"👤 *Perfil Vinculado*\n"
                f"• *Nombre:* {user.full_name}\n"
                f"• *Email:* {user.email}\n"
                f"• *Rol:* {user.role}\n"
                f"• *Placa:* {vehicle.plate if vehicle else 'No registrada'}\n"
                f"• *NFC:* {nfc.uid if nfc else 'No registrada'}"
            )
            return

        # 4. Reservar puesto (requiere cuenta vinculada)
        if "reservar" in msg:
            user = get_linked_user(db, chat_id)
            if not user:
                send_tg("❌ Primero vincula tu cuenta: `registrar [email]`")
                return

            parts = msg.split()
            if len(parts) < 2:
                send_tg("❌ Formato: `reservar A01`")
                return

            spot_number = parts[1].upper().replace("/", "")
            spot = db.query(models.Spot).filter(models.Spot.number == spot_number).first()
            if not spot:
                send_tg(f"❌ No encuentro el puesto '{spot_number}'.")
                return

            service = ReservationService(db)
            now = datetime.now()
            try:
                res = service.create_reservation(
                    user_id=user.id,
                    spot_id=spot.id,
                    res_date=now.date(),
                    start=now.time(),
                    end=(now + timedelta(hours=1)).time()
                )
                spot.status = "reserved"
                db.commit()

                await manager.broadcast({
                    "type": "spot_update",
                    "spot_id": spot.id,
                    "status": "reserved",
                    "number": spot.number
                })

                send_tg(
                    f"✅ *Reserva confirmada*\n"
                    f"• *Usuario:* {user.full_name}\n"
                    f"• *Puesto:* {spot.number}\n"
                    f"• *Código:* `{res.code}`\n"
                    f"• *Detalle:* Reservado por 1 hora."
                )
            except Exception as e:
                send_tg(f"❌ Error al reservar: {str(e)}")
            return

        # 5. Estado / Disponibilidad
        if "estado" in msg or "disponibilidad" in msg:
            free = db.query(models.Spot).filter(models.Spot.status == "free").count()
            occupied = db.query(models.Spot).filter(models.Spot.status == "occupied").count()
            disabled = db.query(models.Spot).filter(models.Spot.status == "disabled").count()
            reserved = db.query(models.Spot).filter(models.Spot.status == "reserved").count()
            send_tg(
                "📊 *Estado del Parqueo*\n\n"
                f"✅ *Libres:* {free}\n"
                f"🔵 *Reservados:* {reserved}\n"
                f"🔴 *Ocupados:* {occupied}\n"
                f"⛔ *Inhabilitados:* {disabled}"
            )
            return

        # Comando no reconocido
        send_tg(
            "❌ Comando no reconocido.\n\n"
            "Usa:\n"
            "• `registrar [email]` — Vincular cuenta\n"
            "• `reservar [PUESTO]` — Reservar\n"
            "• `estado` — Disponibilidad\n"
            "• `perfil` — Tu información"
        )

    except Exception as e:
        print(f"[ERROR] en procesamiento de Telegram: {e}")
    finally:
        db.close()

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(telegram_polling_loop())

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
