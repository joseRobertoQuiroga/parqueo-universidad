# Guía de Conexiones Físicas, Instalación y Pruebas - SmartPark Hardware

Esta guía detalla el conexionado completo de los componentes del módulo de **Entrada y Parqueo Principal** utilizando un **Arduino Uno**, su conexión serial a la **Raspberry Pi**, y la comunicación de esta última con el servidor central FastAPI.

---

## 1. 🎛️ Esquema de Pines del Arduino Uno

Para controlar todos los componentes con un único Arduino Uno (que posee pines limitados), se utiliza una técnica de multiplexado inverso para los LEDs de parqueo. Esto nos permite controlar **tanto el LED Rojo como el Verde de cada puesto utilizando un solo pin digital**.

### Circuito Inteligente de 1 Pin para Doble LED (Rojo/Verde)
Para cada puesto (A02 a A07), conecta los LEDs al pin del Arduino de la siguiente manera:
1. **LED Rojo:** Conecta el **Ánodo (+)** al pin del Arduino y el **Cátodo (-)** a `GND` (a través de una resistencia de 220 $\Omega$).
2. **LED Verde:** Conecta el **Ánodo (+)** a la línea de `5V` (a través de una resistencia de 220 $\Omega$) y el **Cátodo (-)** al mismo pin del Arduino.

**Funcionamiento:**
* **Pin en HIGH (5V):** El LED Rojo recibe 5V y se enciende. El LED Verde tiene 5V en ambos extremos (VCC y Pin), por lo que se apaga. (Representa **Ocupado / Reservado**).
* **Pin en LOW (0V):** El LED Rojo tiene 0V en ambos extremos y se apaga. El LED Verde recibe corriente de VCC hacia el pin a 0V, encendiéndose. (Representa **Libre**).

---

### 🔌 Tabla de Cableado del Arduino Uno

| Componente | Pin Componente | Pin Arduino Uno | Notas |
| :--- | :--- | :--- | :--- |
| **Lector RFID-RC522** | VCC | **3.3V** | ⚠️ *¡No conectar a 5V!* |
| | RST | **Pin 9** | Reset |
| | GND | **GND** | Tierra común |
| | MISO | **Pin 12** | SPI MISO |
| | MOSI | **Pin 11** | SPI MOSI |
| | SCK | **Pin 13** | SPI SCK |
| | SDA (SS) | **Pin 10** | SPI SS |
| **Servo SG90 (Barrera)**| PWM (Naranja) | **Pin 3** | Control servo |
| | VCC (Rojo) | **5V / Externa** | Alimentación |
| | GND (Marrón) | **GND** | Tierra común |
| **Ultrasonido HC-SR04** | VCC | **5V** | Alimentación |
| (Puesto A01) | TRIG | **Pin 4** | Disparo |
| | ECHO | **Pin 5** | Retorno de señal |
| | GND | **GND** | Tierra común |
| **LEDs Acceso (Entrada)**| LED Verde Ánodo | **Pin 7** | Acceso Autorizado (con resistor) |
| | LED Rojo Ánodo | **Pin 8** | Acceso Denegado (con resistor) |
| **LEDs Puestos (1 Pin)**| Puesto A02 | **Pin 2** | Controla LED Rojo 2 / Verde 2 |
| | Puesto A03 | **Pin 6** | Controla LED Rojo 3 / Verde 3 |
| | Puesto A04 | **Pin A0** | Usado como pin digital |
| | Puesto A05 | **Pin A1** | Usado como pin digital |
| | Puesto A06 | **Pin A2** | Usado como pin digital |
| | Puesto A07 | **Pin A3** | Usado como pin digital |

---

## 2. 🎚️ Conexión de Dispositivos (Topología)

```mermaid
graph TD
    subgraph "Nube / Red Local"
        Server["Servidor Central (PC)<br>FastAPI + Base de Datos"]
    end

    subgraph "Módulo de Entrada (Borde)"
        RPi["Raspberry Pi 3 / 4<br>(Ejecuta agent.py)"]
        Cam["Cámara USB / PiCam<br>(ALPR Entrada)"]
        Arduino["Arduino Uno<br>(Maneja Sensores/Actuadores)"]
        
        RFID["Lector RFID-RC522"]
        Servo["Servo Barrera SG90"]
        US["Sensor Ultrasonido HC-SR04<br>(Puesto A01)"]
        LEDs_A["LEDs de Acceso<br>(Verde / Rojo)"]
        LEDs_P["12 LEDs de Parqueo<br>(A02 - A07)"]
    end

    Server <-->|Wi-Fi / Ethernet<br>HTTP REST + WebSockets| RPi
    RPi <-->|Cable USB Serial<br>9600 Baudios| Arduino
    RPi <-.-|Captura de Video| Cam
    
    Arduino <-->|SPI| RFID
    Arduino -->|PWM| Servo
    Arduino <-->|Trig/Echo| US
    Arduino -->|Digital Out| LEDs_A
    Arduino -->|Digital Out| LEDs_P
```

