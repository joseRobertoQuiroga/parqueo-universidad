# Diseño de Software Orientado a Objetos (UML) - SmartPark

Este documento detalla el diseño de clases, atributos, métodos y relaciones para las tres capas principales del ecosistema SmartPark: **Backend (FastAPI)**, **Agente IoT (Raspberry Pi)** y **Frontend (React)**.

---

## 📊 Diagrama General de Clases UML (Mermaid)

```mermaid
classDiagram
    direction TB

    %% ──────────────────────────────────────────────────────────
    %% BACKEND LAYER
    %% ──────────────────────────────────────────────────────────
    class DatabaseEngine {
        +str SQLALCHEMY_DATABASE_URL
        +Engine engine
        +sessionmaker SessionLocal
        +get_db() Session
    }

    class BaseModel {
        <<SQLAlchemy Declarative>>
    }

    class User {
        +int id
        +str full_name
        +str email
        +str password_hash
        +str role
        +List~Vehicle~ vehicles
        +List~Reservation~ reservations
    }

    class Vehicle {
        +int id
        +str plate
        +int owner_id
        +User owner
    }

    class Spot {
        +int id
        +str number
        +str status
        +List~Reservation~ reservations
    }

    class Reservation {
        +int id
        +int user_id
        +int spot_id
        +date date
        +time start_time
        +time end_time
        +str code
        +str status
        +User user
        +Spot spot
    }

    class ReservationService {
        -Session db
        +check_availability(int spot_id, date res_date, time start, time end) bool
        +create_reservation(int user_id, int spot_id, date res_date, time start, time end) Reservation
        +cancel_reservation(int res_id) bool
    }

    class ConnectionManager {
        +List~WebSocket~ active_connections
        +connect(WebSocket websocket) void
        +disconnect(WebSocket websocket) void
        +broadcast(dict message) void
    }

    class TelegramBotListener {
        +str token
        +int offset
        +telegram_polling_loop() void
        +process_telegram_message(int chat_id, str text) void
    }

    %% Relaciones Backend
    BaseModel <|-- User
    BaseModel <|-- Vehicle
    BaseModel <|-- Spot
    BaseModel <|-- Reservation
    User "1" --> "*" Vehicle : owns
    User "1" --> "*" Reservation : makes
    Spot "1" --> "*" Reservation : holds
    ReservationService --> Reservation : manages
    ReservationService --> Spot : updates
    TelegramBotListener --> ReservationService : uses
    TelegramBotListener --> ConnectionManager : alerts

    %% ──────────────────────────────────────────────────────────
    %% RASPBERRY PI AGENT
    %% ──────────────────────────────────────────────────────────
    class HardwareAgent {
        +str backend_url
        +WebSocketClient ws_client
        +EntryManager entry_manager
        +ExitManager exit_manager
        +start() void
        +stop() void
    }

    class EntryManager {
        +str serial_port
        +Serial serial_conn
        +OCRReader ocr_reader
        +str backend_url
        +listen_serial() void
        +process_nfc_card(str uid) void
        +process_ultrasonic_distance(float distance) void
        +send_serial_command(str cmd) void
    }

    class ExitManager {
        +str serial_port
        +Serial serial_conn
        +str backend_url
        +listen_serial() void
        +process_exit_request() void
        +send_serial_command(str cmd) void
    }

    class OCRReader {
        +VideoCapture camera
        +Reader reader
        +Thread processing_thread
        +bool is_running
        +start_capture() void
        +ocr_worker() void
        +process_frame(ndarray frame) str
        +correct_plate_syntax(str raw_text) str
    }

    class AgentWebSocketClient {
        +str ws_url
        +WebSocketApp ws_app
        +HardwareAgent agent
        +connect() void
        +on_message(ws, str msg) void
        +on_error(ws, err) void
        +on_close(ws, code, msg) void
    }

    %% Relaciones Agente
    HardwareAgent "1" *-- "1" AgentWebSocketClient : aggregates
    HardwareAgent "1" *-- "1" EntryManager : aggregates
    HardwareAgent "1" *-- "1" ExitManager : aggregates
    EntryManager "1" *-- "1" OCRReader : uses
    AgentWebSocketClient ..> HardwareAgent : syncs

    %% ──────────────────────────────────────────────────────────
    %% FRONTEND LAYER (React Components)
    %% ──────────────────────────────────────────────────────────
    class App {
        +str activeTab
        +List spots
        +List alerts
        +useRef wsRef
        +fetchSpots() void
        +connectWebSocket() void
        +addAlert(dict alert) void
    }

    class VisitorMap {
        +List spots
    }

    class GuardView {
        +List spots
        +List alerts
        +openBarrierManually() void
    }

    class AdminView {
        +str host
        +List users
        +dict stats
        +List activity
        +str actDate
        +dict form
        +dict resForm
        +fetchUsers() void
        +fetchStats() void
        +fetchActivity(str dateStr) void
        +handleCreateUser() void
        +handleSpotAction(int spotId, str action) void
        +handleManualRes() void
    }

    class Simulator {
        +str host
        +List logs
        +bool barrierOpen
        +str plate
        +str exitPlate
        +str botMsg
        +simulateArrival() void
        +simulateExit() void
        +handleReset() void
        +sendBotMsg() void
    }

    %% Relaciones Frontend
    App "1" *-- "1" VisitorMap : renders
    App "1" *-- "1" GuardView : renders
    App "1" *-- "1" AdminView : renders
    App "1" *-- "1" Simulator : renders

    %% ──────────────────────────────────────────────────────────
    %% INTER-LAYER COMMUNICATIONS
    %% ──────────────────────────────────────────────────────────
    AgentWebSocketClient ..> ConnectionManager : WebSocket connection
    EntryManager ..> DatabaseEngine : HTTP REST requests
    ExitManager ..> DatabaseEngine : HTTP REST requests
    App ..> ConnectionManager : WebSocket state updates
    App ..> DatabaseEngine : HTTP REST API fetches
    Simulator ..> DatabaseEngine : HTTP simulation triggers
```

