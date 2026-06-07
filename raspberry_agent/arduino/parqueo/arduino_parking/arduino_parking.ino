/**
 * SmartPark — Firmware Parqueo v4.0 (Sensor-Driven Greens)
 * - 3 sensores HC-SR04 con libreria NewPing
 * - 4 LEDs: Verde1=pin9 (sensor-driven), Verde2=pin10 (sensor-driven)
 *           Amarillo=pin8 (agent-only), Rojo=pin11 (agent-only)
 * - Verde1 ON = sensor1 (spot3) OR sensor3 (spot5) OCCUPIED
 *   Verde2 ON = sensor2 (spot4) OR sensor3 (spot5) OCCUPIED
 *   Ambos ON  = sensor3 (spot5) OCCUPIED
 * - Rojo/Amarillo solo responden a comandos SET_LED del agente
 * - DEBOUNCE: 5 lecturas consecutivas para Serial, LEDs inmediatos desde candidateState
 */

#include <NewPing.h>

#define SERIAL_BAUD     9600
#define MAX_DIST        80
#define READ_INTERVAL   400
#define DEBOUNCE_COUNT  5

#define TRIG1 2
#define ECHO1 3
#define TRIG2 4
#define ECHO2 5
#define TRIG3 6
#define ECHO3 7

NewPing pings[3] = {
  NewPing(TRIG1, ECHO1, MAX_DIST),
  NewPing(TRIG2, ECHO2, MAX_DIST),
  NewPing(TRIG3, ECHO3, MAX_DIST)
};

int spotIds[3] = {3, 4, 5};

String confirmedState[3] = {"FREE", "FREE", "FREE"};
String candidateState[3] = {"FREE", "FREE", "FREE"};
int stableCount[3] = {0, 0, 0};

const int PIN_YELLOW = 8;
const int PIN_GREEN1 = 9;
const int PIN_GREEN2 = 10;
const int PIN_RED    = 11;

String spotColor[3] = {"GREEN", "GREEN", "GREEN"};

unsigned long lastReadTime = 0;
String inputBuffer = "";
bool commandReady  = false;

void setup() {
  Serial.begin(SERIAL_BAUD);

  pinMode(PIN_YELLOW, OUTPUT);
  pinMode(PIN_GREEN1, OUTPUT);
  pinMode(PIN_GREEN2, OUTPUT);
  pinMode(PIN_RED, OUTPUT);
  
  digitalWrite(PIN_YELLOW, LOW);
  digitalWrite(PIN_GREEN1, LOW);
  digitalWrite(PIN_GREEN2, LOW);
  digitalWrite(PIN_RED, LOW);

  delay(500);
  Serial.println(F("SMARTPARK_PARKING_V4.0"));
}

void loop() {
  readSerial();
  if (commandReady) processCommand();
  
  unsigned long now = millis();
  if (now - lastReadTime >= READ_INTERVAL) {
    readSensors();
    updateSensorLEDs();
    updateAgentLEDs();  // recalcula rojo/amarillo cada ciclo
    lastReadTime = now;
  }
}

void readSerial() {
  while (Serial.available() && !commandReady) {
    char c = (char)Serial.read();
    if (c == '\n') {
      if (inputBuffer.length() > 0) commandReady = true;
    } else if (c != '\r') {
      inputBuffer += c;
    }
  }
}

void processCommand() {
  inputBuffer.trim();

  if (inputBuffer.equals("PING")) {
    Serial.println(F("OK:PONG"));

  } else if (inputBuffer.startsWith("SET_LED:")) {
    int sep = inputBuffer.indexOf(':', 8);
    if (sep != -1) {
      int spot = inputBuffer.substring(8, sep).toInt();
      String color = inputBuffer.substring(sep + 1);

      for (int i = 0; i < 3; i++) {
        if (spotIds[i] == spot) {
          spotColor[i] = color;
          updateAgentLEDs();
          Serial.print(F("OK:LED:SET:"));
          Serial.print(spot);
          Serial.print(F(":"));
          Serial.println(color);
          break;
        }
      }
    }
  } else {
    Serial.print(F("ERR:CMD:"));
    Serial.println(inputBuffer);
  }

  inputBuffer = "";
  commandReady = false;
}

void updateAgentLEDs() {
  bool anyRed = false;
  bool anyYellow = false;

  for (int i = 0; i < 3; i++) {
    if (spotColor[i] == "RED") anyRed = true;
    if (spotColor[i] == "YELLOW" && candidateState[i] != "OCCUPIED") anyYellow = true;
  }

  digitalWrite(PIN_RED,    anyRed    ? HIGH : LOW);
  digitalWrite(PIN_YELLOW, anyYellow ? HIGH : LOW);
}

void updateSensorLEDs() {
  bool occ[3];
  for (int i = 0; i < 3; i++) {
    occ[i] = (candidateState[i] == "OCCUPIED");
  }
  digitalWrite(PIN_GREEN1, (occ[0] || occ[2]) ? HIGH : LOW);
  digitalWrite(PIN_GREEN2, (occ[1] || occ[2]) ? HIGH : LOW);
}

void readSensors() {
  for (int i = 0; i < 3; i++) {
    int dist = pings[i].ping_cm();
    String currentReading = (dist > 0 && dist < MAX_DIST) ? "OCCUPIED" : "FREE";
    
    if (currentReading == candidateState[i]) {
      stableCount[i]++;
    } else {
      candidateState[i] = currentReading;
      stableCount[i] = 1;
    }
    
    if (stableCount[i] >= DEBOUNCE_COUNT && candidateState[i] != confirmedState[i]) {
      confirmedState[i] = candidateState[i];
      Serial.print(F("SPOT:"));
      Serial.print(spotIds[i]);
      Serial.print(F(":"));
      Serial.println(confirmedState[i]);
    }
    
    delay(30);
  }
}
