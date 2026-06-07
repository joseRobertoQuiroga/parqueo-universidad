from app.database import SessionLocal, engine
from app import models
from app.models import Fingerprint, NfcCard

def seed_data():
    # Crear tablas primero (por si la BD está recién creada)
    models.Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    # Crear 8 puestos de prueba
    for i in range(1, 9):
        num = f"A{i:02d}"
        existing = db.query(models.Spot).filter(models.Spot.number == num).first()
        if not existing:
            spot = models.Spot(
                number=num,
                zone="A",
                status="free",
                spot_type="normal"
            )
            db.add(spot)
    
    # Crear usuario bot/test
    if not db.query(models.User).filter(models.User.id == 1).first():
        user = models.User(
            id=1,
            full_name="Usuario de Prueba",
            email="test@smartpark.com",
            password_hash="...", # No importa para simulación
            role="user"
        )
        db.add(user)
        
    # Crear vehículo de prueba
    if not db.query(models.Vehicle).filter(models.Vehicle.plate == "ABC-123").first():
        vehicle = models.Vehicle(
            owner_id=1,
            plate="ABC-123",
            model="Toyota Corolla",
            color="Gris"
        )
        db.add(vehicle)

    # Crear huella de prueba para simulación (FP_USER_1 → usuario 1)
    if not db.query(Fingerprint).filter(Fingerprint.fp_data == "FP_USER_1").first():
        fp = Fingerprint(user_id=1, fp_data="FP_USER_1", finger_type="right_index")
        db.add(fp)

    # Crear tarjeta NFC de prueba
    if not db.query(models.NfcCard).filter(models.NfcCard.uid == "8A3F229C").first():
        nfc = models.NfcCard(user_id=1, uid="8A3F229C", label="Tarjeta Demo")
        db.add(nfc)

    db.commit()
    print("OK: Datos de prueba inicializados (8 puestos + huella FP_USER_1 + NFC 8A3F229C).")
    db.close()

if __name__ == "__main__":
    seed_data()
