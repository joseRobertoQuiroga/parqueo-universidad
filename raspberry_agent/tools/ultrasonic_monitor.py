"""
SmartPark — Monitor de Sensores Ultrasónicos HC-SR04
LOGICA AISLADA: No afecta la logica de ingreso/salida.

Modos de uso:
  1. Con Arduino vía Serial:
     python ultrasonic_monitor.py --port COM5
     (El Arduino debe enviar SPOT:<id>:<OCCUPIED|FREE>)

  2. Con sensores conectados directo a GPIO (Raspberry Pi):
     python ultrasonic_monitor.py --gpio
     (Usa pines GPIO de la RPi para leer los sensores)

  3. Simulado (sin hardware):
     python ultrasonic_monitor.py --simulated
     (Cambia estados aleatoriamente para pruebas)

Protocolo Serial (Arduino → PC):
  SPOT:<spot_id>:<OCCUPIED|FREE>
  Ej: SPOT:2:OCCUPIED
      SPOT:2:FREE

Configura:
  - Trig/echo para cada sensor
  - Distancia umbral (cm) para considerar "ocupado"
  - Intervalo de lectura (ms)
"""

import time
import json
import threading
import logging
import requests
import random
import sys

BACKEND_URL = "http://localhost:8000"
DIST_THRESHOLD_CM = 80.0
READ_INTERVAL_MS = 500

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [ULTRASONIDO] %(message)s",
    handlers=[logging.StreamHandler()]
)
log = logging.getLogger("SmartPark-US")


# =============================================================
# SENSOR ULTRASONICO (Hardware GPIO - Raspberry Pi)
# =============================================================

class HCSR04Sensor:
    """Sensor real HC-SR04 conectado a GPIO de Raspberry Pi"""
    def __init__(self, spot_id: int, trig_pin: int, echo_pin: int, threshold_cm: float = DIST_THRESHOLD_CM):
        self.spot_id = spot_id
        self.trig = trig_pin
        self.echo = echo_pin
        self.threshold = threshold_cm
        self.last_state = None
        self._gpio_available = False
        self._init_gpio()

    def _init_gpio(self):
        try:
            import RPi.GPIO as GPIO
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(self.trig, GPIO.OUT)
            GPIO.setup(self.echo, GPIO.IN)
            GPIO.output(self.trig, False)
            time.sleep(0.5)
            self._gpio_available = True
            self.GPIO = GPIO
            log.info(f"GPIO listo: Spot {self.spot_id} (Trig={self.trig}, Echo={self.echo})")
        except ImportError:
            log.warning(f"RPi.GPIO no disponible — Spot {self.spot_id} en modo SIMULADO")
        except Exception as e:
            log.warning(f"Error inicializando GPIO Spot {self.spot_id}: {e}")

    def read_distance(self) -> float:
        if not self._gpio_available:
            return -1.0
        try:
            self.GPIO.output(self.trig, True)
            time.sleep(0.00001)
            self.GPIO.output(self.trig, False)
            timeout = time.time() + 0.03
            while self.GPIO.input(self.echo) == 0 and time.time() < timeout:
                pass
            start = time.time()
            while self.GPIO.input(self.echo) == 1 and time.time() < timeout:
                pass
            end = time.time()
            duration = (end - start) * 1_000_000
            return (duration * 0.034) / 2.0 if duration > 0 else -1.0
        except Exception as e:
            log.error(f"Error leyendo Spot {self.spot_id}: {e}")
            return -1.0

    def check(self) -> tuple:
        """Retorna (spot_id, new_state) o None si no hay cambio"""
        distance = self.read_distance()
        if distance < 0:
            return None
        new_state = "occupied" if distance < self.threshold else "free"
        if new_state != self.last_state:
            self.last_state = new_state
            log.info(f"Spot {self.spot_id}: {new_state} (dist={distance:.1f}cm)")
            return (self.spot_id, new_state)
        return None


# =============================================================
# LECTOR DESDE ARDUINO (Serial)
# =============================================================

class SerialReader(threading.Thread):
    """Lee lineas SPOT:<id>:<STATE> desde un Arduino por USB"""
    def __init__(self, port: str, baud: int = 9600):
        super().__init__(daemon=True)
        self.port = port
        self.baud = baud
        self.ser = None
        self.running = True
        self._connect()

    def _connect(self):
        try:
            import serial
            self.ser = serial.Serial(self.port, self.baud, timeout=1)
            time.sleep(2.0)
            log.info(f"Conectado a Arduino en {self.port}")
        except Exception as e:
            self.ser = None
            log.warning(f"No se pudo conectar a {self.port}: {e}")

    def run(self):
        if not self.ser:
            log.error("Sin conexion serial — modo inactivo")
            return
        log.info("Escuchando sensores desde Arduino...")
        while self.running:
            try:
                if self.ser.in_waiting:
                    line = self.ser.readline().decode().strip()
                    if line.startswith("SPOT:"):
                        parts = line.split(":")
                        if len(parts) >= 3:
                            spot_id = int(parts[1])
                            state = parts[2].strip().lower()
                            log.info(f"Arduino → Spot {spot_id}: {state}")
                            self._report(spot_id, state)
            except Exception as e:
                log.error(f"Error en lectura serial: {e}")
                time.sleep(1.0)
                self._connect()
            time.sleep(0.05)

    def _report(self, spot_id: int, state: str):
        try:
            status = "occupied" if state in ("occupied", "OCCUPIED") else "free"
            r = requests.post(f"{BACKEND_URL}/api/spots/{spot_id}/status",
                              json={"status": status}, timeout=3)
            if r.status_code == 200:
                log.info(f"✅ Spot {spot_id} → {status} reportado")
            else:
                log.warning(f"⚠️ Error HTTP reportando Spot {spot_id}: {r.status_code}")
        except Exception as e:
            log.error(f"❌ Red fallo reportando Spot {spot_id}: {e}")

    def stop(self):
        self.running = False


