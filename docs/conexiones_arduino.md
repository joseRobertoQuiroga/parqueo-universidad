# Diagrama de Conexiones — 3 Arduinos

## Asignacion de puertos

| Arduino | Funcion | Puerto COM |
|---------|---------|------------|
| #1 | Entrada (RC522 + servo + 2 LEDs) | COM3 |
| #2 | Salida (RC522 + servo + 2 LEDs) | COM4 |
| #3 | Parqueo (3 HC-SR04 + 4 LEDs) | COM5 |

> **RFID de entrada:** Módulo RC522 en el Arduino #1 (SS=2, RST=3, SPI).  
> **RFID de salida:** Módulo RC522 en el Arduino #2 (SS=10, RST=9, SPI).

---

## Arduino #1 — ENTRADA (COM3)

Firmware: `arduino/entrada/arduino_entry_plus/arduino_entry_plus.ino` **v6.0**

> Controla la barrera, LEDs rojo/verde de autorización y **lector RFID RC522** integrado.  
> Ya no usa el lector USB JT308 — la entrada y salida ahora usan el mismo modelo RC522 para total compatibilidad de tarjetas.  
> **Anti-stall:** El servo SG90 se desenergiza (`detach()`) tras 1.5s de inactividad para evitar sobrecalentamiento por bloqueo físico.

| Componente | Pin Arduino |
|------------|-------------|
| RFID SDA (SS) | 2 |
| RFID RST | 3 |
| RFID SCK | 13 |
| RFID MOSI | 11 |
| RFID MISO | 12 |
| RFID VCC | **3.3V** |
| RFID GND | GND |
| Servo SG90 — señal | 6 |
| Servo VCC | 5V |
| Servo GND | GND |
| LED Verde (autorizado) (+) | 7 → R 220Ω |
| LED Rojo (denegado) (+) | 8 → R 220Ω |

---

## Arduino #2 — SALIDA (COM4)

Firmware: `arduino/salida/arduino_exit/arduino_exit.ino` **v2.0**

> Barrera (servo SG90) + LEDs verde/rojo + lector RFID (RC522).  
> **LEDs:** verde (pin7) se enciende en salida exitosa, rojo (pin8) parpadea en denegado.  
> **Anti-stall:** El servo SG90 se desenergiza (`detach()`) tras 1.5s de inactividad para evitar sobrecalentamiento por bloqueo físico.

| Componente | Pin Arduino |
|------------|-------------|
| RFID SDA (SS) | 10 |
| RFID SCK | 13 |
| RFID MOSI | 11 |
| RFID MISO | 12 |
| RFID RST | 9 |
| RFID VCC | **3.3V** |
| RFID GND | GND |
| Servo SG90 — señal | 6 |
| Servo VCC | 5V |
| Servo GND | GND |
| LED Verde (salida exitosa) (+) | 7 → R 220Ω |
| LED Rojo (denegado) (+) | 8 → R 220Ω |

---

## Arduino #3 — PARQUEO (COM5)

Firmware: `arduino/parqueo/arduino_parking/arduino_parking.ino` **v4.0**

> Libreria **NewPing** para los 3 HC-SR04 con TRIG/ECHO individuales para spots 3, 4 y 5.  
> Debounce: requiere 5 lecturas consecutivas iguales (~2s) antes de reportar cambio por Serial.  
> **LEDs verdes = sensor-driven** (responden inmediatamente a `candidateState`, sin debounce).  
> **LEDs rojo/amarillo = agent-only** (responden solo a comandos `SET_LED` desde el backend).  
> Verde1 (pin9) se enciende si sensor #1 (spot3) O sensor #3 (spot5) detecta ocupado.  
> Verde2 (pin10) se enciende si sensor #2 (spot4) O sensor #3 (spot5) detecta ocupado.  
> Ambos verdes encendidos = spot 5 ocupado.

### Tabla de pines

