# Validación de Entrada — SmartPark

## Flujo completo

```
1. CAMARA detecta placa
   → POST /api/hardware/plate-arrival
   → Backend: verifica placa, guarda como pendiente 30s
   → WS: plate_detected {plate, status: "pending_nfc", user}
   
2. USUARIO acerca tarjeta al JT308 (USB)
   → JT308 teclea el UID + Enter
   → Agent: captura UID → POST /api/hardware/nfc-arrival
   → Backend: verifica NFC + placa pendiente + reserva
   → Si OK: authorized=True, Agent envía OPEN al Arduino
   → Si NO: authorized=False, Agent envía DENIED

3. ARDUINO recibe comando
   → OPEN:   servo 90°, LED Verde ON, 5s → CLOSE
   → DENIED: LED Rojo parpadea 3 veces
```

## Escenarios de validación

### Escenario A — Acceso exitoso (todo correcto)

| Paso | Acción | Resultado esperado |
|---|---|---|
| Prereq | Usuario tiene placa + NFC + reserva activa | seed.py ya crea estos datos |
| 1 | Placa `ABC-123` detectada | ✅ `plate_verified: true`, WS `pending_nfc` |
| 2 | NFC `8A3F229C` en JT308 | ✅ `authorized: true` |
| 3 | Arduino recibe OPEN | ✅ Servo 90°, LED Verde |
| 4 | 5s después → CLOSE | ✅ Servo 0°, LEDs off |
| 5 | Puesto cambia a `occupied` | ✅ WS `spot_update` |

### Escenario B — Placa no registrada

| Paso | Acción | Resultado esperado |
|---|---|---|
| 1 | Placa `XYZ-000` detectada | ❌ `authorized: false`, WS `unregistered` |
| 2 | NFC no importa | No se procesa (no hay pending_plate) |

### Escenario C — NFC sin placa primero

| Paso | Acción | Resultado esperado |
|---|---|---|
| 1 | No se detectó placa | — |
| 2 | NFC `8A3F229C` en JT308 | ❌ `authorized: false` — "Debe detectarse la placa por cámara antes del NFC" |

### Escenario D — NFC no registrada

| Paso | Acción | Resultado esperado |
|---|---|---|
| 1 | Placa `ABC-123` detectada | ✅ `plate_verified: true` |
| 2 | NFC `DEADBEEF` en JT308 | ❌ `authorized: false` — "Tarjeta NFC no registrada" |

### Escenario E — NFC correcta pero sin reserva

| Paso | Acción | Resultado esperado |
|---|---|---|
| Prereq | El usuario no tiene reserva para hoy | — |
| 1 | Placa `ABC-123` detectada | ✅ `plate_verified: true` |
| 2 | NFC `8A3F229C` en JT308 | ❌ `authorized: false` — "no tiene reserva activa" |

## LEDs según resultado

| LED | Significado |
|---|---|
| 🔴 Parpadea 3 veces | Acceso DENIED (placa/NFC/reserva inválida) |
| 🟢 Fijo | Acceso OPEN, barrera subiendo |
| ⚪ Apagado | Estado normal, esperando |

## Comandos seriales del Arduino de entrada

| Enviar | Respuesta | Acción física |
|---|---|---|
| `PING` | `OK:PONG` | Ninguna |
| `OPEN` | `OK:OPEN` | Servo 90°, LED verde |
| `CLOSE` | `OK:CLOSE` | Servo 0°, LEDs off |
| `DENIED` | `OK:DENIED` | LED rojo parpadea 3x |
| `SET_GREEN` | `OK:SET_GREEN` | LED verde |
| `SET_RED` | `OK:SET_RED` | LED rojo |
| `LEDS_OFF` | `OK:LEDS_OFF` | LEDs apagados |

## Ejecutar validación automática

```bash
cd raspberry_agent
..\backend\venv\Scripts\python.exe validate_entry.py
```

Esto hará:
1. Ping a COM3 → espera `OK:PONG`
2. Verifica backend → espera 200 OK
3. Lista usuarios registrados
4. Simula placa (opcional con `-p ABC-123`)
5. Espera tarjeta NFC real por el JT308
6. Muestra resultado y estado de LEDs
