import React, { useState } from 'react';
import { Car, Unlock, Lock, Radio, Activity, MessageSquare, LogOut, RefreshCw, Send, CreditCard } from 'lucide-react';

const PLATE_PRESETS = ['ABC-123', 'DEF-456', 'GHI-789', 'JKL-012', 'MAL-999'];
const NFC_PRESETS = ['8A3F229C', '12345678'];

const Simulator = ({ spots = [] }) => {
  const host = window.location.hostname;
  const [logs, setLogs]             = useState([]);
  const [barrierOpen, setBarrierOpen] = useState(false);
  const [plate, setPlate]           = useState('ABC-123');
  const [exitPlate, setExitPlate]   = useState('ABC-123');
  const [nfcUid, setNfcUid]         = useState('8A3F229C');
  const [ultrasonicSpot, setUltrasonicSpot] = useState('');
  const [botMsg, setBotMsg]         = useState('');

  const addLog = (msg, type = 'info') => {
    const prefix = type === 'ok' ? '✅' : type === 'err' ? '❌' : type === 'bot' ? '🤖' : 'ℹ️';
    setLogs(prev => [`[${new Date().toLocaleTimeString()}] ${prefix} ${msg}`, ...prev].slice(0, 12));
  };

  /* ── Llegada de vehículo ── */
  const simulateArrival = async () => {
    addLog(`Detectando placa: ${plate}`);
    try {
      const res  = await fetch(`http://${host}:8000/api/hardware/plate-arrival`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ plate })
      });
      const data = await res.json();
      if (data.authorized) {
        setBarrierOpen(true);
        addLog(data.message, 'ok');
        setTimeout(() => setBarrierOpen(false), 5000);
      } else {
        addLog(data.message, 'err');
      }
    } catch { addLog('Error de conexión con el servidor', 'err'); }
  };

  /* ── Salida de vehículo ── */
  const simulateExit = async () => {
    addLog(`Registrando salida: ${exitPlate}`);
    try {
      const res  = await fetch(`http://${host}:8000/api/hardware/plate-exit`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ plate: exitPlate })
      });
      const data = await res.json();
      addLog(data.message, data.success ? 'ok' : 'err');
    } catch { addLog('Error de conexión con el servidor', 'err'); }
  };

  /* ── Salida por NFC ── */
  const simulateNfcExit = async () => {
    addLog(`NFC salida detectada: ${nfcUid}`);
    try {
      const res  = await fetch(`http://${host}:8000/api/hardware/nfc-exit`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ uid: nfcUid })
      });
      const data = await res.json();
      addLog(data.message, data.success ? 'ok' : 'err');
      if (data.success) {
        addLog(`✅ Barrera salida: ABRIR`, 'ok');
        setTimeout(() => addLog('Barrera salida: CERRAR', 'info'), 5000);
      }
    } catch { addLog('Error de conexión con el servidor', 'err'); }
  };

  /* ── Llegada por NFC ── */
  const simulateNfc = async () => {
    addLog(`NFC detectada: ${nfcUid}`);
    try {
      const res  = await fetch(`http://${host}:8000/api/hardware/nfc-arrival`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ uid: nfcUid })
      });
      const data = await res.json();
      if (data.authorized) {
        setBarrierOpen(true);
        addLog(data.message, 'ok');
        setTimeout(() => setBarrierOpen(false), 5000);
      } else {
        addLog(data.message, 'err');
      }
    } catch { addLog('Error de conexión con el servidor', 'err'); }
  };

  /* ── Enviar lectura al endpoint de captura (para Admin) ── */
  const sendSensorReading = async (type, value) => {
    try {
      await fetch(`http://${host}:8000/api/hardware/sensor-reading`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ type, value })
      });
    } catch {}
  };

  /* ── Enviar NFC al sensor-reading ── */
  const sendNfcToAdmin = async () => {
    await sendSensorReading('nfc', nfcUid);
    addLog(`NFC enviada a Admin: ${nfcUid}`, 'ok');
  };

  /* ── Sensor Ultrasonico ── */
  const simulateUltrasonic = async (status) => {
    const spotId = parseInt(ultrasonicSpot);
    if (!spotId) { addLog('Selecciona un puesto primero', 'err'); return; }
    const spot = spots.find(s => s.id === spotId);
    addLog(`Ultrasonido [${spot?.number || spotId}]: ${status === 'occupied' ? 'OBJETO DETECTADO' : 'SIN OBJETO'}`);
    try {
      const res = await fetch(`http://${host}:8000/api/spots/${spotId}/status`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status })
      });
      const data = await res.json();
      addLog(data.message || `Puesto actualizado a ${status}`, 'ok');
    } catch { addLog('Error de conexión con el servidor', 'err'); }
  };

  /* ── Reset ── */
  const handleReset = async () => {
    try {
      await fetch(`http://${host}:8000/api/simulator/reset`, { method: 'POST' });
      setLogs([]);
      setBarrierOpen(false);
      addLog('Simulación reiniciada correctamente.', 'ok');
    } catch { addLog('Error al reiniciar', 'err'); }
  };

  /* ── Bot ── */
  const sendBotMsg = async () => {
    if (!botMsg.trim()) return;
    addLog(`Tú → Bot: "${botMsg}"`, 'info');
    try {
      const res  = await fetch(`http://${host}:8000/api/bot/webhook`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: botMsg, from: '+59170000000' })
      });
      const data = await res.json();
      addLog(`Bot: ${data.reply}`, 'bot');
    } catch { addLog('Error al contactar al Bot', 'err'); }
    setBotMsg('');
  };

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
      {/* ── Columna izquierda: llegada y salida ── */}
      <div className="space-y-4">
        {/* Llegada */}
        <div className="card">
          <div className="flex items-center gap-2 border-b pb-3 mb-4">
            <Car className="text-primary" size={18} />
            <h3 className="font-bold">Simular Llegada de Vehículo</h3>
          </div>
          <div className="space-y-3">
            <label className="text-sm font-medium">Placa detectada por ALPR</label>
            <div className="flex gap-2">
              <input
                type="text" value={plate}
                onChange={e => setPlate(e.target.value.toUpperCase())}
                className="flex-1 border rounded px-3 py-2 uppercase font-mono text-lg tracking-widest"
                placeholder="ABC-123"
              />
              <button onClick={simulateArrival} className="btn-primary"><Car size={16} /> Llegada</button>
            </div>
            {/* Presets */}
            <div className="flex gap-2 flex-wrap">
              {PLATE_PRESETS.map(p => (
                <button key={p} onClick={() => setPlate(p)}
                  className="text-xs px-3 py-1 rounded border border-gray-200 hover:border-primary hover:text-primary font-mono transition-all">
                  {p}
                </button>
              ))}
            </div>
            <button onClick={async () => { await sendSensorReading('plate', plate); addLog(`Placa enviada a Admin: ${plate}`, 'ok'); }}
              className="w-full py-2 rounded-lg border-2 border-dashed border-primary text-primary hover:bg-blue-50 font-bold text-xs flex items-center justify-center gap-2 transition-all">
              <Radio size={14} /> Enviar Placa a Admin (Captura)
            </button>
            <button onClick={async () => {
              addLog(`=== INGRESO COMPLETO (Placa: ${plate} + NFC: ${nfcUid}) ===`, 'info');
              // Paso 1: Detectar placa
              const r1 = await fetch(`http://${host}:8000/api/hardware/plate-arrival`, {
                method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ plate })
              });
              const d1 = await r1.json();
              addLog(`[1/2] ${d1.message}`, d1.plate_verified ? 'ok' : 'err');
              if (!d1.plate_verified) return;
              // Paso 2: NFC verifica
              const r2 = await fetch(`http://${host}:8000/api/hardware/nfc-arrival`, {
                method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ uid: nfcUid })
              });
              const d2 = await r2.json();
              if (d2.authorized) {
                setBarrierOpen(true);
                addLog(`[2/2] ${d2.message}`, 'ok');
                setTimeout(() => setBarrierOpen(false), 5000);
              } else {
                addLog(`[2/2] ${d2.message}`, 'err');
              }
            }}
              className="w-full py-2 rounded-lg bg-gradient-to-r from-blue-600 to-green-600 text-white font-bold text-sm flex items-center justify-center gap-2 hover:opacity-90 transition-all">
              🚗 + 💳 Ingreso Completo
            </button>
          </div>
        </div>

        {/* Salida */}
        <div className="card">
          <div className="flex items-center gap-2 border-b pb-3 mb-4">
            <LogOut size={18} className="text-orange-500" />
            <h3 className="font-bold">Simular Salida de Vehículo</h3>
          </div>
          <div className="flex gap-2">
            <input
              type="text" value={exitPlate}
              onChange={e => setExitPlate(e.target.value.toUpperCase())}
              className="flex-1 border rounded px-3 py-2 uppercase font-mono"
              placeholder="ABC-123"
            />
            <button onClick={simulateExit} className="btn-primary bg-orange-500 hover:bg-orange-600">
              <LogOut size={16} /> Salida
            </button>
          </div>
        </div>

        {/* Salida por NFC */}
        <div className="card">
          <div className="flex items-center gap-2 border-b pb-3 mb-4">
            <LogOut size={18} className="text-purple-500" />
            <h3 className="font-bold">Simular Salida por NFC</h3>
          </div>
          <div className="flex gap-2">
            <input
              type="text" value={nfcUid}
              onChange={e => setNfcUid(e.target.value.toUpperCase())}
              className="flex-1 border rounded px-3 py-2 uppercase font-mono tracking-widest"
              placeholder="UID NFC"
            />
            <button onClick={simulateNfcExit} className="btn-primary bg-purple-600 hover:bg-purple-700">
              <CreditCard size={16} /> Salir
            </button>
          </div>
          <div className="flex gap-2 flex-wrap mt-3">
            {NFC_PRESETS.map(uid => (
              <button key={uid} onClick={() => setNfcUid(uid)}
                className="text-xs px-3 py-1 rounded border border-gray-200 hover:border-purple-500 hover:text-purple-600 font-mono transition-all">
                {uid}
              </button>
            ))}
          </div>
        </div>

        {/* Llegada por NFC */}
        <div className="card">
          <div className="flex items-center gap-2 border-b pb-3 mb-4">
            <CreditCard size={18} className="text-blue-500" />
            <h3 className="font-bold">Simular Llegada por NFC</h3>
          </div>
          <div className="space-y-3">
            <div className="flex gap-2">
              <input
                type="text" value={nfcUid}
                onChange={e => setNfcUid(e.target.value.toUpperCase())}
                className="flex-1 border rounded px-3 py-2 uppercase font-mono tracking-widest"
                placeholder="UID NFC"
              />
              <button onClick={simulateNfc} className="btn-primary bg-blue-600 hover:bg-blue-700">
                <CreditCard size={16} /> NFC
              </button>
            </div>
            <div className="flex gap-2 flex-wrap">
              {NFC_PRESETS.map(uid => (
                <button key={uid} onClick={() => setNfcUid(uid)}
                  className="text-xs px-3 py-1 rounded border border-gray-200 hover:border-blue-500 hover:text-blue-600 font-mono transition-all">
                  {uid}
                </button>
              ))}
            </div>
            <button onClick={sendNfcToAdmin}
              className="w-full py-2 rounded-lg border-2 border-dashed border-blue-300 text-blue-600 hover:bg-blue-50 font-bold text-xs flex items-center justify-center gap-2 transition-all">
              <Radio size={14} /> Enviar NFC a Admin (Captura)
            </button>
          </div>
        </div>

        {/* Estado barrera */}
        <div className={`card flex justify-between items-center transition-all duration-500 ${barrierOpen ? 'border-green-400 bg-green-50' : 'border-red-300 bg-red-50'}`}>
          <div className="flex items-center gap-3">
            {barrierOpen ? <Unlock className="text-green-600" /> : <Lock className="text-red-500" />}
            <div>
              <p className="font-bold text-sm">{barrierOpen ? 'BARRERA ABIERTA' : 'BARRERA CERRADA'}</p>
              <p className="text-xs text-gray-500">{barrierOpen ? 'Cerrando en 5s...' : 'Esperando vehículo'}</p>
            </div>
          </div>
          <div className={`w-4 h-4 rounded-full animate-pulse ${barrierOpen ? 'bg-green-500' : 'bg-red-400'}`} />
        </div>

        <button onClick={handleReset} className="w-full flex items-center justify-center gap-2 py-2 px-4 rounded-lg border border-gray-300 text-gray-600 hover:bg-gray-100 text-sm font-medium transition-all">
          <RefreshCw size={15} /> Reiniciar Demo Completo
        </button>
      </div>

      {/* ── Columna derecha: log + bot ── */}
      <div className="space-y-4">
        {/* Log del sistema */}
        <div className="card">
          <div className="flex items-center gap-2 border-b pb-3 mb-3">
            <Radio size={16} className="text-green-500" />
            <h3 className="font-bold text-sm">Consola del Sistema</h3>
            <button onClick={() => setLogs([])} className="ml-auto text-xs text-gray-400 hover:text-red-500">Limpiar</button>
          </div>
          <div className="bg-gray-900 text-green-400 p-3 rounded font-mono text-xs h-48 overflow-y-auto space-y-1">
            {logs.length === 0
              ? <span className="opacity-40 italic">Esperando eventos...</span>
              : logs.map((log, i) => <div key={i}>{log}</div>)
            }
          </div>
        </div>

        {/* Sensor Ultrasonico HC-SR04 */}
        <div className="card">
          <div className="flex items-center gap-2 border-b pb-3 mb-4">
            <Radio size={18} className="text-teal-500" />
            <h3 className="font-bold">Sensor Ultrasonico HC-SR04</h3>
          </div>
          <p className="text-xs text-gray-400 mb-3">Simula la deteccion de presencia en un puesto de parqueo.</p>
          <div className="space-y-3">
            <select
              value={ultrasonicSpot}
              onChange={e => setUltrasonicSpot(e.target.value)}
              className="w-full border p-2 rounded text-sm"
            >
              <option value="">Selecciona un puesto...</option>
              {spots.filter(s => s.status !== 'disabled').map(s => (
                <option key={s.id} value={s.id}>Puesto {s.number} ({s.status})</option>
              ))}
            </select>
            <div className="grid grid-cols-2 gap-2">
              <button onClick={() => simulateUltrasonic('occupied')}
                className="py-2 px-3 rounded-lg border-2 border-red-300 bg-red-50 text-red-700 hover:bg-red-100 font-bold text-sm flex items-center justify-center gap-2 transition-all">
                <span className="w-3 h-3 rounded-full bg-red-500 animate-pulse" /> OCUPADO
              </button>
              <button onClick={() => simulateUltrasonic('free')}
                className="py-2 px-3 rounded-lg border-2 border-green-300 bg-green-50 text-green-700 hover:bg-green-100 font-bold text-sm flex items-center justify-center gap-2 transition-all">
                <span className="w-3 h-3 rounded-full bg-green-500" /> LIBRE
              </button>
            </div>
          </div>
        </div>

        {/* Bot de WhatsApp */}
        <div className="card">
          <div className="flex items-center gap-2 border-b pb-3 mb-4">
            <MessageSquare size={18} className="text-[#25D366]" />
            <h3 className="font-bold">Simulador de WhatsApp Bot</h3>
          </div>
          <p className="text-xs text-gray-400 mb-3">
            Comandos: <code className="bg-gray-100 px-1 rounded">reservar A01</code> · <code className="bg-gray-100 px-1 rounded">estado</code> · <code className="bg-gray-100 px-1 rounded">disponibilidad</code>
          </p>
          <div className="flex gap-2">
            <input
              type="text" value={botMsg}
              onChange={e => setBotMsg(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && sendBotMsg()}
              placeholder="Escribe un mensaje..."
              className="flex-1 border rounded px-3 py-2 text-sm"
            />
            <button onClick={sendBotMsg} className="btn-primary bg-[#25D366] hover:bg-[#128C7E]">
              <Send size={15} />
            </button>
          </div>
          {/* Presets de bot */}
          <div className="flex gap-2 mt-3 flex-wrap">
            {['estado', 'reservar A02', 'disponibilidad'].map(cmd => (
              <button key={cmd} onClick={() => { setBotMsg(cmd); }}
                className="text-xs px-2 py-1 rounded bg-gray-100 hover:bg-gray-200 font-mono transition-all">
                {cmd}
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

export default Simulator;