| Componente | Pin Arduino |
|------------|-------------|
| HC-SR04 #1 — TRIG | 2 |
| HC-SR04 #1 — ECHO | 3 |
| HC-SR04 #2 — TRIG | 4 |
| HC-SR04 #2 — ECHO | 5 |
| HC-SR04 #3 — TRIG | 6 |
| HC-SR04 #3 — ECHO | 7 |
| LED Amarillo (reserva, agent-only) (+) | 8 → R 220Ω |
| LED Verde1 (sensor-driven: spot3 o spot5) (+) | 9 → R 220Ω |
| LED Verde2 (sensor-driven: spot4 o spot5) (+) | 10 → R 220Ω |
| LED Rojo (disabled, agent-only) (+) | 11 → R 220Ω |
| VCC (sensores + LEDs) | 5V |
| GND comun | GND |

> **NewPing:** los pings se espacian 30ms entre sensores para evitar eco cruzado.  
> **Ciclo completo:** 400ms entre lecturas de los 3 sensores.  
> **Debounce Serial:** 5 lecturas estables consecutivas (~2s) antes de enviar `SPOT:<id>:<status>`.  
> **LEDs verdes inmediatos:** se actualizan con `updateSensorLEDs()` tras cada ciclo, usando `candidateState` (sin esperar debounce).

### Logica de LEDs v4.0

Dos funciones separadas:
- `updateSensorLEDs()` — controla **Verde1 y Verde2** según `candidateState[]` de los sensores.
- `updateAgentLEDs()` — controla **Amarillo y Rojo** según `spotColor[]` (recibido por `SET_LED`).

| LED | Pin | Controlado por | Lógica |
|-----|:---:|:--------------:|--------|
| Verde1 | 9 | Sensores | ON si sensor#1 (spot3) O sensor#3 (spot5) detecta OCCUPIED |
| Verde2 | 10 | Sensores | ON si sensor#2 (spot4) O sensor#3 (spot5) detecta OCCUPIED |
| Amarillo | 8 | Agente (`SET_LED`) | ON si **algún** spot tiene `YELLOW` |
| Rojo | 11 | Agente (`SET_LED`) | ON si **algún** spot tiene status `disabled` (RED) |

**Comportamiento por estado:**

| Estado del sistema | Amarillo (8) | Verde1 (9) | Verde2 (10) | Rojo (11) |
|--------------------|:------------:|:----------:|:-----------:|:---------:|
| Todos libres | OFF | OFF | OFF | OFF |
| Spot 3 ocupado | OFF | ON | OFF | OFF |
| Spot 4 ocupado | OFF | OFF | ON | OFF |
| Spot 5 ocupado | OFF | ON | ON | OFF |
| Spots 3+4 ocupados | OFF | ON | ON | OFF |
| Cualquier reservado | ON | según sensores | según sensores | OFF |
| Cualquier disabled | OFF | según sensores | según sensores | ON |

> **Nota:** El agente nunca envía `SET_LED:GREEN` para spots 3-5. Los verdes reaccionan exclusivamente a los sensores (ocupado).  
> Rojo y amarillo son compartidos: si cualquier spot está en `disabled` → rojo ON; si cualquier spot está en `reserved` → amarillo ON.  
> El status `occupied` **no activa ningún LED controlado por el agente** — los verdes (sensor-driven) ya reflejan la ocupación.

### Mapa de sensores a spots

| Sensor | TRIG | ECHO | Spot ID |
|--------|:----:|:----:|:-------:|
| #1 | 2 | 3 | 3 |
| #2 | 4 | 5 | 4 |
| #3 | 6 | 7 | 5 |

---

## Resumen de archivos firmware

| Archivo | Version | Ubicacion |
|---------|:-------:|-----------|
| Entrada (servo + 2 LEDs + RC522 RFID, anti-stall) | **v6.0** | `raspberry_agent/arduino/entrada/arduino_entry_plus/arduino_entry_plus.ino` |
| Salida (RFID + servo + LEDs verde/rojo, anti-stall) | **v2.0** | `raspberry_agent/arduino/salida/arduino_exit/arduino_exit.ino` |
| Parqueo (3 HC-SR04 + 4 LEDs, sensor-driven greens) | **v4.0** | `raspberry_agent/arduino/parqueo/arduino_parking/arduino_parking.ino` |
| RFID — RC522 (entrada) | — | En Arduino #1 (SPI: SS=2, RST=3) |
| RFID — RC522 (salida) | — | En Arduino #2 (SPI: SS=10, RST=9) |

> Ambos RC522 usan **3.3V** y comparten la misma lógica SPI. Cada Arduino tiene su propio bus SPI independiente.

---

