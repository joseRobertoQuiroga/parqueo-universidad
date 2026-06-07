"""
SmartPark — Agente Directo v4.0
Ejecuta en Windows (con Arduino por USB) o Raspberry Pi.

Coordina:
  1. Arduino Entrada vía Serial (servo + LEDs + RC522 RFID) — COM3
  2. Arduino Salida vía Serial (RFID RC522 + servo + LEDs) — COM4
  3. Arduino Parqueo vía Serial (3 sensores + 4 LEDs) — COM5
  4. Cámara ALPR (EasyOCR) para detección de placas
  5. WebSocket para sincronización en tiempo real

Uso:
    python direct_agent.py
"""

import os
import re
import sys
import json
import time
import threading
import logging
from pathlib import Path

import requests
import serial
import serial.tools.list_ports

os.environ['OPENCV_LOG_LEVEL'] = 'OFF'
try:
    import cv2
    HAS_CV2 = True
except ImportError:
    HAS_CV2 = False

try:
    import easyocr
    HAS_EOCR = True
except ImportError:
    HAS_EOCR = False

try:
    import websocket
    HAS_WS = True
except ImportError:
    HAS_WS = False

BACKEND_HOST = "localhost"
BACKEND_PORT = "8000"
BACKEND_URL  = f"http://{BACKEND_HOST}:{BACKEND_PORT}"
WS_URL       = f"ws://{BACKEND_HOST}:{BACKEND_PORT}/ws/mapa"

# Los puertos se detectan automaticamente ahora
SERIAL_BAUD     = 9600

CAMERA_INDEX = 0
CAMERA_WIDTH  = 640
CAMERA_HEIGHT = 480
CONFIDENCE_MIN = 0.35

PLATE_PATTERNS = [
    r"^[A-Z]{1,3}[-\s]?\d{3,4}$",
    r"^\d{3,4}[-\s]?[A-Z]{1,3}$",
    r"^[A-Z]{2}\d{4}[A-Z]?$",
    r"^\d{4}[A-Z]{3}$",
]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler()]
)
log = logging.getLogger("SmartPark-Agent")


# =============================================================
# CORRECCION DE PLACAS
# =============================================================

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


# =============================================================
# CONTROLADOR ARDUINO (Serial)
# =============================================================

class ArduinoController:
    def __init__(self, port: str, baud: int):
        self.port = port
        self.baud = baud
        self.ser = None
        self.lock = threading.Lock()
        self._connect()

    def _connect(self):
        try:
            self.ser = serial.Serial(self.port, self.baud, timeout=1)
            time.sleep(2.0)
            log.info(f"Arduino conectado en {self.port}")
        except Exception as e:
            self.ser = None
            log.warning(f"Arduino NO disponible en {self.port}: {e}")

    def send(self, cmd: str):
        with self.lock:
            if self.ser and self.ser.is_open:
                try:
                    self.ser.write(f"{cmd}\n".encode())
                    log.info(f">>> {cmd}")
                except Exception as e:
                    log.error(f"Error escribiendo: {e}")
                    self._connect()
            else:
                log.warning(f"Arduino no conectado. Ignorando: {cmd}")

    def is_connected(self) -> bool:
        return self.ser is not None and self.ser.is_open

    def read_line(self) -> str:
        with self.lock:
            if self.ser and self.ser.is_open:
                try:
                    if self.ser.in_waiting:
                        return self.ser.readline().decode().strip()
                except Exception as e:
                    log.error(f"Error leyendo: {e}")
                    self._connect()
        return ""


# =============================================================
# HILO: LECTURA DE ARDUINO DE ENTRADA (SPOT + NFC_RC522)
# =============================================================

class ArduinoReader(threading.Thread):
    def __init__(self, arduino: ArduinoController):
        super().__init__(daemon=True)
        self.arduino = arduino
        self.running = True

    def run(self):
        log.info("Escuchando respuestas del Arduino de ENTRADA...")
        while self.running:
            line = self.arduino.read_line()
            if line:
                log.info(f"[ENTRADA] <<< {line}")
                if line.startswith("SPOT:"):
                    parts = line.split(":")
                    if len(parts) >= 3:
                        spot_id = int(parts[1])
                        state = parts[2].strip().lower()
                        self._report_spot(spot_id, state)
                elif line.startswith("NFC_SWIPE:"):
                    uid = line.split(":")[1].strip()
                    self._process_nfc(uid)
            time.sleep(0.05)

    def _report_spot(self, spot_id: int, state: str):
        try:
            r = requests.post(f"{BACKEND_URL}/api/spots/{spot_id}/status",
                              json={"status": state}, timeout=3)
            if r.status_code == 200:
                log.info(f"Puesto {spot_id} -> {state}")
        except Exception as e:
            log.error(f"Error reportando puesto {spot_id}: {e}")

    def _process_nfc(self, uid: str):
        try:
            r = requests.post(f"{BACKEND_URL}/api/hardware/nfc-arrival",
                              json={"uid": uid}, timeout=5)
            if r.status_code == 200:
                data = r.json()
                if data.get("authorized"):
                    log.info(f"✅ ENTRADA AUTORIZADA (RC522): {uid}")
                    self.arduino.send("OPEN")
                    time.sleep(5.0)
                    self.arduino.send("CLOSE")
                else:
                    log.warning(f"❌ ENTRADA DENEGADA (RC522): {uid}")
                    self.arduino.send("DENIED")
            else:
                self.arduino.send("DENIED")
        except Exception as e:
            log.error(f"Error NFC entrada RC522: {e}")
            self.arduino.send("DENIED")

    def stop(self):
        self.running = False


