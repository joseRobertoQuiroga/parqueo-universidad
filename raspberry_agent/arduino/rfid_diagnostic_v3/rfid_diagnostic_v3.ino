#include <SPI.h>
#include <MFRC522.h>
#include <Servo.h>

#define SS_PIN 10
#define RST_PIN 9

MFRC522 rfid(SS_PIN, RST_PIN);

Servo miServo;



// Tarjeta
byte tarjeta1[4] = {0xA0, 0x44, 0xF4, 0x20};

// Llavero
byte tarjeta2[4] = {0x13, 0xD0, 0x41, 0xB7};

void setup() {

  Serial.begin(9600);

  SPI.begin();

  rfid.PCD_Init();

  // Servo en pin 6
  miServo.attach(6);

  // Posición inicial
  miServo.write(60);

  Serial.println("Sistema listo");
}

void loop() {

  // Esperar tarjeta
  if (!rfid.PICC_IsNewCardPresent()) {
    return;
  }

  // Leer tarjeta
  if (!rfid.PICC_ReadCardSerial()) {
    return;
  }

  Serial.print("UID: ");

  for (byte i = 0; i < rfid.uid.size; i++) {

    if (rfid.uid.uidByte[i] < 0x10) {
      Serial.print("0");
    }

    Serial.print(rfid.uid.uidByte[i], HEX);
    Serial.print(" ");
  }

  Serial.println();

  // Verificar UID
  if (compararUID(rfid.uid.uidByte, tarjeta1) ||
      compararUID(rfid.uid.uidByte, tarjeta2)) {

    Serial.println("Acceso permitido");

    // Abrir barrera
    miServo.write(170);

    delay(4000);

    // Cerrar barrera
    miServo.write(60);

  } else {

    Serial.println("Acceso denegado");
  }

  // Finalizar lectura
  rfid.PICC_HaltA();

  // Detener cifrado
  rfid.PCD_StopCrypto1();

  delay(500);
}

bool compararUID(byte *uid, byte *tarjeta) {

  for (byte i = 0; i < 4; i++) {

    if (uid[i] != tarjeta[i]) {
      return false;
    }
  }

  return true;
}