## Diagrama fisico — Arduino UNO

Vista superior del Arduino UNO (conectores hembra):

```
                        ┌──────────────────────────────────────┐
   PIN 13 (SCK)   ◄─────┤ D13  ~D12  ~D11  ~D10   D9    D8   ├─────►  PIN 8
   PIN 12 (MISO)  ◄─────┤ D12  ~D12  ~D11  ~D10   D9    D8   ├─────►  PIN 8
   PIN 11 (MOSI)  ◄─────┤ D11  ~D12  ~D11  ~D10   D9    D8   ├─────►  PIN 8
   PIN 10         ◄─────┤ D10  ~D12  ~D11  ~D10   D9    D8   ├─────►  PIN 8
   PIN 9          ◄─────┤ D9   ~D12  ~D11  ~D10   D9    D8   ├─────►  PIN 8
   PIN 8          ◄─────┤ D8   ~D12  ~D11  ~D10   D9    D8   ├─────►  PIN 8
   PIN 7          ◄─────┤ D7         D6    D5    D4    D3    ├─────►  PIN 3
   PIN 6          ◄─────┤ D6         D6    D5    D4    D3    ├─────►  PIN 3
   PIN 5          ◄─────┤ D5         D6    D5    D4    D3    ├─────►  PIN 3
   PIN 4          ◄─────┤ D4         D6    D5    D4    D3    ├─────►  PIN 3
   PIN 3          ◄─────┤ D3         D6    D5    D4    D3    ├─────►  PIN 3
   PIN 2          ◄─────┤ D2         D6    D5    D4    D3    ├─────►  PIN 3
                        └──────────────────────────────────────┘
   VCC 5V        ───────┤ 5V
   VCC 3.3V      ───────┤ 3.3V
   GND           ───────┤ GND
                        └──────────────────────────────────────┘
```

### Arduino #1 — ENTRADA (COM3)

```
┌─────────────────────────────────────────────────────────────────┐
│  ARDUINO #1 — ENTRADA                                           │
│  Firmware: arduino_entry_plus.ino v6.0                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─┬─┬─┬─┬─┬─┬─┬─┬─┬──┬──┬──┬──┬──┬──┬──┬──┬──┬──┬──┬──┬──┐  │
│  │ │ │ │ │ │ │ │ │ │  │  │  │  │  │  │  │  │  │  │  │  │  │  │  │
│  └┬┴┬┴┬┴┬┴┬┴┬┴┬┴┬┴┬┴┬──┴──┴──┴──┴──┴──┴──┴──┴──┴──┴──┴──┴──┘  │
│   │ │ │ │ │ │ │ │ │ │  │  │  │  │  │  │  │  │  │  │  │  │     │
│   2 3 4 5 6 7 8 910 11 12 13  │  │  │  │  │  │  │  │  │  │     │
│   │ │     │ │ │ ││  │  │     RESET  A0 A1 A2 A3 A4 A5         │
│   │ │     │ │ │ ││  │  └── SCK ───► RC522                      │
│   │ │     │ │ │ ││  └───── MISO ◄── RC522                      │
│   │ │     │ │ │ └┴──────── MOSI ──► RC522                      │
│   │ │     │ │ └────────── SS (10)                               │
│   │ │     │ └──────────── LED Rojo (+) ─── 220Ω ─── GND        │
│   │ │     └────────────── LED Verde (+) ── 220Ω ─── GND        │
│   │ └──────────────────── Servo señal                           │
│   └────────────────────── RST ──► RC522                         │
│                                                                  │
│   SS(2) ──► RC522 SDA                                           │
│   RST(3) ──► RC522 RST                                          │
│                                                                  │
│   5V ──────► Servo VCC, RC522 VCC (via 3.3V regulator)         │
│   GND ─────► Servo GND, RC522 GND, LEDs GND                   │
└─────────────────────────────────────────────────────────────────┘
```

### Arduino #2 — SALIDA (COM4)

