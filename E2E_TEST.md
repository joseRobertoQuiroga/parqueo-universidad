# Prueba End-to-End: Entrada

## 1. Iniciar servicios

```bash
start_smartpark.bat
```

Esto abre 3 ventanas: Backend (:8000), Frontend (:5173), Agent (COM3/4/5 + JT308 + cámara).

## 2. Abrir Frontend

http://localhost:5173

## 3. Registrar usuario en GUI

Pestaña **Administración** → Sección *Gestión de Usuarios*:

| Campo | Ejemplo |
|---|---|
| Nombre completo | `Carlos Pérez` |
| Correo electrónico | `carlos@smartpark.com` |
| Rol | Usuario Regular |
| Placa | `ABC-123` |
| Modelo | `Toyota Corolla` |
| Color | `Gris` |
| NFC UID | `8A3F229C` (o presiona **Leer NFC** y acerca la tarjeta al JT308) |

→ Presiona **Registro Completo**

Verás al usuario aparecer en la tabla de abajo con su placa y NFC.

## 4. Crear reserva en GUI

En la misma pestaña **Administración**, sección *Generar Reserva Directa*:

| Campo | Selección |
|---|---|
| Usuario | `Carlos Pérez (carlos@smartpark.com)` |
| Puesto (Solo Libres) | `A01` (o el que esté libre) |

→ Presiona **Crear Reserva Urgente**

Verás el puesto A01 cambiar a **RESERVED** (azul) en el mapa.

## 5. Probar entrada desde la GUI

Cambia a la pestaña **Guardia (Cámaras)**. Verás:

- Cámara en vivo (laptop integrada, índice 0)
- Panel de estado del estacionamiento a la izquierda
- Registro en vivo a la derecha

## 6. Simular detección de placa

Ejecuta en otra terminal:

```bash
cd raspberry_agent
..\backend\venv\Scripts\python.exe -c "
import requests
r = requests.post('http://localhost:8000/api/hardware/plate-arrival',
                  json={'plate': 'ABC-123'})
print(r.json())
"
```

En el frontend (pestaña Guardia) verás aparecer:
```
┌──────────────────────────┐
│    ?                     │
│    ABC-123               │
│    DETECTADA             │
│    Carlos Pérez          │
└──────────────────────────┘
```
(overlay amarillo con la placa + estado "DETECTADA")

## 7. Acercar tarjeta al JT308

Acerca la tarjeta NFC `8A3F229C` al lector USB.

En el frontend (pestaña Guardia) verás el overlay cambiar a verde:
```
┌──────────────────────────┐
│    ✓                     │
│    ABC-123               │
│    VERIFICADO            │
│    Carlos Pérez          │
└──────────────────────────┘
```

En la ventana del Agent verás:
```
[RFID-USB] UID recibido: 8A3F229C
✅ NFC AUTORIZADO (USB): 8A3F229C
>>> OPEN
```

## 8. Verificar cambios

| Dónde | Qué ver |
|---|---|
| **Mapa** (pestaña Visitante) | Puesto A01 → **OCCUPIED** (rojo) |
| **Guardia** | Overlay verde con check ✓ |
| **Registro en vivo** (Guardia) | `ACCESO AUTORIZADO: Carlos Pérez - Placa ABC-123 - Puesto A01` |
| **Administración** → KPIs | Tasa de ocupación aumenta, puesto A01 ocupado |
| **Administración** → Movimientos | Nueva fila: Entrada / Carlos Pérez / ABC-123 / A01 / Activo |
| **Ventana Agent** | `>>> OPEN` → `>>> CLOSE` (5s después) |
| **Arduino físico** | Servo 90°, LED Verde → 5s → Servo 0°, LEDs off |

## 9. Prueba automática (todo-en-uno)

También puedes usar el script que crea usuario + reserva + simula la entrada:

```bash
cd raspberry_agent
..\backend\venv\Scripts\python.exe end_to_end_test.py --simulate
```

O con hardware real (espera tarjeta NFC por JT308):

```bash
..\backend\venv\Scripts\python.exe end_to_end_test.py --plate ABC-123 --nfc 8A3F229C --name Carlos
```