# =============================================================
# HILO: LECTURA DE ARDUINO DE SALIDA (ExitReader)
# =============================================================

class ExitReader(threading.Thread):
    def __init__(self, arduino: ArduinoController):
        super().__init__(daemon=True)
        self.arduino = arduino
        self.running = True

    def run(self):
        log.info("Escuchando eventos del Arduino de SALIDA...")
        while self.running:
            line = self.arduino.read_line()
            if line:
                log.info(f"[SALIDA] <<< {line}")
                if line.startswith("NFC_SWIPE:"):
                    uid = line.split(":")[1].strip()
                    self._process_exit(uid)
            time.sleep(0.05)

    def _process_exit(self, uid: str):
        try:
            r = requests.post(f"{BACKEND_URL}/api/hardware/nfc-exit",
                              json={"uid": uid}, timeout=5)
            if r.status_code == 200:
                data = r.json()
                if data.get("success"):
                    log.info(f"✅ SALIDA AUTORIZADA: {uid}")
                    self.arduino.send("OPEN")
                    time.sleep(5.0)
                    self.arduino.send("CLOSE")
                else:
                    log.warning(f"❌ SALIDA DENEGADA: {uid}")
                    self.arduino.send("DENIED")
            else:
                self.arduino.send("DENIED")
        except Exception as e:
            log.error(f"Error en salida NFC: {e}")
            self.arduino.send("DENIED")

    def stop(self):
        self.running = False


# =============================================================
# HILO: LECTURA DE ARDUINO DE PARQUEO (ParkingReader)
# =============================================================

class ParkingReader(threading.Thread):
    COOLDOWN_SECONDS = 3.0  # Ignorar cambios del mismo puesto dentro de este tiempo

    def __init__(self, arduino: ArduinoController):
        super().__init__(daemon=True)
        self.arduino = arduino
        self.running = True
        self._last_report = {}   # spot_id -> (state, timestamp)

    def run(self):
        log.info("Escuchando sensores del Arduino de PARQUEO...")
        while self.running:
            line = self.arduino.read_line()
            if line:
                log.info(f"[PARQUEO] <<< {line}")
                if line.startswith("SPOT:"):
                    parts = line.split(":")
                    if len(parts) >= 3:
                        spot_id = int(parts[1])
                        state = parts[2].strip().lower()

                        # Cooldown: ignorar si el mismo puesto reportó lo mismo recientemente
                        now = time.time()
                        prev = self._last_report.get(spot_id)
                        if prev and prev[0] == state and (now - prev[1]) < self.COOLDOWN_SECONDS:
                            continue
                        self._last_report[spot_id] = (state, now)
                        self._report_spot(spot_id, state)
            time.sleep(0.05)

    def _report_spot(self, spot_id: int, state: str):
        try:
            r = requests.post(f"{BACKEND_URL}/api/spots/{spot_id}/status",
                              json={"status": state}, timeout=3)
            if r.status_code == 200:
                log.info(f"Parqueo puesto {spot_id} → {state}")
        except Exception as e:
            log.error(f"Error reportando puesto parqueo {spot_id}: {e}")

    def stop(self):
        self.running = False


# =============================================================
# HILO: CAMARA ALPR (grab-and-release)
# =============================================================

