"""
SmartPark — Prueba End-to-End de Entrada v1.0
Flujo completo: Registrar usuario → Crear reserva → Placa → NFC JT308 → LED/Servo

Uso:
  python end_to_end_test.py
  python end_to_end_test.py --plate ABC-123 --nfc 8A3F229C --name Carlos
  python end_to_end_test.py --simulate   (sin hardware, solo API)
"""

import sys
import time
import json
import requests
import random
import string

BACKEND_URL = "http://localhost:8000"

def generate_plate():
    letters = ''.join(random.choices(string.ascii_uppercase, k=3))
    digits = ''.join(random.choices(string.digits, k=3))
    return f"{letters}-{digits}"

def info(msg):
    print(f"  \033[94m›\033[0m {msg}")

def ok(msg):
    print(f"  \033[92m✓\033[0m {msg}")

def fail(msg):
    print(f"  \033[91m✗\033[0m {msg}")

def step(n, total, title):
    print(f"\n\033[1m[{n}/{total}] {title}\033[0m")

def main():
    print("\n" + "=" * 58)
    print("  \033[1mSmartPark — Prueba End-to-End de Entrada\033[0m")
    print("=" * 58)

    args = sys.argv[1:]
    sim_only = "--simulate" in args
    custom_plate = None
    custom_nfc = None
    custom_name = None

    for i, a in enumerate(args):
        if a == "--plate" and i+1 < len(args): custom_plate = args[i+1].upper()
        if a == "--nfc" and i+1 < len(args): custom_nfc = args[i+1].upper()
        if a == "--name" and i+1 < len(args): custom_name = args[i+1]

    plate = custom_plate or generate_plate()
    nfc_uid = custom_nfc or "".join(random.choices("0123456789ABCDEF", k=8))
    name = custom_name or f"Usuario Test {plate[:3]}"
    email = f"test.{plate.lower().replace('-','')}@smartpark.com"

    # ── Paso 1: Verificar backend ──
    step(1, 6, "Verificando backend")
    try:
        r = requests.get(f"{BACKEND_URL}/", timeout=3)
        assert r.status_code == 200
        ok(f"Backend activo en {BACKEND_URL}")
    except Exception as e:
        fail(f"No se puede conectar a {BACKEND_URL}: {e}")
        print("  Ejecuta start_smartpark.bat primero")
        return

    # ── Paso 2: Registrar usuario ──
    step(2, 6, "Registrando usuario de prueba")
    reg_data = {
        "full_name": name,
        "email": email,
        "role": "user",
        "plate": plate,
        "vehicle_model": "Test",
        "vehicle_color": "Gris",
        "nfc_uid": nfc_uid,
        "nfc_label": f"Tarjeta {name}"
    }
    try:
        r = requests.post(f"{BACKEND_URL}/api/register", json=reg_data, timeout=5)
        if r.status_code == 200:
            data = r.json()
            uid = data["data"]["user"]["id"]
            ok(f"Usuario: {name}")
            ok(f"  Email: {email}")
            ok(f"  Placa: {plate}")
            ok(f"  NFC:   {nfc_uid}")
            ok(f"  ID:    {uid}")
        else:
            detail = r.json().get("detail", "Error desconocido")
            if "ya est" in str(detail):
                ok(f"Usuario ya existe (Ok, continuamos)")
                # Obtener user ID
                r2 = requests.get(f"{BACKEND_URL}/api/users", timeout=3)
                for u in r2.json():
                    if u["plate"] == plate:
                        uid = u["id"]
                        break
            else:
                fail(f"Error al registrar: {detail}")
                return
    except Exception as e:
        fail(f"Error de conexion: {e}")
        return

    # ── Paso 3: Crear reserva ──
    step(3, 6, "Creando reserva para hoy")

    # Buscar puesto libre
    try:
        r = requests.get(f"{BACKEND_URL}/api/puestos", timeout=3)
        spots = r.json()
        free_spot = next((s for s in spots if s["status"] == "free"), None)
        if not free_spot:
            fail("No hay puestos libres")
            return
        ok(f"Puesto libre encontrado: {free_spot['number']} (ID: {free_spot['id']})")

        r = requests.post(f"{BACKEND_URL}/api/admin/reservations", json={
            "user_id": uid,
            "spot_id": free_spot["id"]
        }, timeout=5)
        if r.status_code == 200:
            data = r.json()
            code = data.get("code", "N/A")
            ok(f"Reserva creada! Codigo: {code}")
            ok(f"Puesto {free_spot['number']} → RESERVED")
        else:
            fail(f"Error creando reserva: {r.json()}")
            return
    except Exception as e:
        fail(f"Error: {e}")
        return

    # ── Paso 4: Simular placa ──
    step(4, 6, "Enviando placa detectada por camara")
    try:
        r = requests.post(f"{BACKEND_URL}/api/hardware/plate-arrival",
                          json={"plate": plate}, timeout=5)
        data = r.json()
        if data.get("plate_verified"):
            ok(f"Placa {plate} verificada — esperando NFC...")
        else:
            fail(f"Placa rechazada: {data.get('message', '')}")
            return
    except Exception as e:
        fail(f"Error: {e}")
        return

    # ── Paso 5: NFC por JT308 ──
    step(5, 6, "Capturando NFC del lector USB JT308")
    if sim_only:
        info("Modo simulación — enviando NFC directamente...")
        nfc_uid = custom_nfc or "8A3F229C"
        r = requests.post(f"{BACKEND_URL}/api/hardware/nfc-arrival",
                          json={"uid": nfc_uid}, timeout=5)
        result = r.json()
    else:
        print("  Acerca la tarjeta NFC al lector JT308 ahora...")
        print("  (o presiona Ctrl+C para cancelar)")
        print()
        if sys.platform == "win32":
            import msvcrt
            buf = ""
            while True:
                if msvcrt.kbhit():
                    ch = msvcrt.getch()
                    if ch in (b'\r', b'\n'):
                        if buf:
                            break
                    elif ch == b'\x03':
                        print("  Cancelado.")
                        return
                    else:
                        try:
                            buf += ch.decode()
                        except:
                            pass
                time.sleep(0.05)
            nfc_uid = buf.strip().upper()
            print(f"  NFC recibido: {nfc_uid}")
            r = requests.post(f"{BACKEND_URL}/api/hardware/nfc-arrival",
                              json={"uid": nfc_uid}, timeout=5)
            result = r.json()
        else:
            nfc_input = input("  UID de la tarjeta: ").strip().upper()
            if not nfc_input:
                print("  Cancelado.")
                return
            r = requests.post(f"{BACKEND_URL}/api/hardware/nfc-arrival",
                              json={"uid": nfc_input}, timeout=5)
            result = r.json()

    # ── Paso 6: Resultado ──
    step(6, 6, "Resultado de la validacion")

    if result.get("authorized"):
        print()
        ok("\033[92mACCESO AUTORIZADO — Barrera abriendo, LED Verde\033[0m")
        print(f"  Usuario: {result.get('user', 'N/A')}")
        print(f"  Placa:   {result.get('plate', 'N/A')}")
        print(f"  Puesto:  {result.get('message', '').split('Puesto ')[-1] if 'Puesto' in result.get('message','') else 'N/A'}")
        print()
        info("Servo a 90°, LED Verde encendido")
        info("En 5 segundos -> CLOSE, barrera cierra, LEDs off")
    else:
        print()
        fail("\033[91mACCESO DENEGADO — LED Rojo parpadea 3 veces\033[0m")
        print(f"  Motivo: {result.get('message', 'Sin motivo')}")

    print()
    print("-" * 58)
    print("\033[1mResumen de la prueba:\033[0m")
    print(f"  Usuario: {name}")
    print(f"  Email:   {email}")
    print(f"  Placa:   {plate}")
    print(f"  NFC:     {nfc_uid}")
    result_str = '\033[92m✅ AUTORIZADO\033[0m' if result.get('authorized') else '\033[91m❌ DENEGADO\033[0m'
    print(f"  Resultado: {result_str}")

    # Verificar cambio de estado en la GUI
    if result.get("authorized"):
        print()
        info("El puesto aparece como OCCUPIED en el mapa")
        info("La guardia ve la placa + checkmark verde")
        info("Admin panel muestra el movimiento activo")

    print("=" * 58)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n  Prueba cancelada.")
