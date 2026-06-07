/**
 * SmartPark — Firmware Salida v2.0
 * - Barrera (servo SG90) + LEDs verde/rojo + RFID RC522
 * - Anti-stall: servo se desenergiza tras 1.5s para evitar sobrecalentamiento
 * - NO BLOQUEANTE
 *
 * Conexiones:
 *   Servo:       Pin 6
 *   LED Verde:   Pin 7, LED Rojo: Pin 8
 *   RFID RC522:  SS=10, RST=9, SPI(11,12,13)
 */

#include <SPI.h>
#include <MFRC522.h>
#include <Servo.h>

#define RST_PIN         9
#define SS_PIN          10
#define SERVO_PIN       6
#define LED_GREEN       7
#define LED_RED         8

#define ANGLE_OPEN      170
#define ANGLE_CLOSED    60
#define DENIED_FLASHES  3
#define FLASH_DELAY     250
#define SERIAL_BAUD     9600
#define SERVO_HOLD_MS   1500

#define LED_ON  HIGH
#define LED_OFF LOW

MFRC522 rfid(SS_PIN, RST_PIN);
Servo barrierServo;

String inputBuffer = "";
bool commandReady  = false;
bool denying = false;
int deniedCount = 0;
unsigned long deniedTimer = 0;
unsigned long servoReleaseTimer = 0;

void setup() {
  Serial.begin(SERIAL_BAUD);

  pinMode(LED_GREEN, OUTPUT);
  pinMode(LED_RED, OUTPUT);
  digitalWrite(LED_GREEN, LED_OFF);
  digitalWrite(LED_RED, LED_OFF);

  SPI.begin();
  rfid.PCD_Init();
  rfid.PCD_SetAntennaGain(MFRC522::RxGain_max);

  barrierServo.attach(SERVO_PIN);
  barrierServo.write(ANGLE_CLOSED);
  servoReleaseTimer = millis();

  delay(500);
  Serial.println(F("SMARTPARK_EXIT_V2.0"));
}

void loop() {
  readSerial();
  if (commandReady) processCommand();
  checkRFID();
  if (denying) runDeniedNonBlocking();
  releaseServoIfIdle();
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

  if (inputBuffer.equals("OPEN")) {
    if (!barrierServo.attached()) barrierServo.attach(SERVO_PIN);
    barrierServo.write(ANGLE_OPEN);
    servoReleaseTimer = millis();
    digitalWrite(LED_GREEN, LED_ON);
    digitalWrite(LED_RED, LED_OFF);
    Serial.println(F("OK:OPEN"));

  } else if (inputBuffer.equals("CLOSE")) {
    if (!barrierServo.attached()) barrierServo.attach(SERVO_PIN);
    barrierServo.write(ANGLE_CLOSED);
    servoReleaseTimer = millis();
    digitalWrite(LED_GREEN, LED_OFF);
    digitalWrite(LED_RED, LED_OFF);
    Serial.println(F("OK:CLOSE"));

  } else if (inputBuffer.equals("DENIED")) {
    digitalWrite(LED_GREEN, LED_OFF);
    digitalWrite(LED_RED, LED_ON);
    denying = true;
    deniedCount = 0;
    deniedTimer = millis();
    Serial.println(F("OK:DENIED"));

  } else if (inputBuffer.equals("SET_GREEN")) {
    digitalWrite(LED_GREEN, LED_ON);
    digitalWrite(LED_RED, LED_OFF);
    Serial.println(F("OK:SET_GREEN"));

  } else if (inputBuffer.equals("SET_RED")) {
    digitalWrite(LED_GREEN, LED_OFF);
    digitalWrite(LED_RED, LED_ON);
    Serial.println(F("OK:SET_RED"));

  } else if (inputBuffer.equals("LEDS_OFF")) {
    digitalWrite(LED_GREEN, LED_OFF);
    digitalWrite(LED_RED, LED_OFF);
    Serial.println(F("OK:LEDS_OFF"));

  } else if (inputBuffer.equals("PING")) {
    Serial.println(F("OK:PONG"));

  } else if (inputBuffer.equals("TEST")) {
    if (!barrierServo.attached()) barrierServo.attach(SERVO_PIN);
    barrierServo.write(ANGLE_OPEN);
    digitalWrite(LED_GREEN, LED_ON);
    digitalWrite(LED_RED, LED_ON);
    delay(1000);
    barrierServo.write(ANGLE_CLOSED);
    digitalWrite(LED_GREEN, LED_OFF);
    digitalWrite(LED_RED, LED_OFF);
    Serial.println(F("OK:TEST"));

  } else {
    Serial.print(F("ERR:CMD:"));
    Serial.println(inputBuffer);
  }

  inputBuffer = "";
  commandReady = false;
}

void checkRFID() {
  if (rfid.PICC_IsNewCardPresent() && rfid.PICC_ReadCardSerial()) {
    String uid = "";
    for (byte i = 0; i < rfid.uid.size; i++) {
      if (rfid.uid.uidByte[i] < 0x10) uid += "0";
      uid += String(rfid.uid.uidByte[i], HEX);
    }
    uid.toUpperCase();

    Serial.print(F("NFC_SWIPE:"));
    Serial.println(uid);

    rfid.PICC_HaltA();
    rfid.PCD_StopCrypto1();
  }
}

void runDeniedNonBlocking() {
  unsigned long now = millis();
  if (now - deniedTimer < FLASH_DELAY) return;
  deniedTimer = now;

  if (deniedCount % 2 == 0) {
    digitalWrite(LED_RED, LED_ON);
  } else {
    digitalWrite(LED_RED, LED_OFF);
  }
  deniedCount++;

  if (deniedCount >= DENIED_FLASHES * 2) {
    digitalWrite(LED_RED, LED_OFF);
    denying = false;
  }
}

void releaseServoIfIdle() {
  if (!barrierServo.attached()) return;
  if (millis() - servoReleaseTimer >= SERVO_HOLD_MS) {
    barrierServo.detach();
  }
}