class ALPRCamera(threading.Thread):
    GRAB_INTERVAL = 3.0
    POST_PLATE_PAUSE = 8.0
    NONE_FRAME_PAUSE = 1.0
    CAMERA_BACKOFF = 30.0
    BACKOFF_THRESHOLD = 5

    def __init__(self, arduino: ArduinoController):
        super().__init__(daemon=True)
        self.arduino = arduino
        self.running = True
        self.reader = None
        self._cam_fail_count = 0
        self._cam_warned = False

    def grab_frame(self):
        """Abre camara, captura un frame, libera inmediatamente. Retorna frame o None."""
        if not HAS_CV2:
            return None
        try:
            cap = cv2.VideoCapture(CAMERA_INDEX)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
            if not cap.isOpened():
                cap.release()
                return None
            ret, frame = cap.read()
            cap.release()
            if ret:
                self._cam_fail_count = 0
                self._cam_warned = False
            return frame if ret else None
        except Exception:
            return None

    def run(self):
        if not HAS_CV2 or not HAS_EOCR:
            log.warning("cv2 o easyocr no instalados — camara ALPR desactivada")
            return
        try:
            log.info("Iniciando EasyOCR...")
            self.reader = easyocr.Reader(['es', 'en'], gpu=False, verbose=False)
            log.info(f"EasyOCR listo. Camara en modo grab-and-release (cada {self.GRAB_INTERVAL}s)")
        except Exception as e:
            log.warning(f"EasyOCR no disponible: {e}")
            return

        while self.running:
            frame = self.grab_frame()
            if frame is None:
                self._cam_fail_count += 1
                if self._cam_fail_count == 1:
                    log.warning("Camara no disponible — puede estar siendo usada por GuardView en el navegador")
                    self._cam_warned = True
                if self._cam_fail_count >= self.BACKOFF_THRESHOLD:
                    time.sleep(self.CAMERA_BACKOFF)
                else:
                    time.sleep(self.NONE_FRAME_PAUSE)
                continue

            found, best_conf = self._extract_plate(frame, self.reader)

            if found:
                log.info(f"Placa detectada: {found} ({best_conf:.0%})")
                self._process_arrival(found)
                time.sleep(self.POST_PLATE_PAUSE)

            time.sleep(self.GRAB_INTERVAL)

    def _preprocess(self, frame):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        return cv2.cvtColor(clahe.apply(gray), cv2.COLOR_GRAY2BGR)

    def _extract_plate(self, frame, reader):
        """Procesa un frame y retorna (plate_text, confidence) o (\"\", 0)."""
        h, w = frame.shape[:2]
        cx, cy = w // 2, h // 2
        crop = frame[cy-120:cy+120, cx-400:cx+400]
        processed = self._preprocess(crop)
        results = reader.readtext(processed)

        best_plate = ""
        best_conf = 0.0
        for _, text, conf in results:
            if conf < CONFIDENCE_MIN: continue
            cleaned = clean_text(correct_characters(text))
            if is_valid_plate(cleaned) and conf > best_conf:
                best_plate = cleaned
                best_conf = conf
        return best_plate, best_conf

    def _process_arrival(self, plate: str):
        try:
            r = requests.post(f"{BACKEND_URL}/api/hardware/plate-arrival",
                              json={"plate": plate}, timeout=5)
            if r.status_code == 200:
                data = r.json()
                if data.get("authorized"):
                    log.info(f"✅ PLACA AUTORIZADA: {plate}")
                    self.arduino.send("OPEN")
                    time.sleep(5.0)
                    self.arduino.send("CLOSE")
                else:
                    log.warning(f"❌ PLACA DENEGADA: {plate}")
                    self.arduino.send("DENIED")
            else:
                self.arduino.send("DENIED")
        except Exception as e:
            log.error(f"Error ALPR: {e}")
            self.arduino.send("DENIED")

    def stop(self):
        self.running = False


# =============================================================
# HILO: WEBSOCKET (LED sync + estado en vivo)
# =============================================================

