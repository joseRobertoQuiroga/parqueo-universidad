/**
 * SmartPark — FIRMWARE DE DIAGNÓSTICO RFID v2
 * SOLO prueba el lector RFID RC522, sin servo ni ultrasonido.
 * Muestra CADA paso para saber donde falla.
 *
 * Conexiones:
 *   RC522 SDA(SS) → Pin 10
 *   RC522 SCK     → Pin 13
 *   RC522 MOSI    → Pin 11
 *   RC522 MISO    → Pin 12
 *   RC522 RST     → Pin 9
 */

#include <SPI.h>
#include <MFRC522.h>

#define RST_PIN  9
#define SS_PIN   10

MFRC522 rfid(SS_PIN, RST_PIN);

void setup() {
  Serial.begin(9600);
  while (!Serial); // Esperar a que Serial este listo

  SPI.begin();
  rfid.PCD_Init();
  rfid.PCD_SetAntennaGain(MFRC522::RxGain_max);

  Serial.println(F("=== DIAGNOSTICO RFID RC522 ==="));
  Serial.println(F("1. Acerca una tarjeta NFC al lector"));
  Serial.println(F("2. Espera 3 segundos"));
  Serial.println(F("3. Si no aparece nada, el modulo NO esta funcionando"));
  Serial.println();
  Serial.println(F("INICIANDO..."));
}

void loop() {
  Serial.print(F("."));
  
  if (rfid.PICC_IsNewCardPresent()) {
    Serial.println();
    Serial.println(F(">>> TARJETA DETECTADA! (PICC_IsNewCardPresent = true)"));
    
    if (rfid.PICC_ReadCardSerial()) {
      Serial.println(F(">>> TARJETA LEIDA! (PICC_ReadCardSerial = true)"));
      
      Serial.print(F("UID (hex): "));
      String uid = "";
      for (byte i = 0; i < rfid.uid.size; i++) {
        if (rfid.uid.uidByte[i] < 0x10) uid += "0";
        uid += String(rfid.uid.uidByte[i], HEX);
        Serial.print(rfid.uid.uidByte[i], HEX);
        if (i < rfid.uid.size - 1) Serial.print(":");
      }
      uid.toUpperCase();
      Serial.println();
      Serial.print(F("UID string: "));
      Serial.println(uid);
      Serial.print(F("UID size: "));
      Serial.println(rfid.uid.size);
      Serial.print(F("SAK byte: 0x"));
      Serial.println(rfid.uid.sak, HEX);
      
      rfid.PICC_HaltA();
      rfid.PCD_StopCrypto1();
      Serial.println(F(">>> Esperando siguiente tarjeta..."));
    } else {
      Serial.println(F(">>> ERROR: PICC_ReadCardSerial fallo!"));
    }
    Serial.println();
    delay(3000);
  }
  
  delay(500);
}