---

## 🛠️ Especificación Detallada de Clases

### 1. Capa Backend (FastAPI + SQLAlchemy)

#### `User`
Representa a los usuarios registrados en el sistema académico.
* **Atributos:**
  * `id` (int, PK): Identificador único de usuario.
  * `full_name` (str): Nombre y apellido.
  * `email` (str, Unique): Correo institucional.
  * `password_hash` (str): Hash seguro de la contraseña.
  * `role` (str): Rol administrativo (`admin`, `guard`, `user`).

#### `Vehicle`
Automotores asociados a los usuarios para el control ALPR/NFC.
* **Atributos:**
  * `id` (int, PK): ID único.
  * `plate` (str, Unique): Patente/matrícula del auto (ej. `ABC-123`).
  * `owner_id` (int, FK): Dueño del vehículo (relación 1-a-muchos con `User`).

#### `Spot`
Puestos físicos y virtuales del estacionamiento.
* **Atributos:**
  * `id` (int, PK): ID de puesto.
  * `number` (str): Código de puesto (ej: `A01`).
  * `status` (str): Estado físico (`free`, `reserved`, `occupied`, `disabled`).

#### `Reservation`
Reservas activas e históricas del campus.
* **Atributos:**
  * `id` (int, PK): Código incremental.
  * `user_id` (int, FK): Usuario que reserva.
  * `spot_id` (int, FK): Puesto asignado.
  * `date` (date): Fecha de la reserva.
  * `start_time` (time): Hora de ingreso planificada.
  * `end_time` (time): Hora estimada de salida.
  * `code` (str): Identificador único POO (ej. `SP-2026-A1B2CD`).
  * `status` (str): Estado actual (`pending`, `active`, `completed`, `cancelled`).

