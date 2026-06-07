# SmartPark — Materiales para Exposición

## Índice
1. [Prompts para generación de imágenes](#1-prompts-para-generación-de-imágenes)
2. [Guion de video expositivo (30–45 seg)](#2-guion-de-video)
3. [Contenido del folleto (6 caras)](#3-folleto-díptico)
4. [Especificaciones de maqueta de cartón](#4-maqueta-de-cartón)
5. [Diagrama de flujo del sistema](#5-diagrama-de-flujo)
6. [Distribución en mesa de exposición](#6-distribución-en-mesa)

---

## 1. Prompts para generación de imágenes

> **Estilo general:** Fotografía de alta calidad, iluminación de estudio, estilo manual técnico LEGO / IKEA — fondo blanco, ángulo isométrico 45°, viñetas descriptivas, líneas de llamada, tipografía sans-serif limpia. Formato 4:3 o 16:9 según el soporte.

---

### IMAGEN 1 — Póster A1: Diagrama de Cableado General
**Estilo:** Diagrama técnico LEGO — fondo blanco, conexiones con líneas de colores numeradas, cada Arduino con su «caja de componentes» al estilo instrucciones de montaje.
```
Fotografía de estudio, alta definición, diagrama isométrico de sistema de estacionamiento inteligente. 
Tres placas Arduino Uno dispuestas en triángulo sobre fondo blanco. 
Cables de colores numerados conectando cada Arduino a sus componentes:
Arduino #1 izquierda → servo SG90 (señal naranja pin6) + LED verde (pin7) + LED rojo (pin8).
Arduino #2 derecha → módulo RFID RC522 (SPI pines 10,11,12,13,9) + servo SG90 (pin6).
Arduino #3 centro → 3 sensores HC-SR04 (Trig/echo individuales pines 2/3, 4/6, 7/5) + 
LED amarillo (pin8) + LED verde1 (pin9) + LED verde2 (pin10) + LED rojo (pin11).
Líneas punteadas desde PC hacia JT308 USB y hacia los 3 Arduinos (COM3, COM4, COM5).
Estilo manual de instrucciones LEGO: recuadros numerados, viñetas técnicas, 
tipografía Futura bold, iluminación limpia de estudio, sombras suaves, fondo blanco puro. 
Cada componente etiquetado con texto en español.
```
**Uso:** Impresión A1 vertical.

---

### IMAGEN 2 — Cartulina A1: Diagrama de Flujo del Sistema
**Estilo:** Diagrama de proceso LEGO — cards secuenciales con iconos minimalistas.
```
Fotografía de estudio de diagrama de flujo de proceso de ingreso y salida de vehículo.
Formato tipo «instrucciones LEGO» con 6 pasos numerados en recuadros conectados por flechas:
Paso 1: Cámara web detecta placa → icono de ojo + placa vehicular.
Paso 2: EasyOCR procesa imagen → icono de texto escaneado.
Paso 3: Lector NFC USB (JT308) lee tarjeta → icono de tarjeta + ondas.
Paso 4: Backend verifica coincidencia placa+NFC → icono de check + base de datos.
Paso 5: Arduino ENTRADA abre barrera (servo) + LED verde → icono de barrera levantada.
Paso 6: Sensor ultrasónico detecta ocupación → icono de auto estacionado + LED rojo.
Ruta de salida similar: NFC salida → Arduino SALIDA abre barrera → spot libre.
Fondo blanco, estilo manual LEGO, números grandes en círculos rojos, 
flechas gruesas azules, texto en español, iluminación uniforme de estudio.
```
**Uso:** Impresión A1 apaisada.

---

### IMAGEN 3 — Arduino #1 ENTRADA (lógica y cableado)
**Estilo:** Primer plano tipo «pieza LEGO» con despiece.
```
Primer plano fotográfico de Arduino Uno sobre base blanca. 
El Arduino está conectado a: servo SG90 (naranja=pin6, rojo=5V, marrón=GND), 
LED verde con resistencia 220Ω (ánodo=pin7), LED rojo con resistencia (ánodo=pin8).
Recuadro tipo LEGO con viñeta: 
"Función: Control de barrera de entrada + luces de autorización".
"Protocolo serial: COM3, 9600 baud".
Lista de comandos: OPEN → servo 90°, CLOSE → servo 0°, DENIED → LED rojo 2s, 
SET_GREEN → LED verde on, SET_RED → LED rojo on, LEDS_OFF apaga todo.
Destacar con recuadro naranja: "Anti-stall: detach() tras 1.5s sin movimiento".
Estilo manual técnico LEGO, fondo blanco, texto Futura, sombras suaves, 
líneas de llamada señalando cada pin con texto descriptivo.
```
**Uso:** Impresión tamaño carta / A4.

---

### IMAGEN 4 — Arduino #2 SALIDA (cableado y lógica)
**Estilo:** Plano detalle LEGO.
```
Primer plano fotográfico de Arduino Uno. Conectado a: módulo RFID RC522 
(SS=pin10, SCK=pin13, MOSI=pin11, MISO=pin12, RST=pin9, VCC=3.3V, GND=GND) 
y servo SG90 (naranja=pin6, rojo=5V, marrón=GND).
Recuadro: "Función: Control de barrera de salida + lectura NFC (RC522)".
"Protocolo serial: COM4, 9600 baud".
Lista de comandos: OPEN → servo 90°, CLOSE → servo 0°, 
NFC_SWIPE:UID → reenvía UID al agente.
Recuadro naranja: "Anti-stall: detach() tras 1.5s".
Flecha indicando: "RFID usa SPI (3.3V!) — NO conectar a 5V".
Estilo manual LEGO, fondo blanco, viñetas técnicas.
```
**Uso:** Impresión A4.

---

### IMAGEN 5 — Arduino #3 PARQUEO (sensores + LEDs)
**Estilo:** Despiece LEGO con todos los componentes.
```
Vista superior de Arduino Uno con 3 sensores HC-SR04 distribuidos alrededor 
y 4 LEDs con resistencias. 
Conexiones visibles:
Sensor1 TRIG=pin2 (azul) ECHO=pin3 (verde) → apunta a spot2.
Sensor2 TRIG=pin4 (azul) ECHO=pin6 (verde) → apunta a spot3.
Sensor3 TRIG=pin7 (azul) ECHO=pin5 (verde) → apunta a spot4.
LED amarillo (pin8) = reserva, LED verde1 (pin9) = spot2 libre, 
LED verde2 (pin10) = spot3 libre, LED rojo (pin11) = cualquier spot ocupado.
Recuadro LEGO: "Función: Monitoreo de ocupación + LEDs de estado visual".
"Protocolo: COM5, 9600 baud". "Round-robin: 50µs entre sensores, ~22 lecturas/s".
Tabla de verdad de LEDs en recuadro gris.
Estilo manual LEGO, fondo blanco, líneas de llamada de colores.
```
**Uso:** Impresión A4.

---

### IMAGEN 6 — Boceto del Proyecto (cartulina)
**Estilo:** Render arquitectónico LEGO — maqueta conceptual.
```
Render fotorrealista estilo maqueta arquitectónica LEGO de sistema de estacionamiento inteligente.
Vista aérea isométrica 45°.
Edificio de cartón gris de 60×50×60 cm con techo removible.
3 niveles de estacionamiento marcados con líneas de puesto:
Puesto 1 (planta baja, izquierda) — entrada con barrera SG90 + LED verde/rojo.
Puestos 2,3,4 (distribuidos en niveles) — cada uno con sensor ultrasónico HC-SR04 apuntando al piso.
Lector RFID RC522 en rampa de salida.
Caseta exterior (10×10×8 cm) contiene Arduino #3 PARQUEO oculto.
Cables visibles estilo LEGO Technic desde cada sensor hacia la caseta exterior.
PC laptop abierta mostrando dashboard web (Vista Guardia) con mapa de ocupación.
Lector USB JT308 conectado al laptop.
Fondo neutro beige claro, iluminación suave de estudio, sombras proyectadas nítidas.
Etiquetas flotantes: "ENTRADA", "SALIDA", "PARQUEO", "CASETA ARDUINO", "PC".
Estilo LEGO Architecture + manual de instrucciones.
```
**Uso:** Cartulina tamaño A1.

---

### IMAGEN 7 — Folleto: Portada (cara 1)
```
Fotografía de estudio de estacionamiento inteligente minimalista.
Maqueta de cartón con 3 pisos vista frontal, luces LED en funcionamiento 
(rojo en puestos ocupados, verde en libres, amarillo en reservados).
Arriba texto grande: "SMARTPARK — Estacionamiento Inteligente".
Subtítulo: "Detección de placa + NFC + IoT". 
Estilo portada de manual LEGO, fondo blanco, tipografía Futura Extra Bold, 
esquema de colores azul corporativo #2563EB y blanco.
```
**Uso:** Cara frontal del folleto (impresión ambas caras, papel brillante A4 doblado en 3).

---

### IMAGEN 8 — Folleto: Interior izquierdo (cara 2)
```
Split screen estilo instructivo LEGO.
Izquierda: mano señalando placa vehicular frente a cámara web de laptop.
Derecha: pantalla mostrando "PLACA DETECTADA: ABC-123".
Flecha conectando ambas escenas. 
Texto: "1. Captura de placa con EasyOCR".
Fondo blanco, iconos minimalistas azules, tipografía limpia.
```
**Uso:** Cara interior izquierda del folleto.

---

### IMAGEN 9 — Folleto: Interior centro (cara 3)
```
Split screen estilo instructivo LEGO.
Izquierda: mano acercando tarjeta RFID a lector USB JT308.
Derecha: icono de verificación + "8A3F229C → USUARIO VERIFICADO".
Flecha conectando. 
Texto: "2. Verificación NFC".
Fondo blanco, iconos verdes, tipografía limpia.
```
**Uso:** Cara interior centro del folleto.

---

### IMAGEN 10 — Folleto: Interior derecho (cara 4)
```
Split screen estilo instructivo LEGO.
Izquierda: barrera SG90 levantada (servo a 90°), LED verde encendido.
Derecha: auto pasando la barrera.
Flecha. Texto: "3. Barrera OPEN + LED verde → Ingreso autorizado".
Fondo blanco.
```
**Uso:** Cara interior derecha del folleto.

---

### IMAGEN 11 — Folleto: Reverso izquierdo (cara 5)
```
Diagrama simplificado de 3 Arduinos + PC + sensores.
Estilo infografía LEGO minimalista: iconos de cada componente 
con flechas de conexión serial (COM3, COM4, COM5).
Texto: "Arquitectura del Sistema — 3 Arduinos independientes 
coordinados por un agente central en Python."
Fondo blanco, esquema azul/gris.
```
**Uso:** Cara reverso izquierdo del folleto.

---

### IMAGEN 12 — Folleto: Reverso derecho (cara 6)
```
Mockup de dashboard web "Vista Guardia" en laptop.
Mostrando: cámara en vivo, indicador de detección, log de detecciones ALPR,
barra de ocupación (libre/ocupado/reservado), alertas del sistema.
Texto: "Dashboard en tiempo real — WebSocket + FastAPI".
Abajo: datos de contacto / Universidad / créditos del proyecto.
Fondo blanco.
```
**Uso:** Cara reverso derecho del folleto.

---

### IMAGEN 13 — Maqueta: Edificio de cartón (referencia)
```
Fotografía de estudio de maqueta arquitectónica LEGO.
Edificio de cartón gris de 3 niveles, 60 cm ancho × 50 cm alto × 60 cm fondo.
Fachada con ventanas cuadradas recortadas, techo plano desmontable.
Rampa de acceso en planta baja, barrera SG90 en miniatura.
Cables de colores saliendo por la parte trasera hacia una caseta externa.
Estilo maqueta escolar profesional con acabados limpios.
Iluminación de estudio, fondo blanco.
```
**Uso:** Referencia para construcción de maqueta física.

---

## 2. Guion de video

**Duración:** 30–45 segundos  
**Formato:** Video expositivo simple, cámara fija, plano medio del expositor + inserts de pantalla/maqueta  
**Estilo:** Explicación clara y directa, tipo LEGO «construye tu idea»

---

### Escena 1 — Introducción (0–8s)

| Visual | Audio |
|--------|-------|
| Expositor frente a maqueta. Cámara fija, plano medio. Maqueta iluminada. | **«Imagina un estacionamiento que te reconoce apenas llegas. Sin ticket, sin tarjeta de papel. Solo tu placa y tu NFC. Eso es SmartPark.»** |

### Escena 2 — El problema (8–14s)

| Visual | Audio |
|--------|-------|
| Insert: pantalla de laptop mostrando Vista Guardia con cámara + detección. Sobreimpreso: texto «PLACA DETECTADA». | **«La cámara del laptop captura tu placa, EasyOCR la reconoce, y el sistema la asocia a tu perfil en segundos.»** |

### Escena 3 — Verificación NFC (14–22s)

| Visual | Audio |
|--------|-------|
| Insert: mano acercando tarjeta al lector JT308 USB. Sobreimpreso: UID + «VERIFICADO». | **«Luego pasas tu tarjeta NFC por el lector USB. El agente en Python cruza los datos: placa + NFC deben coincidir con un usuario registrado.»** |

### Escena 4 — Barrera + Ocupación (22–30s)

| Visual | Audio |
|--------|-------|
| Insert: barrera SG90 levantándose, LED verde. Transición a maqueta: auto entrando, LED de puesto cambia a rojo. | **«Si todo coincide, el Arduino de entrada levanta la barrera y enciende el LED verde. Adentro, los sensores ultrasónicos detectan el auto y marcan el puesto como ocupado.»** |

### Escena 5 — Salida + Cierre (30–38s)

| Visual | Audio |
|--------|-------|
| Insert: lector RC522 en salida, barrera levantándose. Transición a dashboard: puesto vuelve a verde. | **«Para salir, pasas tu NFC por el lector de salida. La barrera se abre y el puesto se libera automáticamente. Todo en tiempo real.»** |

### Escena 6 — Cierre (38–45s)

| Visual | Audio |
|--------|-------|
| Vuelta a plano medio del expositor con maqueta. Texto final: «SMARTPARK — Universidad [Nombre]». | **«Tres Arduinos, un agente Python y un dashboard web. SmartPark: estacionamiento inteligente, simple y escalable. ¿Preguntas?»** |

---

### Storyboard rápido (para grabar)

| Tiempo | Toma | Duración |
|--------|------|----------|
| 0s | Expositor + maqueta (plano medio fijo) | 8s |
| 8s | Insert pantalla laptop — cámara + placa detectada | 6s |
| 14s | Insert mano + lector JT308 — NFC | 8s |
| 22s | Insert barrera + LED — Transición maqueta auto entrando | 8s |
| 30s | Insert RC522 salida — dashboard puesto libre | 8s |
| 38s | Expositor + maqueta — cierre | 7s |

**Recomendación:** El video se graba en UNA SOLA TOMA fija (expositor + maqueta de fondo) y los inserts se editan encima. Total: ~45 segundos.

---

## 3. Folleto díptico

**Especificaciones físicas:** Papel brillante A4 (21×29.7 cm), doblado en 3 cuerpos (7×29.7 cm cada panel). Impresión a doble cara = 6 caras.

### Cara 1 — Portada (panel exterior frontal, 7×29.7 cm)
```
[IMAGEN 7] — Maqueta con LEDs funcionando

SMARTPARK
Estacionamiento Inteligente
Detección de Placa + NFC + IoT

Universidad [Nombre] — Proyecto de Sistemas Embebidos 2026
```

### Cara 2 — Panel interior izquierdo (7×29.7 cm)
```
[IMAGEN 8] — Cámara + placa detectada

1. CAPTURA DE PLACA
   - Cámara web del laptop captura el frame
   - EasyOCR procesa y extrae el texto
   - Backend valida contra base de datos
   - Placa queda en estado "pendiente NFC"
```

### Cara 3 — Panel interior centro (7×29.7 cm)
```
[IMAGEN 9] — NFC + verificación

2. VERIFICACIÓN NFC
   - Usuario pasa tarjeta por lector JT308 USB
   - Agente Python recibe el UID (ej: 8A3F229C)
   - Backend cruza placa + NFC contra BD
   - Si coinciden → AUTORIZADO
```

### Cara 4 — Panel interior derecho (7×29.7 cm)
```
[IMAGEN 10] — Barrera abierta + LED verde

3. INGRESO FÍSICO
   - Arduino ENTRADA (COM3) recibe OPEN
   - Servo SG90 gira barrera a 90°
   - LED verde se enciende
   - Auto pasa, sensor detecta ocupación
   - LED rojo en dashboard

   SALIDA: NFC en RC522 → Arduino SALIDA (COM4) → OPEN → barrera se levanta
```

### Cara 5 — Panel reverso izquierdo (7×29.7 cm)
```
[IMAGEN 11] — Diagrama de 3 Arduinos

ARQUITECTURA DEL SISTEMA

PC (Windows)
├── COM3 → Arduino ENTRADA → Servo + LEDs
├── COM4 → Arduino SALIDA  → RC522 + Servo
└── COM5 → Arduino PARQUEO → 3 HC-SR04 + 4 LEDs

RFID USB JT308 → PC (HID keyboard wedge)
Cámara web → EasyOCR → Backend FastAPI
Dashboard → React + WebSocket en tiempo real

Backend: Python FastAPI + SQLite
Frontend: React + Tailwind + Vite
Agente: Python + pyserial + requests
```

### Cara 6 — Panel reverso derecho (7×29.7 cm)
```
[IMAGEN 12] — Dashboard web

DASHBOARD EN TIEMPO REAL
- Vista Guardia: cámara en vivo + detecciones ALPR
- Mapa de ocupación: libre/ocupado/reservado
- Historial de movimientos con hora exacta
- Alertas del sistema
- Panel de administración: usuarios, vehículos, reservas

Accesible desde cualquier dispositivo en la misma red
http://localhost:5173

SmartPark 2026 — Proyecto Universitario
```

---

## 4. Maqueta de cartón

### Dimensiones
| Medida | Valor |
|--------|-------|
| Ancho (frente) | 60 cm |
| Alto | 50 cm |
| Fondo (lateral) | 60 cm |

### Estructura
```
        ┌─────────────────────────────────────┐  ← Techo (desmontable)
        │   Nivel 3  (spot 4)                  │  50 cm
        ├─────────────────────────────────────┤
        │   Nivel 2  (spots 2 y 3)            │
        ├─────────────────────────────────────┤
        │   Nivel 1  (entrada + salida)        │
        │   ┌──────────┐        ┌──────────┐   │
        │   │ BARRERA   │        │ BARRERA  │   │
        │   │ ENTRADA   │        │ SALIDA   │   │
        │   └──────────┘        └──────────┘   │
        └─────────────────────────────────────┘
        ├────── 60 cm ──────┤
```

### Materiales
- Cartón corrugado (grosor 3–5 mm)
- Pegamento blanco o silicona fría
- Cúter / tijeras
- Pintura acrílica gris (opcional)
- Cinta adhesiva negra para bordes

### Distribución de componentes

| Componente | Ubicación en maqueta |
|------------|----------------------|
| Barrera ENTRADA (SG90) | Nivel 1, lado izquierdo, frente |
| LED verde + rojo ENTRADA | Junto a barrera entrada |
| Lector NFC SALIDA (RC522) | Nivel 1, lado derecho (rampa salida) |
| Barrera SALIDA (SG90) | Junto a RC522 |
| Sensor HC-SR04 #1 (spot 2) | Nivel 2, techo, apuntando hacia abajo |
| Sensor HC-SR04 #2 (spot 3) | Nivel 2, techo, apuntando hacia abajo |
| Sensor HC-SR04 #3 (spot 4) | Nivel 3, techo, apuntando hacia abajo |
| LED amarillo + verdes + rojo | Panel frontal visible (frente de maqueta) |
| Cables | Canaleta trasera hacia caseta exterior |

### Caseta exterior para Arduino #3 (PARQUEO)
```
Dimensiones: 10 cm ancho × 8 cm alto × 10 cm fondo
Ubicación: Detrás de la maqueta, a 15 cm de distancia
Color: Cartón gris o pintado blanco
Ventilación: Ranuras en laterales
Acceso: Tapa frontal desmontable
```
**Dentro de la caseta:**
- Arduino Uno #3 (PARQUEO) con shield de conexiones
- Protoboard con resistencias 220Ω × 4
- Cables de sensores que entran desde la maqueta al Arduino
- Cable USB que sale desde Arduino a la PC (COM5)

### Rompe muelles y parachoques
- **Rompe muelles:** Tiras de cartón de 2 cm de alto × 58 cm de largo, pintadas de amarillo y negro (patrón alternado). Pegadas en el piso de la entrada.
- **Parachoques:** Bloques de cartón de 5×2×20 cm pintados de blanco con franja roja reflectante. Ubicados al final de cada spot en Nivel 2 y 3.

---

## 5. Diagrama de flujo

### Flujo de INGRESO
```
[1] Cámara captura frame (cada 3s desde el browser)
    │
[2] POST /api/alpr/detect → EasyOCR extrae texto
    │
[3] ¿Placa válida y registrada?
    ├── No → "NO REGISTRADA" en overlay, descarta
    └── Sí → _pending_plates[placa] = {user_id, timestamp}
              │
[4] Lector USB JT308 recibe UID
    │
[5] POST /api/hardware/nfc-arrival
    │
[6] ¿NFC coincide con placa pendiente?
    ├── No → LED rojo + DENIED en overlay
    └── Sí →
           ├── Arduino ENTRADA → OPEN (servo 90°) + LED verde
           ├── Backend → reservation.active + spot.occupied
           ├── WebSocket broadcast → mapa actualiza
           ├── 5s espera
           └── Arduino ENTRADA → CLOSE (servo 0°)
```

### Flujo de SALIDA
```
[1] RC522 detecta tarjeta → NFC_SWIPE:UID
    │
[2] POST /api/hardware/nfc-exit
    │
[3] ¿Reserva activa para este UID?
    ├── No → DENIED en serial
    └── Sí →
           ├── Arduino SALIDA → OPEN (servo 90°)
           ├── Backend → reservation.completed + spot.free
           ├── WebSocket broadcast → mapa actualiza
           ├── 5s espera
           └── Arduino SALIDA → CLOSE (servo 0°)
```

### Tabla de comandos seriales

| Comando | Destino | Acción |
|---------|---------|--------|
| `OPEN` | COM3, COM4 | Servo a 90° (barrera arriba) |
| `CLOSE` | COM3, COM4 | Servo a 0° (barrera abajo) |
| `DENIED` | COM3 | LED rojo 2s |
| `SET_GREEN` | COM3 | LED verde ON |
| `SET_RED` | COM3 | LED rojo ON |
| `LEDS_OFF` | COM3 | Apaga LEDs |
| `PING` | COM3, COM4, COM5 | Responde `PONG` |
| `SET_LED:<spot>:<color>` | COM5 | Controla LEDs parqueo |
| `SPOT:<id>:<status>` | COM5 (←) | Reporte de sensor |

---

## 6. Distribución en mesa

```
┌─────────────────────────────────────────────────────────────┐
│                         MESA DE EXPOSICIÓN                    │
│                                                               │
│    ┌──────────────────────────────────────────┐               │
│    │         MAQUETA DE CARTÓN 60×50×60        │              │
│    │  [Entrada]                    [Salida]     │              │
│    │  ┌──────┐  N2(spots 2,3)     ┌──────┐     │  PARED
│    │  │SG90  │  N3(spot 4)        │RC522 │     │  ───────
│    │  │LEDs  │                     │SG90  │     │
│    │  └──────┘                     └──────┘     │
│    └──────────────────────────────────────────┘              │
│              │                                     │
│              │ Cables                              │
│              ▼                                     │
│    ┌──────────────┐    ┌──────────┐                │
│    │ CASETA       │    │ LAPTOP   │                │
│    │ ARDUINO #3   │    │ (Monitor)│                │
│    │ (PARQUEO)    │    │ JT308    │                │
│    └──────────────┘    │ RC522 #2 │                │
│                        └──────────┘                │
│                                                               │
│    ┌──────────┐  ┌──────────┐  ┌─────────────────┐           │
│    │ POSTER   │  │ FOLLETOS │  │ BOCETO CARTULINA│           │
│    │ A1       │  │ (pila)   │  │ A1              │           │
│    │ CABLEADO │  │          │  │                 │           │
│    └──────────┘  └──────────┘  └─────────────────┘           │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```
