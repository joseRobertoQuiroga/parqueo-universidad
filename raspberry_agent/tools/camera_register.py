"""
SmartPark — Registro de Placas por Camara
Captura una placa usando la webcam y la registra en el backend
asociada a un usuario existente.

Uso:
    1. Listar usuarios:
       python camera_register.py --list-users

    2. Registrar placa para un usuario:
       python camera_register.py --user-id 1

    3. Modo automatico (detecta y registra sin confirmacion):
       python camera_register.py --user-id 1 --auto

Teclas en ventana de camara:
    Q / ESC  -> Salir sin registrar
    ESPACIO  -> Capturar placa actual y registrar
    R        -> Reintentar captura
"""

import cv2
import easyocr
import numpy as np
import re
import time
import requests
import sys
import json

BACKEND_URL = "http://localhost:8000"
CONFIDENCE_MIN = 0.35
CAMERA_INDEX = 0

PLATE_PATTERNS = [
    r"^[A-Z]{1,3}[-\s]?\d{3,4}$",
    r"^\d{3,4}[-\s]?[A-Z]{1,3}$",
    r"^[A-Z]{2}\d{4}[A-Z]?$",
    r"^\d{4}[A-Z]{3}$",
]

COLOR_GREEN = (50, 205, 50)
COLOR_RED   = (50, 50, 220)
COLOR_BLUE  = (220, 150, 50)
COLOR_WHITE = (255, 255, 255)


def correct_characters(text: str) -> str:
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


def clean_text(text: str) -> str:
    return re.sub(r"[^A-Z0-9\-]", "", text.upper().strip())


def is_valid_plate(text: str) -> bool:
    if len(text) < 5 or len(text) > 9: return False
    return any(re.match(p, text) for p in PLATE_PATTERNS)


def list_users():
    """Muestra los usuarios existentes para seleccionar"""
    try:
        r = requests.get(f"{BACKEND_URL}/api/users", timeout=5)
        if r.status_code == 200:
            users = r.json()
            print(f"\n{'ID':>4}  {'Nombre':25} {'Email':30} {'Placa':12}")
            print("-" * 75)
            for u in users:
                plate = u.get('plate') or '—'
                print(f"{u['id']:>4}  {u['full_name']:25} {u['email']:30} {plate:12}")
            return users
        else:
            print(f"Error HTTP {r.status_code}")
            return []
    except Exception as e:
        print(f"Error conectando al backend: {e}")
        return []


def register_plate(user_id: int, plate: str):
    """Registra la placa para el usuario"""
    try:
        r = requests.post(f"{BACKEND_URL}/api/vehicles",
                          json={"owner_id": user_id, "plate": plate, "model": "Capturado por Camara", "color": ""},
                          timeout=5)
        if r.status_code == 200:
            data = r.json()
            print(f"\n✅ Placa {plate} registrada exitosamente (ID: {data.get('id')})")
            return True
        else:
            detail = r.json().get('detail', 'Error desconocido')
            print(f"\n❌ Error registrando placa: {detail}")
            return False
    except Exception as e:
        print(f"\n❌ Error de conexion: {e}")
        return False