### A. Arduino a Raspberry Pi
* Se conecta directamente mediante un **cable USB tipo A-B** estándar.
* Este cable provee la alimentación de 5V al Arduino y establece la comunicación serial bidireccional a 9600 baudios.

### B. Raspberry Pi al Servidor Central (PC)
* Ambos dispositivos deben estar conectados al mismo enrutador Wi-Fi o switch Ethernet.
* La Raspberry Pi se conecta al backend a través del protocolo **HTTP** (para enviar peticiones de placas y estados de parqueo) y **WebSockets** (para recibir instantáneamente actualizaciones del mapa del parqueo y prender los LEDs).

---

## 3. 🛠️ Guía de Instalación Física y de Software

### Paso 1: Cableado en Protoboard
1. Conecta el Arduino al protoboard usando las líneas de `5V` (roja) y `GND` (azul).
2. Coloca los 12 LEDs de parqueo correspondientes a los 6 puestos (A02 a A07). Implementa el circuito de **1 pin para doble LED** detallado arriba para cada puesto.
3. Conecta el sensor ultrasónico colocándolo en el puesto físico A01.
4. Fija el servomotor SG90 a tu maqueta o barrera y conéctalo al Pin 3.
5. Conecta el módulo lector RFID-RC522 utilizando cables dupont cortos (los cables largos de SPI pueden causar ruido y lecturas fallidas).

### Paso 2: Carga del Firmware en Arduino Uno
1. Instala el IDE de Arduino en tu computadora.
2. Ve a **Programa -> Incluir Librería -> Administrar Bibliotecas** e instala:
   - **MFRC522** (por GithubCommunity) para el lector RFID.
3. Abre el archivo `arduino_gateway.ino` generado en la raíz de tu proyecto.
4. Conecta tu Arduino Uno a la PC, selecciona la placa **Arduino Uno**, el puerto COM correspondiente y presiona **Subir (Upload)**.

### Paso 3: Configurar la Raspberry Pi
1. Abre una consola en tu Raspberry Pi y clona la carpeta `raspberry_agent`.
2. Instala los requerimientos:
   ```bash
   pip install -r requirements.txt
   ```
3. Edita `agent.py` y asegúrate de que `BACKEND_HOST` coincida con la dirección IP local de tu PC servidor.

---

## 4. 🧪 Guía de Pruebas y Diagnóstico

Para validar que todo funciona adecuadamente antes del montaje definitivo, realiza las siguientes pruebas secuenciales:

### Prueba A: Prueba de Comunicación Serial (PC a Arduino)
1. Abre el IDE de Arduino y selecciona **Monitor Serie** (configurado a 9600 baudios y `Ambos NL & CR`).
2. Escribe el comando `OPEN` y presiona enter. El servo debe girar a 90° y encenderse el LED verde de acceso.
3. Escribe `CLOSE` y presiona enter. El servo debe regresar a 0° y apagarse el LED verde.
4. Escribe `SET_LED:2:RED` y presiona enter. El LED de simulación del Puesto A02 debe cambiar a color Rojo.
5. Escribe `SET_LED:2:GREEN`. El LED del Puesto A02 debe cambiar a Verde.

### Prueba B: Prueba del Lector RFID
1. Abre el Monitor Serie.
2. Pasa un llavero o tarjeta RFID por el lector RC522.
3. Deberías ver en la consola un texto similar a: `NFC_SWIPE:8A3F229C`. Apunta estos códigos UID para ingresarlos en tu base de datos del backend.

### Prueba C: Prueba del Sensor Ultrasónico (Puesto A01)
1. Coloca tu mano o un objeto a menos de 80 cm del sensor HC-SR04.
2. Deberías ver en el Monitor Serie: `SPOT:1:OCCUPIED`.
3. Retira el objeto. Deberías ver en el Monitor Serie: `SPOT:1:FREE`.

---

## ⚠️ Puntos Críticos y Consejos de Estabilidad
* **Alimentación del Servo:** El servo SG90 puede funcionar con los 5V del Arduino Uno para pruebas rápidas. Sin embargo, si el servo vibra o el Arduino se reinicia al moverse, es porque consume demasiada corriente. Conecta una fuente de alimentación externa de 5V al servo y une el pin GND de la fuente externa con el GND del Arduino.
* **Ruido en RFID:** Si el lector RFID no detecta tarjetas o da errores de comunicación, acorta los cables SPI. No uses cables dupont de más de 20 cm para el RC522.
* **Tierra Común:** Asegúrate de que **todos los GND** (Raspberry Pi, Arduino Uno y fuentes externas) estén conectados eléctricamente entre sí.
