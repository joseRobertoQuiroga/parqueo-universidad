# Guía de Instalación del Agente IoT - Raspberry Pi

Esta guía describe detalladamente los pasos para instalar, configurar y ejecutar el agente de SmartPark (`agent.py`) en tu Raspberry Pi 3 o 4 utilizando Raspberry Pi OS (Raspbian).

---

## 📋 Requisitos del Sistema
* **Hardware:** Raspberry Pi 3 Model B o superior.
* **Sistema Operativo:** Raspberry Pi OS (Debian 11 Bullseye o Debian 12 Bookworm, de preferencia versión de 64 bits).
* **Conexión de Red:** Conectado a la misma red local que la laptop que ejecuta el servidor central.

---

## 🛠️ Paso 1: Copiar los archivos a la Raspberry Pi
1. Introduce tu memoria USB en la Raspberry Pi.
2. Abre la terminal de la Raspberry Pi y crea una carpeta de trabajo:
   ```bash
   mkdir -p /home/pi/smartpark
   ```
3. Copia el contenido de la carpeta `raspberry_agent` desde tu memoria USB a la carpeta recién creada. Si tu USB se monta en `/media/pi/`, puedes hacerlo con:
   ```bash
   cp -r /media/pi/TU_USB/raspberry_agent/* /home/pi/smartpark/
   ```

---

## 📦 Paso 2: Instalar Dependencias del Sistema (Crítico para OpenCV)
OpenCV en Raspberry Pi OS requiere algunas librerías gráficas del sistema que no vienen preinstaladas en la versión Lite del sistema operativo. Ejecuta el siguiente comando en la terminal de la Pi:

```bash
sudo apt update
sudo apt install -y libglib2.0-0 libgl1-mesa-glx python3-pip python3-dev
```

---

## 🐍 Paso 3: Configurar el Entorno de Python

### Opción A: Usando un Entorno Virtual (Recomendado y Obligatorio en Debian Bookworm)
Las versiones recientes de Raspberry Pi OS bloquean la instalación global de paquetes con `pip` para no romper el sistema. Crea un entorno virtual dedicado:

1. Crea el entorno virtual en la carpeta del proyecto:
   ```bash
   cd /home/pi/smartpark
   python3 -m venv venv
   ```
2. Activa el entorno virtual:
   ```bash
   source venv/bin/activate
   ```
3. Instala las dependencias necesarias:
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```
   *(Nota: La instalación de `easyocr` puede tardar de 5 a 10 minutos debido a la compilación de PyTorch en el procesador ARM de la Pi).*

### Opción B: Forzar instalación global (Solo en sistemas antiguos o pruebas rápidas)
Si decides no usar entorno virtual, puedes saltarte el bloqueo del sistema usando el parámetro `--break-system-packages`:
```bash
cd /home/pi/smartpark
pip install -r requirements.txt --break-system-packages
```

---

## ⚙️ Paso 4: Configurar la IP del Servidor
Debes indicarle al Agente dónde está el servidor FastAPI corriendo en tu red local:
1. Abre el archivo `agent.py`:
   ```bash
   nano agent.py
   ```
2. Busca la sección `# ─── Configuración ───` alrededor de la línea 25.
3. Cambia la variable `BACKEND_HOST` escribiendo la IP de tu computadora servidor:
   ```python
   BACKEND_HOST = "192.168.1.XX"  # Reemplaza XX por la IP local de tu laptop
   ```
4. Guarda y cierra el editor (`Ctrl + O`, presiona `Enter` para confirmar, luego `Ctrl + X` para salir).

---

## 🧪 Paso 5: Realizar Pruebas de Funcionamiento

### Prueba 1: Diagnóstico de la Cámara y el OCR
Antes de correr el agente completo, ejecuta el script de prueba interactivo para verificar la calidad de la cámara y el reconocimiento:
```bash
# Si usas entorno virtual, asegúrate de activarlo primero con: source venv/bin/activate
python lector_placa.py
```
* **Qué verificar:** Debería abrirse una ventana de video a 30 FPS. Pasa una placa frente a la cámara y verifica que cambie a verde en pantalla en menos de 1 segundo de manera automática y sin retrasos.

### Prueba 2: Ejecución Manual del Agente
Ejecuta el script principal para verificar la integración con los Arduinos y el Servidor:
```bash
python agent.py
```
* **Qué verificar:**
  - En la terminal de la Pi deberías ver los mensajes: `[INFO] Conectado a Arduino Entrada en /dev/ttyUSB0` y `[INFO] WebSocket Conectado`.
  - Pasa una tarjeta RFID registrada por el lector del Arduino: la barrera del servo debe abrirse y la consola de la Raspberry Pi debe reportar el UID.
  - Al reservar un puesto en la interfaz web de tu laptop, el LED correspondiente conectado al Arduino debería prenderse en color rojo al instante.

---

## 🔄 Paso 6: Configurar Inicio Automático (Producción)
Para evitar tener que iniciar el agente de forma manual cada vez que la Raspberry Pi se encienda o se reinicie, puedes configurarlo como un servicio del sistema (`systemd`).

1. Crea el archivo de servicio del sistema:
   ```bash
   sudo nano /etc/systemd/system/smartpark.service
   ```
2. Pega el siguiente contenido (ajusta las rutas si no usas entorno virtual `venv`):
   ```ini
   [Unit]
   Description=SmartPark IoT Hardware Agent Service
   After=network.target

   [Service]
   Type=simple
   User=pi
   WorkingDirectory=/home/pi/smartpark
   ExecStart=/home/pi/smartpark/venv/bin/python agent.py
   Restart=always
   RestartSec=5

   [Install]
   WantedBy=multi-user.target
   ```
3. Guarda el archivo (`Ctrl + O`, `Enter`, `Ctrl + X`).
4. Recarga `systemd` para registrar el nuevo servicio:
   ```bash
   sudo systemctl daemon-reload
   ```
5. Habilita el servicio para que inicie en cada arranque del sistema:
   ```bash
   sudo systemctl enable smartpark.service
   ```
6. Inicia el servicio manualmente ahora mismo:
   ```bash
   sudo systemctl start smartpark.service
   ```
7. Verifica que esté corriendo correctamente sin errores:
   ```bash
   sudo systemctl status smartpark.service
   ```