def capture_plate_from_camera(auto_register: bool = False, user_id: int = None):
    """Abre la camara, detecta placa y permite registrarla"""
    print("\nIniciando EasyOCR...")
    reader = easyocr.Reader(['es', 'en'], gpu=False, verbose=False)

    cap = cv2.VideoCapture(CAMERA_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    if not cap.isOpened():
        print("ERROR: No se pudo abrir la camara")
        return

    detected_plate = ""
    last_detection_time = 0
    confirmed = False

    print("\n=== CAPTURA DE PLACA ===")
    print("Enfoca la placa en la caja y presiona ESPACIO para capturar")
    print("Q = Salir sin guardar")
    print()

    while True:
        ret, frame = cap.read()
        if not ret:
            time.sleep(0.1)
            continue

        h, w = frame.shape[:2]
        cx, cy = w // 2, h // 2

        # Zona de deteccion
        rw, rh = 380, 100
        ymin = max(0, cy - rh - 20)
        ymax = min(h, cy + rh + 20)
        xmin = max(0, cx - rw - 20)
        xmax = min(w, cx + rw + 20)

        # Preprocesar y detectar
        crop = frame[ymin:ymax, xmin:xmax]
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        enhanced = cv2.cvtColor(clahe.apply(gray), cv2.COLOR_GRAY2BGR)

        results = reader.readtext(enhanced)
        found_plate = ""
        best_conf = 0.0

        for (bbox, text, conf) in results:
            if conf < CONFIDENCE_MIN: continue
            corrected = correct_characters(text)
            cleaned = clean_text(corrected)
            if is_valid_plate(cleaned) and conf > best_conf:
                found_plate = cleaned
                best_conf = conf

        if found_plate:
            detected_plate = found_plate
            last_detection_time = time.time()

        # Dibujar
        overlay = frame.copy()
        cv2.rectangle(overlay, (xmin, ymin), (xmax, ymax), COLOR_BLUE, 3)
        cv2.addWeighted(overlay, 0.3, frame, 0.7, 0, frame)

        # Esquinas
        for dx, dy in [(30,0), (-30,0), (0,30), (0,-30)]:
            pass

        # Texto de placa detectada
        if time.time() - last_detection_time < 3.0 and detected_plate:
            color = COLOR_GREEN if is_valid_plate(detected_plate) else COLOR_RED
            cv2.putText(frame, f"Placa: {detected_plate}", (20, 40),
                        cv2.FONT_HERSHEY_DUPLEX, 1.0, color, 2)
            cv2.putText(frame, "[ESPACIO] Capturar  [Q] Salir", (20, h - 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLOR_WHITE, 1)
        else:
            cv2.putText(frame, "Enfoca la placa en el recuadro", (20, 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, COLOR_BLUE, 2)

        # Instrucciones
        info_y = 80
        if auto_register:
            cv2.putText(frame, f"MODO AUTO — Usuario ID: {user_id}", (20, info_y),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 1)

        cv2.imshow("SmartPark - Registro de Placa por Camara", frame)

        key = cv2.waitKey(15) & 0xFF
        if key == ord('q') or key == 27:
            print("\nCancelado por el usuario")
            break
        elif key == ord(' ') and detected_plate:
            if user_id:
                confirmed = register_plate(user_id, detected_plate)
                if confirmed:
                    print(f"Placa {detected_plate} registrada para usuario {user_id}")
                    if auto_register:
                        break
            else:
                print(f"\nPlaca detectada: {detected_plate}")
                print("Pero no se especifico --user-id")
            if not auto_register:
                detected_plate = ""
                last_detection_time = 0
        elif key == ord('r'):
            detected_plate = ""
            last_detection_time = 0
            print("Reiniciando deteccion...")

        # En modo automatico, registrar automaticamente
        if auto_register and detected_plate and user_id:
            print(f"\n[Auto] Placa detectada: {detected_plate}")
            register_plate(user_id, detected_plate)
            time.sleep(3)
            break

    cap.release()
    cv2.destroyAllWindows()
    return confirmed


if __name__ == "__main__":
    if "--list-users" in sys.argv:
        list_users()
    elif "--user-id" in sys.argv:
        idx = sys.argv.index("--user-id")
        if idx + 1 < len(sys.argv):
            user_id = int(sys.argv[idx + 1])
            auto = "--auto" in sys.argv
            capture_plate_from_camera(auto_register=auto, user_id=user_id)
        else:
            print("Uso: python camera_register.py --user-id 1 [--auto]")
    else:
        print("=" * 55)
        print("  SmartPark — Registro de Placas por Camara")
        print("=" * 55)
        print("\nOpciones:")
        print("  --list-users              Lista usuarios registrados")
        print("  --user-id <ID>            ID del usuario para asociar la placa")
        print("  --auto                    Registro automatico sin confirmacion")
        print("\nEjemplos:")
        print("  python camera_register.py --list-users")
        print("  python camera_register.py --user-id 1")
        print("  python camera_register.py --user-id 1 --auto")
