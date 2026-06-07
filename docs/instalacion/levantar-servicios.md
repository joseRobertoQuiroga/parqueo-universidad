1. 🖥️ Iniciar el Servidor Backend (FastAPI + Telegram Bot)
Abre una terminal en tu computadora y ejecuta lo siguiente:

powershell
# 1. Ve a la carpeta del backend
cd "c:\Users\Roberto\Desktop\PROYECTOS\parqueo_universidad\backend"
# 2. Levanta el servidor usando el Python de su entorno virtual
.\venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
Esto levantará la API de SmartPark y arrancará la lectura automática de tu Bot de Telegram.

2. 🎨 Iniciar el Frontend (Panel Web React/Vite)
Abre otra ventana de terminal y ejecuta lo siguiente:

powershell
# 1. Ve a la carpeta del frontend
cd "c:\Users\Roberto\Desktop\PROYECTOS\parqueo_universidad\frontend"
# 2. Levanta el servidor de desarrollo de Vite
npm run dev
Una vez ejecutado, podrás ingresar a la interfaz gráfica del parqueo abriendo http://localhost:5173/ en tu navegador.

3. 🍓 Iniciar el Agente en la Raspberry Pi (Físico)
Cuando estés operando el hardware real en la Raspberry Pi:

bash
# 1. Ve a la carpeta donde copiaste el agente
cd /home/pi/smartpark
# 2. Activa el entorno virtual e inicia el agente
source venv/bin/activate
python agent.py
(Nota: Si configuraste el inicio automático con systemd siguiendo la guía de instalación, no necesitas correr este comando; la Raspberry Pi arrancará el agente por sí sola al encenderse).