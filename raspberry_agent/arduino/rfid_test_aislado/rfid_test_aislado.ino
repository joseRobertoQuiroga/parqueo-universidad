// SmartPark — TEST RFID AISLADO
// Desconecta TODO menos el modulo RC522
// Abre Monitor Serial a 9600 baud

#include <SPI.h>
#include <MFRC522.h>

#define RST_PIN  9
#define SS_PIN   10

MFRC522 rfid(SS_PIN, RST_PIN);

void setup() {
  Serial.begin(9600);
  while (!Serial);

  SPI.begin();
  SPI.beginTransaction(SPISettings(1000000, MSBFIRST, SPI_MODE0));

  rfid.PCD_Init();
  rfid.PCD_SetAntennaGain(MFRC522::RxGain_max);

  byte v = rfid.PCD_ReadRegister(MFRC522::VersionReg);
  Serial.print(F("Version reg: 0x"));
  Serial.println(v, HEX);

  if (v == 0x92) Serial.println(F("MFRC522 v2.0 OK"));
  else if (v == 0x12) Serial.println(F("Clon MFRC522 v1.0 OK"));
  else Serial.println(F("Version inesperada — igual intentare leer"));

  Serial.println(F("Acerca una tarjeta NFC ahora..."));
}

void loop() {
  if (rfid.PICC_IsNewCardPresent()) {
    Serial.println(F(">>> Tarjeta detectada por PICC_IsNewCardPresent"));
    if (rfid.PICC_ReadCardSerial()) {
      Serial.print(F(">>> UID: "));
      for (byte i = 0; i < rfid.uid.size; i++) {
        if (rfid.uid.uidByte[i] < 0x10) Serial.print("0");
        Serial.print(rfid.uid.uidByte[i], HEX);
      }
      Serial.println();
      rfid.PICC_HaltA();
      rfid.PCD_StopCrypto1();
      Serial.println(F("Listo para siguiente lectura"));
    } else {
      Serial.println(F(">>> ERROR: ReadCardSerial = false"));
    }
  }
  delay(100);
}