class WSSync:
    def __init__(self, entry_arduino: ArduinoController, parking_arduino: ArduinoController = None):
        self.entry = entry_arduino
        self.parking = parking_arduino
        self.running = True
        self.ws = None

    def _send_led(self, sid: int, color: str):
        if self.parking and self.parking.is_connected():
            self.parking.send(f"SET_LED:{sid}:{color}")

    def _fetch_initial_leds(self):
        if not self.parking or not self.parking.is_connected():
            return
        try:
            r = requests.get(f"{BACKEND_URL}/api/puestos", timeout=5)
            if r.status_code == 200:
                for spot in r.json():
                    sid = spot.get("id")
                    if 3 <= sid <= 5:
                        status = spot.get("status", "free")
                        color = "YELLOW" if status == "reserved" else ("RED" if status == "disabled" else "GREEN")
                        self._send_led(sid, color)
                        time.sleep(0.05)
        except Exception as e:
            log.error(f"Error fetching initial LEDs: {e}")

    def _on_message(self, ws, msg):
        try:
            data = json.loads(msg)
            if data.get("type") == "spot_update":
                sid = int(data.get("spot_id", 0))
                status = data.get("status", "")
                if 3 <= sid <= 5:
                    color = "YELLOW" if status == "reserved" else ("RED" if status == "disabled" else "GREEN")
                    self._send_led(sid, color)
            elif data.get("type") == "open_entry_barrier":
                log.info("Comando WS recibido: ABRIR BARRERA ENTRADA")
                def open_barrier():
                    self.entry.send("OPEN")
                    time.sleep(5.0)
                    self.entry.send("CLOSE")
                threading.Thread(target=open_barrier, daemon=True).start()
            elif data.get("type") == "deny_entry_barrier":
                log.info("Comando WS recibido: DENEGAR ENTRADA")
                self.entry.send("DENIED")
        except Exception as e:
            log.error(f"WS msg error: {e}")

    def start(self):
        if not HAS_WS:
            log.warning("websocket-client no instalado — WS sync desactivada")
            return
        def run():
            while self.running:
                try:
                    self.ws = websocket.WebSocketApp(
                        WS_URL,
                        on_open=lambda ws: (log.info("WS Conectado"), self._fetch_initial_leds()),
                        on_message=self._on_message,
                        on_error=lambda ws, e: log.error(f"WS error: {e}"),
                        on_close=lambda ws, a, b: log.warning("WS cerrado")
                    )
                    self.ws.run_forever()
                except Exception as e:
                    log.error(f"WS exception: {e}")
                time.sleep(5)
        threading.Thread(target=run, daemon=True).start()

    def stop(self):
        self.running = False
        if self.ws: self.ws.close()
# =============================================================
# AUTO-DETECCION DE PUERTOS
# =============================================================
def auto_detect_arduinos():
    ports = serial.tools.list_ports.comports()
    detected = {"entry": None, "exit": None, "parking": None}
    log.info("Iniciando auto-deteccion de Arduinos en puertos COM...")
    
    for p in ports:
        try:
            log.info(f"Probando puerto {p.device}...")
            # Al abrir el puerto serial en un Arduino, se hace un reset automatico (DTR toggles)
            ser = serial.Serial(p.device, SERIAL_BAUD, timeout=2)
            time.sleep(1.5) # Esperar al bootloader
            
            # Leer las primeras lineas buscando el identificador
            end_time = time.time() + 2.0
            found = False
            while time.time() < end_time and not found:
                line = ser.readline().decode('utf-8', errors='ignore').strip()
                if line:
                    if line.startswith("SMARTPARK_ENTRY"):
                        detected["entry"] = p.device
                        log.info(f"-> [ENCONTRADO] Arduino ENTRADA en {p.device}")
                        found = True
                    elif line.startswith("SMARTPARK_PARKING"):
                        detected["parking"] = p.device
                        log.info(f"-> [ENCONTRADO] Arduino PARQUEO en {p.device}")
                        found = True
                    elif line.startswith("SMARTPARK_EXIT"):
                        detected["exit"] = p.device
                        log.info(f"-> [ENCONTRADO] Arduino SALIDA en {p.device}")
                        found = True
            ser.close()
            time.sleep(0.5) # Esperar a que cierre bien antes de que el ArduinoController lo abra
        except Exception as e:
            log.debug(f"Ignorando puerto {p.device}: {e}")
            
    return detected

# =============================================================
# MAIN
# =============================================================

def main():
    log.info("=" * 50)
    log.info("SmartPark - Agente Directo v4.0")
    log.info(f"Backend: {BACKEND_URL}")
    log.info("RFID Entrada: RC522 (SS=2, RST=3, SPI)")
    log.info("=" * 50)

    arduinos = auto_detect_arduinos()
    entry_port = arduinos["entry"] or "COM3"
    exit_port = arduinos["exit"] or "COM4"
    park_port = arduinos["parking"] or "COM5"

    log.info("-" * 50)
    log.info(f"Puertos finales: ENTRADA={entry_port} | SALIDA={exit_port} | PARQUEO={park_port}")
    log.info("-" * 50)

    entry = ArduinoController(entry_port, SERIAL_BAUD)
    exit_ard = ArduinoController(exit_port, SERIAL_BAUD)
    park = ArduinoController(park_port, SERIAL_BAUD)

    entry_reader = ArduinoReader(entry)
    entry_reader.start()

    exit_reader = ExitReader(exit_ard)
    exit_reader.start()

    park_reader = ParkingReader(park)
    park_reader.start()

    log.info("RFID Entrada via RC522 integrado en Arduino ENTRADA")
    log.info("ALPR: Browser-based (GuardView captura frames y los envia al backend)")

    ws = WSSync(entry, park)
    ws.start()

    log.info("Sistema listo. Presiona Ctrl+C para salir.")
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        log.info("Deteniendo agente...")
    finally:
        entry_reader.stop(); exit_reader.stop(); park_reader.stop()
        ws.stop()
        log.info("Agente detenido.")


if __name__ == "__main__":
    main()