# =============================================================
# MONITOR DIRECTO GPIO (Raspberry Pi)
# =============================================================

class GPIOMonitor(threading.Thread):
    """Monitorea multiples sensores HC-SR04 conectados a GPIO"""
    def __init__(self, sensors: list):
        super().__init__(daemon=True)
        self.sensors = sensors
        self.running = True

    def run(self):
        log.info(f"Monitoreando {len(self.sensors)} sensores HC-SR04...")
        while self.running:
            for sensor in self.sensors:
                result = sensor.check()
                if result:
                    spot_id, state = result
                    self._report(spot_id, state)
            time.sleep(READ_INTERVAL_MS / 1000.0)

    def _report(self, spot_id: int, state: str):
        try:
            r = requests.post(f"{BACKEND_URL}/api/spots/{spot_id}/status",
                              json={"status": state}, timeout=3)
            if r.status_code == 200:
                log.info(f"✅ Spot {spot_id} → {state}")
            else:
                log.warning(f"⚠️ HTTP {r.status_code} en Spot {spot_id}")
        except Exception as e:
            log.error(f"❌ Red fallo Spot {spot_id}: {e}")

    def stop(self):
        self.running = False


# =============================================================
# MODO SIMULADO (pruebas sin hardware)
# =============================================================

class SimulatedMonitor(threading.Thread):
    """Cambia estados aleatoriamente para pruebas"""
    def __init__(self, num_spots: int = 8):
        super().__init__(daemon=True)
        self.num_spots = num_spots
        self.running = True
        self.states = {i+1: "free" for i in range(num_spots)}

    def run(self):
        log.info(f"MODO SIMULADO: {self.num_spots} puestos (cambios aleatorios cada 10-20s)")
        while self.running:
            spot_id = random.randint(1, self.num_spots)
            new_state = random.choice(["free", "occupied"])
            self.states[spot_id] = new_state
            log.info(f"Simulado → Spot {spot_id}: {new_state}")
            self._report(spot_id, new_state)
            time.sleep(random.randint(10, 20))

    def _report(self, spot_id: int, state: str):
        try:
            r = requests.post(f"{BACKEND_URL}/api/spots/{spot_id}/status",
                              json={"status": state}, timeout=3)
            if r.status_code == 200:
                log.info(f"✅ Spot {spot_id} → {state}")
        except Exception as e:
            log.warning(f"⚠️ Reporte Spot {spot_id}: {e}")

    def stop(self):
        self.running = False


# =============================================================
# MAIN
# =============================================================

def main():
    print("=" * 55)
    print("  SmartPark - Monitor de Sensores Ultrasónicos HC-SR04")
    print("  Logica aislada — No afecta ingreso/salida")
    print("=" * 55)
    print()

    if "--gpio" in sys.argv:
        # Sensores directo a GPIO (Raspberry Pi)
        sensors = [
            HCSR04Sensor(spot_id=1, trig_pin=17, echo_pin=27),   # A01
            HCSR04Sensor(spot_id=2, trig_pin=22, echo_pin=23),   # A02
            HCSR04Sensor(spot_id=3, trig_pin=24, echo_pin=25),   # A03
            HCSR04Sensor(spot_id=4, trig_pin=5,  echo_pin=6),    # A04
        ]
        monitor = GPIOMonitor(sensors)
        monitor.start()
        print("  Monitoreando sensores GPIO...")

    elif "--simulated" in sys.argv:
        monitor = SimulatedMonitor(num_spots=8)
        monitor.start()
        print("  Modo simulado — cambios aleatorios cada 10-20s")

    else:
        # Default: leer desde Arduino por Serial
        port = "COM5"
        for i, arg in enumerate(sys.argv):
            if arg == "--port" and i + 1 < len(sys.argv):
                port = sys.argv[i + 1]
        reader = SerialReader(port)
        reader.start()
        print(f"  Leyendo desde Arduino en {port}")

    print()
    print("  Presiona Ctrl+C para salir.")
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        print("\n  Deteniendo monitor...")
    finally:
        if 'monitor' in dir():
            monitor.stop()
        if 'reader' in dir():
            reader.stop()


if __name__ == "__main__":
    main()