```
┌─────────────────────────────────────────────────────────────────┐
│  ARDUINO #2 — SALIDA                                            │
│  Firmware: arduino_exit.ino v2.0                                │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─┬─┬─┬─┬─┬─┬─┬─┬─┬──┬──┬──┬──┬──┬──┬──┬──┬──┬──┬──┬──┬──┐  │
│  │ │ │ │ │ │ │ │ │ │  │  │  │  │  │  │  │  │  │  │  │  │  │  │  │
│  └┬┴┬┴┬┴┬┴┬┴┬┴┬┴┬┴┬┴┬──┴──┴──┴──┴──┴──┴──┴──┴──┴──┴──┴──┴──┘  │
│   │ │ │ │ │ │ │ │ │ │  │  │  │  │  │  │  │  │  │  │  │  │     │
│   2 3 4 5 6 7 8 910 11 12 13  │  │  │  │  │  │  │  │  │  │     │
│         │ │ │ ││  │  │  │     RESET  A0 A1 A2 A3 A4 A5         │
│         │ │ │ ││  │  │  └── SCK ──► RC522                       │
│         │ │ │ ││  │  └───── MISO ◄── RC522                      │
│         │ │ │ ││  └──────── MOSI ──► RC522                      │
│         │ │ │ └┴────────── SS (10) ──► RC522 SDA                │
│         │ │ └──────────── LED Rojo (+) ─── 220Ω ─── GND         │
│         │ └────────────── LED Verde (+) ── 220Ω ─── GND         │
│         └──────────────────── Servo señal                        │
│                                                                  │
│   RST(9) ──► RC522 RST                                          │
│                                                                  │
│   5V ──────► Servo VCC                                          │
│   3.3V ────► RC522 VCC                                          │
│   GND ─────► Servo GND, RC522 GND, LEDs GND                   │
└─────────────────────────────────────────────────────────────────┘
```

### Arduino #3 — PARQUEO (COM5)

```
┌─────────────────────────────────────────────────────────────────┐
│  ARDUINO #3 — PARQUEO                                           │
│  Firmware: arduino_parking.ino v4.0                             │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─┬─┬─┬─┬─┬─┬─┬─┬─┬──┬──┬──┬──┬──┬──┬──┬──┬──┬──┬──┬──┬──┐  │
│  │ │ │ │ │ │ │ │ │ │  │  │  │  │  │  │  │  │  │  │  │  │  │  │  │
│  └┬┴┬┴┬┴┬┴┬┴┬┴┬┴┬┴┬┴┬──┴──┴──┴──┴──┴──┴──┴──┴──┴──┴──┴──┴──┘  │
│   │ │ │ │ │ │ │ │ │ │  │  │  │  │  │  │  │  │  │  │  │  │     │
│   2 3 4 5 6 7 8 910 11  │  │  │  │  │  │  │  │  │  │  │  │     │
│   │ │ │ │ │ │ │ │ │     RESET  A0 A1 A2 A3 A4 A5               │
│   │ │ │ │ │ │ │ │ └── LED Rojo (+) ── 220Ω ─── GND            │
│   │ │ │ │ │ │ │ └──── LED Verde2 (+) ── 220Ω ─── GND (spot4/5)│
│   │ │ │ │ │ │ └────── LED Verde1 (+) ── 220Ω ─── GND (spot3/5)│
│   │ │ │ │ │ └──────── LED Amarillo (+) ── 220Ω ─── GND         │
│   │ │ │ │ └────────── ECHO #3 ──► HC-SR04 #3 (spot5)           │
│   │ │ │ └──────────── TRIG #3 ──► HC-SR04 #3                   │
│   │ │ └────────────── ECHO #2 ──► HC-SR04 #2 (spot4)           │
│   │ └──────────────── TRIG #2 ──► HC-SR04 #2                   │
│   └────────────────── ECHO #1 ──► HC-SR04 #1 (spot3)           │
│                        TRIG #1 ──► HC-SR04 #1                  │
│                                                                  │
│   5V ──────► HC-SR04 VCC (todos) + LEDs VCC                   │
│   GND ─────► HC-SR04 GND (todos) + LEDs GND                  │
└─────────────────────────────────────────────────────────────────┘
```

### Resumen de colores de cables (recomendado)

| Color | Uso |
|-------|-----|
| Rojo | VCC / 5V |
| Naranja | 3.3V (solo para RC522) |
| Negro | GND |
| Azul | Datos digitales (señal) |
| Verde | TRIG (sensores HC-SR04) |
| Amarillo | ECHO (sensores HC-SR04) |
| Blanco | SPI (MOSI/MISO/SCK) |
