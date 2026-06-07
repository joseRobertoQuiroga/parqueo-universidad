from sqlalchemy.orm import Session
from app.models import Reservation, Spot
from datetime import date, time
import uuid

class ReservationService:
    """Clase encargada de toda la lógica de negocio relacionada con reservas"""
    
    def __init__(self, db: Session):
        self.db = db

    def check_availability(self, spot_id: int, res_date: date, start: time, end: time) -> bool:
        """Verifica si un puesto está disponible"""
        # 1. Validar que el puesto no esté inhabilitado o no exista
        spot = self.db.query(Spot).filter(Spot.id == spot_id).first()
        if not spot or spot.status == "disabled":
            return False
            
        # 2. Buscar si hay reservas que se superpongan en horario
        conflicts = self.db.query(Reservation).filter(
            Reservation.spot_id == spot_id,
            Reservation.date == res_date,
            Reservation.status.in_(["pending", "active"]),
            Reservation.start_time < end,
            Reservation.end_time > start
        ).first()
        
        return conflicts is None

    def create_reservation(self, user_id: int, spot_id: int, res_date: date, start: time, end: time) -> Reservation:
        """Crea una reserva validando disponibilidad previa"""
        if not self.check_availability(spot_id, res_date, start, end):
            raise ValueError("El puesto no está disponible en este horario.")
        
        # Generación de código único POO
        code = f"SP-{res_date.year}-{uuid.uuid4().hex[:6].upper()}"
        
        new_res = Reservation(
            user_id=user_id,
            spot_id=spot_id,
            date=res_date,
            start_time=start,
            end_time=end,
            code=code,
            status="pending"
        )
        
        self.db.add(new_res)
        
        # Actualizamos estado del puesto (opcional dependiendo de si es real-time o diferido)
        # spot = self.db.query(Spot).filter(Spot.id == spot_id).first()
        # spot.status = "reserved"
        
        self.db.commit()
        self.db.refresh(new_res)
        return new_res

    def cancel_reservation(self, res_id: int):
        """Cancela una reserva y libera recursos"""
        res = self.db.query(Reservation).filter(Reservation.id == res_id).first()
        if res:
            res.status = "cancelled"
            self.db.commit()
            return True
        return False
