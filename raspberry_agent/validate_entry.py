"""
SmartPark — Validacion de Entrada v1.0
Verifica el flujo completo: Placa + NFC USB JT308 + Arduino + LEDs

Uso:
  python validate_entry.py

Pasos:
  1. Ping al Arduino de entrada (COM3)
  2. Verifica backend
  3. Lista usuarios registrados (placa + NFC)
  4. Simula deteccion de placa (opcional con -p)
  5. Espera tarjeta NFC real por el JT308
  6. Muestra resultado y estado de LEDs
"""

import sys
import time
import json
import requests

BACKEND_URL = "http://localhost:8000"
ARDUINO_PORT = "COM3"

def check_platform():
    if sys.platform == "win32":
        import msvcrt
        return msvcrt
    return None

def ping_arduino():
    print("\n--- [1/5] Ping al Arduino de entrada ---")
    try:
        import serial
        ser = serial.Serial(ARDUINO_PORT, 9600, timeout=3)
        time.sleep(2)
        boot = ser.readline().decode().strip()
        print(f"  Boot: {boot}")

        ser.write(b"PING\n")
        time.sleep(0.5)
        resp = ser.readline().decode().strip()
        print(f"  PING → {resp}")

        if resp == "OK:PONG":
            print(f"  ✅ Arduino {ARDUINO_PORT} responde correctamente")
        else:
            print(f"  ⚠️  Respuesta inesperada: {resp}")

        ser.close()
        return boot
    except Exception as e:
        print(f"  ❌ No se pudo conectar a {ARDUINO_PORT}: {e}")
        print("  Asegurate que:")
        print("    1. El Arduino este conectado por USB")
        print("    2. El firmware v4.0 este cargado")
        print("    3. No haya otro programa usando el puerto (IDE serial monitor)")
        return None

def check_backend():
    print("\n--- [2/5] Verificando backend ---")
    try:
        r = requests.get(f"{BACKEND_URL}/", timeout=3)
        data = r.json()
        print(f"  {data.get('message', 'OK')}")
        if r.status_code == 200:
            print(f"  ✅ Backend en {BACKEND_URL}")
            return True
    except requests.ConnectionError:
        print(f"  ❌ No se puede conectar a {BACKEND_URL}")
        print("  Ejecuta start_smartpark.bat primero")
        return False

def list_users():
    print("\n--- [3/5] Usuarios registrados ---")
    try:
        r = requests.get(f"{BACKEND_URL}/api/users", timeout=3)
        users = r.json()
        if not users:
            print("  ⚠️  No hay usuarios registrados")
            print("  Ejecuta seed.py para crear datos de prueba")
            return []

        for u in users:
            print(f"  [{u['id']}] {u['full_name']:20s} | Placa: {u['plate'] or '--':10s} | NFC: {u['nfc_uid'] or '--'}")
        return users
    except Exception as e:
        print(f"  ❌ Error: {e}")
        return []

def simulate_plate(plate):
    print(f"\n--- [4/5] Simulando deteccion de placa: {plate} ---")
    try:
        r = requests.post(f"{BACKEND_URL}/api/hardware/plate-arrival",
                          json={"plate": plate}, timeout=5)
        data = r.json()
        print(f"  Respuesta: {json.dumps(data, indent=2)}")

        if data.get("plate_verified"):
            print(f"  ✅ Placa {plate} verificada — esperando NFC")
            return True
        elif "no registrada" in data.get("message", ""):
            print(f"  ❌ Placa {plate} NO registrada en el sistema")
            return False
        else:
            print(f"  ⚠️  {data.get('message', 'Respuesta inesperada')}")
            return False
    except Exception as e:
        print(f"  ❌ Error al enviar placa: {e}")
        return False

def wait_for_nfc():
    print("\n--- [5/5] Esperando tarjeta NFC (JT308 USB) ---")
    print("  Acerca la tarjeta al lector USB ahora...")
    print("  (o presiona Ctrl+C para cancelar)")
    print()

    if sys.platform == "win32":
        import msvcrt
        buf = ""
        print("  Modo: captura directa de teclado")
        print("  (el JT308 escribira el UID + Enter)")
        print()
        while True:
            if msvcrt.kbhit():
                ch = msvcrt.getch()
                if ch in (b'\r', b'\n'):
                    uid = buf.strip().upper()
                    if uid:
                        return uid
                    buf = ""
                elif ch == b'\x03':
                    return None
                else:
                    try:
                        buf += ch.decode()
                    except:
                        pass
            time.sleep(0.05)
    else:
        try:
            uid = input("  UID de tarjeta (o Enter para cancelar): ").strip().upper()
            return uid if uid else None
        except KeyboardInterrupt:
            return None

def process_nfc(uid):
    print(f"\n  Procesando NFC: {uid}")
    try:
        r = requests.post(f"{BACKEND_URL}/api/hardware/nfc-arrival",
                          json={"uid": uid}, timeout=5)
        data = r.json()
        print(f"  Respuesta: {json.dumps(data, indent=2)}")

        if data.get("authorized"):
            print(f"\n  ✅ ACCESO AUTORIZADO")
            print(f"  Usuario: {data.get('user', 'N/A')}")
            print(f"  Placa:   {data.get('plate', 'N/A')}")
            print(f"  LED Verde ENCENDIDO — Barrera abriendose...")
        else:
            print(f"\n  ❌ ACCESO DENEGADO")
            reason = data.get("message", "Sin motivo")
            print(f"  Motivo: {reason}")
            print(f"  LED Rojo parpadea 3 veces")
        return data
    except Exception as e:
        print(f"  ❌ Error: {e}")
        return None

def main():
    print("=" * 55)
    print("  SmartPark — Validacion de Entrada v1.0")
    print("  Flujo: Placa → NFC USB (JT308) → Arduino → LED")
    print("=" * 55)

    checks = []

    checks.append(("Backend", check_backend()))
    users = list_users()
    checks.append(("Usuarios", len(users) > 0))

    boot = ping_arduino()
    checks.append(("Arduino COM3", boot is not None))
    if boot and "V4.0" not in boot and "V3.3" not in boot:
        print(f"  ⚠️  Version de firmware: {boot}")
        print("  Se esperaba: SMARTPARK_ENTRY_V4.0")

    print()
    print("-" * 55)
    print("  RESUMEN DE VERIFICACIONES")
    print("-" * 55)
    all_ok = True
    for name, ok in checks:
        icon = "✅" if ok else "❌"
        print(f"  {icon} {name}")
        if not ok:
            all_ok = False

    if not all_ok:
        print("\n  Corrige los errores antes de continuar.")
        return

    print("\n  Todo listo para probar el flujo de entrada.")
    print()

    if len(sys.argv) > 1 and sys.argv[1] == "-p":
        plate = sys.argv[2] if len(sys.argv) > 2 else "ABC-123"
        simulate_plate(plate)

    uid = wait_for_nfc()
    if uid:
        process_nfc(uid)
    else:
        print("  Cancelado por el usuario.")

    print("\n" + "=" * 55)
    print("  Validacion completada.")
    print("=" * 55)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n  Cancelado.")
