/**
 * SmartPark — Monitor de Sensores Ultrasónicos HC-SR04
 * FIRMWARE INDEPENDIENTE: No interfiere con la logica de entrada/salida.
 *
 * Conecta multiples HC-SR04 y reporta cambios por Serial.
 * Cada sensor monitorea UN puesto de parqueo.
 *
 * Conexiones (Arduino Uno/Nano):
 *   HC-SR04 #1 (Puesto A01):
 *     TRIG → Pin 4,  ECHO → Pin 5
 *   HC-SR04 #2 (Puesto A02):
 *     TRIG → Pin 6,  ECHO → Pin 7
 *   HC-SR04 #3 (Puesto A03):
 *     TRIG → Pin 8,  ECHO → Pin 9
 *   HC-SR04 #4 (Puesto A04):
 *     TRIG → Pin 10, ECHO → Pin 11
 *
 * Protocolo Serial (9600 baud):
 *   Arduino → PC:
 *     SPOT:1:OCCUPIED   (Puesto A01 ocupado)
 *     SPOT:1:FREE        (Puesto A01 libre)
 *     SPOT:2:OCCUPIED   (Puesto A02 ocupado)
 *     ...
 *
 * Alimentación:
 *   - HC-SR04: VCC→5V, GND→GND
 *   - Usar fuente externa si son mas de 3 sensores
 */

// ============================================================
// CONFIGURACION: Agrega/quita sensores aqui
// ============================================================

struct UltraSonicSensor {
  int trigPin;
  int echoPin;
  int spotId;          // ID del puesto en la base de datos
  float distanceCm;
  bool lastOccupied;
  unsigned long lastCheckMs;
};

// Lista de sensores: {TRIG, ECHO, spotId}
// spotId = numero de puesto en la BD (1=A01, 2=A02, etc.)
UltraSonicSensor sensors[] = {
  {4,  5,  1, 0, false, 0},   // Puesto A01
  {6,  7,  2, 0, false, 0},   // Puesto A02
  {8,  9,  3, 0, false, 0},   // Puesto A03
  {10, 11, 4, 0, false, 0},   // Puesto A04
};

const int NUM_SENSORS = sizeof(sensors) / sizeof(sensors[0]);
const float DIST_THRESHOLD_CM = 80.0;   // Menor a esto = ocupado
const unsigned long CHECK_INTERVAL_MS = 300;  // Leer cada 300ms

// ============================================================
// SETUP
// ============================================================

void setup() {
  Serial.begin(9600);

  for (int i = 0; i < NUM_SENSORS; i++) {
    pinMode(sensors[i].trigPin, OUTPUT);
    pinMode(sensors[i].echoPin, INPUT);
    digitalWrite(sensors[i].trigPin, LOW);
  }

  Serial.println(F("SMARTPARK_ULTRASONIC_READY"));
  Serial.print(F("Sensors: "));
  Serial.println(NUM_SENSORS);
}

// ============================================================
// LOOP
// ============================================================

void loop() {
  unsigned long now = millis();

  for (int i = 0; i < NUM_SENSORS; i++) {
    if (now - sensors[i].lastCheckMs >= CHECK_INTERVAL_MS) {
      sensors[i].lastCheckMs = now;
      checkSensor(sensors[i]);
    }
  }

  // Pequeña pausa para no saturar el Serial
  delay(10);
}

// ============================================================
// LECTURA DE UN SENSOR
// ============================================================

void checkSensor(UltraSonicSensor &s) {
  // Disparar pulso de 10us
  digitalWrite(s.trigPin, LOW);
  delayMicroseconds(2);
  digitalWrite(s.trigPin, HIGH);
  delayMicroseconds(10);
  digitalWrite(s.trigPin, LOW);

  // Medir duracion del eco (timeout 30ms)
  long duration = pulseIn(s.echoPin, HIGH, 30000);
  if (duration == 0) return;  // Lectura fallida

  // Calcular distancia en cm
  float distance = (duration * 0.034) / 2.0;
  s.distanceCm = distance;

  // Determinar estado
  bool occupied = (distance > 0.1 && distance < DIST_THRESHOLD_CM);

  // Solo reportar si hubo cambio
  if (occupied != s.lastOccupied) {
    s.lastOccupied = occupied;
    Serial.print(F("SPOT:"));
    Serial.print(s.spotId);
    Serial.print(F(":"));
    Serial.println(occupied ? F("OCCUPIED") : F("FREE"));
  }
}