#### `ReservationService`
Contiene la lógica de negocio central (reglas de colisión horaria y reserva).
* **Métodos:**
  * `check_availability(spot_id, res_date, start, end) -> bool`: Consulta colisiones horarias en la base de datos para evitar solapes.
  * `create_reservation(user_id, spot_id, res_date, start, end) -> Reservation`: Registra la reserva en DB si el puesto está libre.
  * `cancel_reservation(res_id) -> bool`: Cambia el estado a cancelado y libera el puesto.

#### `ConnectionManager`
Clase encargada de enrutar los eventos en tiempo real a las vistas web conectadas.
* **Métodos:**
  * `connect(websocket)`: Agrega sockets activos a la memoria.
  * `disconnect(websocket)`: Remueve sockets inactivos o rotos.
  * `broadcast(message)`: Envía payloads JSON a todos los clientes (Vistas del Guardia, Admin, Simulador).

#### `TelegramBotListener`
Módulo de mensajería asíncrona de Telegram.
* **Métodos:**
  * `telegram_polling_loop()`: Bucle asíncrono que consulta actualizaciones (`getUpdates`).
  * `process_telegram_message(chat_id, text)`: Parsea texto, ejecuta reservas a través de `ReservationService` y responde formateando la acción realizada.

---

### 2. Capa IoT (Agente de Raspberry Pi)

#### `HardwareAgent`
Clase orquestadora principal que corre en la Raspberry Pi.
* **Métodos:**
  * `start()`: Inicia los hilos lectores de puerto serial y el cliente WebSocket.
  * `stop()`: Detiene la cámara, cierra las conexiones seriales y apaga el hilo principal de forma limpia.

#### `EntryManager`
Controla el flujo físico en el portal de ingreso al parqueo.
* **Métodos:**
  * `listen_serial()`: Hilo continuo de lectura del puerto serial conectado al Arduino de Entrada.
  * `process_nfc_card(uid)`: Envía la tarjeta al backend para autorizar apertura de barrera.
  * `process_ultrasonic_distance(distance)`: Monitorea si el puesto físico A01 está ocupado y reporta el cambio al backend.
  * `send_serial_command(cmd)`: Envía comandos al Arduino (ej: prender leds, abrir barrera).

#### `ExitManager`
Controla la salida física y la liberación de espacios.
* **Métodos:**
  * `listen_serial()`: Escucha el puerto USB conectado al Arduino de Salida.
  * `process_exit_request()`: Llama a `/api/simulator/reset_latest_exit` en el servidor para marcar la reserva como libre.

#### `OCRReader`
Módulo de visión por computadora para lectura de matrículas vehiculares.
* **Métodos:**
  * `ocr_worker()`: Captura frames de la webcam en un hilo paralelo para no congelar la pantalla.
  * `process_frame(frame)`: Recorta el cuadro central y extrae caracteres ASCII con EasyOCR.
  * `correct_plate_syntax(raw_text)`: Aplica corrección inteligente contra ambigüedades (ej. corregir `I` por `1`).

---

### 3. Capa Frontend (React SPA)

#### `App`
Estado maestro global y gestor de rutas.
* **Estado:**
  * `activeTab` (str): Vista actual.
  * `spots` (List): Estado en vivo de los 8 parqueos.
  * `alerts` (List): Historial de alertas de seguridad del guardia.

#### `AdminView`
Consola de administración académica.
* **Métodos:**
  * `fetchUsers()`: Carga los usuarios registrados en el sistema.
  * `fetchStats()`: Actualiza los KPIs gráficos (Tasa de ocupación, puestos libres).
  * `fetchActivity(dateStr)`: Carga el registro de movimientos del día.
  * `handleCreateUser()`: Agrega nuevos alumnos/docentes.
  * `handleSpotAction(spotId, action)`: Habilita/Inhabilita puestos manualmente en tiempo real.

#### `Simulator`
Panel interactivo para pruebas de control de ingeniería sin hardware conectado.
* **Métodos:**
  * `simulateArrival()`: Hace una petición HTTP simulando detección de placa por cámara.
  * `simulateExit()`: Simula la salida del vehículo liberando el puesto.
  * `sendBotMsg()`: Interactúa con el bot simulador de WhatsApp.
