import React, { useRef, useEffect, useState, useCallback } from 'react';
import { Camera, AlertTriangle, CheckCircle2, XCircle, Unlock, Car, CheckCircle, Loader2, Radio, CreditCard } from 'lucide-react';

const ALPR_INTERVAL = 3000;
const API_BASE = `http://${window.location.hostname}:8000`;

const StatBadge = ({ label, value, color }) => (
  <div className={`rounded-xl border-2 p-4 flex flex-col gap-1 ${color}`}>
    <span className="text-xs font-bold uppercase tracking-wider opacity-70">{label}</span>
    <span className="text-3xl font-extrabold">{value}</span>
  </div>
);

const CameraFeed = ({ plateEvent, onDetection }) => {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const intervalRef = useRef(null);
  const [camReady, setCamReady] = useState(false);
  const [camError, setCamError] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [lastResult, setLastResult] = useState(null);
  const [lastScanTime, setLastScanTime] = useState(null);
  const scanningPaused = plateEvent && ['pending_nfc', 'verified', 'denied'].includes(plateEvent.status);

  const captureAndDetect = useCallback(async () => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas || !camReady) return;

    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

    const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.7));
    if (!blob) return;

    const reader = new FileReader();
    reader.onloadend = async () => {
      const base64 = reader.result.split(',')[1];
      setScanning(true);
      try {
        const res = await fetch(`${API_BASE}/api/alpr/detect`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ image: base64 })
        });
        const data = await res.json();
        const now = new Date().toLocaleTimeString();
        setLastScanTime(now);

        if (data.plate && data.confidence >= 0.35 && data.status && data.status !== 'none') {
          const user = data.user || null;
          const status = data.status;
          const detected = { plate: data.plate, confidence: data.confidence, user, time: now };
          setLastResult({ ...detected, status });
          // plateEvent is managed by WebSocket in App.jsx; only update detection log here
          if (onDetection) onDetection({ ...detected, status, source: 'alpr' });
        } else {
          setLastResult({ plate: null, time: now });
        }
      } catch (e) {
        // silently retry next cycle
      } finally {
        setScanning(false);
      }
    };
    reader.readAsDataURL(blob);
  }, [camReady, onDetection]);

  useEffect(() => {
    if (!camReady || scanningPaused) return;
    intervalRef.current = setInterval(captureAndDetect, ALPR_INTERVAL);
    captureAndDetect();
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [camReady, scanningPaused, captureAndDetect]);

  useEffect(() => {
    let active = true;
    let stream = null;

    const startCam = async () => {
      try {
        const timeout = new Promise((_, reject) =>
          setTimeout(() => reject(new Error('Camera timeout')), 10000)
        );
        stream = await Promise.race([
          navigator.mediaDevices.getUserMedia({
            video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 } }
          }),
          timeout
        ]);
        if (!active) {
          if (stream) stream.getTracks().forEach(t => t.stop());
          return;
        }
        const video = videoRef.current;
        if (video) {
          video.srcObject = stream;
          await video.play();
          if (active) setCamReady(true);
        }
      } catch (e) {
        if (active) setCamError(true);
      }
    };
    startCam();

    return () => {
      active = false;
      if (stream) stream.getTracks().forEach(t => t.stop());
    };
  }, []);

  // Determine overlay state
  const overlay = (() => {
    if (plateEvent) {
      if (plateEvent.status === 'verified')
        return { icon: <CheckCircle size={56} className="mx-auto" />, cls: 'bg-green-500', label: 'VERIFICADO', plate: plateEvent.plate, user: plateEvent.user };
      if (plateEvent.status === 'unregistered')
        return { icon: <XCircle size={56} className="mx-auto" />, cls: 'bg-red-500', label: 'NO REGISTRADA', plate: plateEvent.plate, user: null };
      if (plateEvent.status === 'pending_nfc')
        return { icon: <Loader2 size={44} className="mx-auto animate-spin" />, cls: 'bg-yellow-500', label: 'ESPERANDO NFC...', plate: plateEvent.plate, user: plateEvent.user };
      if (plateEvent.status === 'denied')
        return { icon: <XCircle size={56} className="mx-auto" />, cls: 'bg-red-600', label: 'ACCESO DENEGADO', plate: plateEvent.plate, user: plateEvent.user };
    }
    if (lastResult && lastResult.plate && !plateEvent) {
      return { icon: null, cls: 'bg-blue-600/80', label: 'DETECTADA', plate: lastResult.plate, user: lastResult.user };
    }
    return null;
  })();

  return (
    <div className="card overflow-hidden bg-gray-900 border-none p-0">
      <canvas ref={canvasRef} className="hidden" />
      <div className="bg-black text-gray-400 px-3 py-2 flex items-center justify-between text-xs font-mono">
        <div className="flex items-center gap-2">
          <Camera size={14} /> CAM-01: Entrada Principal ALPR
        </div>
        <div className="flex items-center gap-3">
          {lastScanTime && (
            <span className="text-[10px] text-gray-500">{lastScanTime}</span>
          )}
          {scanning && (
            <span className="flex items-center gap-1 text-blue-400">
              <span className="w-1.5 h-1.5 rounded-full bg-blue-500 animate-ping" />
              ALPR
            </span>
          )}
          <span className={`flex items-center gap-1 ${camReady ? 'text-red-400' : camError ? 'text-gray-600' : 'text-yellow-400'}`}>
            <span className={`w-1.5 h-1.5 rounded-full ${camReady ? 'bg-red-500 animate-pulse' : camError ? 'bg-gray-500' : 'bg-yellow-500'}`} />
            {camReady ? 'REC' : camError ? 'OFFLINE' : 'CONNECT'}
          </span>
        </div>
      </div>

      <div className="aspect-video bg-gray-800 relative flex items-center justify-center overflow-hidden">
        <video ref={videoRef} autoPlay playsInline muted
          className={`absolute inset-0 w-full h-full object-cover transition-opacity duration-300 ${camReady && !camError ? 'opacity-100 z-0' : 'opacity-0 -z-10'}`} />

        {camError ? (
          <div className="absolute inset-0 z-10 bg-gray-800 text-gray-500 text-sm flex flex-col items-center justify-center gap-2">
            <Camera size={32} className="opacity-40" />
            <span>Cámara no disponible</span>
          </div>
        ) : !camReady ? (
          <div className="absolute inset-0 z-10 bg-gray-800 text-gray-500 text-sm flex flex-col items-center justify-center gap-2">
            <div className="w-8 h-8 border-2 border-gray-500 border-t-transparent rounded-full animate-spin" />
            <span>Iniciando cámara...</span>
          </div>
        ) : (
          <>
            {/* Scanning border */}
            {scanning && (
              <div className="absolute inset-0 border-4 border-blue-400/50 rounded pointer-events-none z-10" />
            )}

            {/* Confidence indicator */}
            {lastResult && lastResult.plate && !plateEvent && (
              <div className="absolute top-3 left-3 z-10 bg-black/60 text-green-400 text-xs font-mono px-2 py-1 rounded flex items-center gap-1.5">
                <Radio size={10} className="animate-pulse" />
                {Math.round(lastResult.confidence * 100)}%
              </div>
            )}

            {/* Plate overlay result */}
            {overlay && (
              <div className={`absolute inset-0 flex items-center justify-center z-20 ${overlay.icon ? 'bg-black/40' : ''}`}>
                <div className={`${overlay.cls} bg-opacity-95 rounded-2xl px-6 py-5 text-center text-white shadow-2xl mx-4
                  ${plateEvent?.status === 'verified' ? 'animate-bounce' : 'animate-fadeIn'}`}>
                  {overlay.icon && (
                    <div className="mb-2">{overlay.icon}</div>
                  )}
                  <div className="text-2xl md:text-3xl font-bold font-mono tracking-widest drop-shadow-lg">
                    {overlay.plate}
                  </div>
                  <div className="text-base font-bold mt-1.5 opacity-90">{overlay.label}</div>
                  {overlay.user && (
                    <div className="text-sm mt-1 opacity-80">{overlay.user}</div>
                  )}
                  {plateEvent?.status === 'unregistered' && (
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        const event = new CustomEvent('guest-entry-request', { detail: { plate: overlay.plate } });
                        window.dispatchEvent(event);
                      }}
                      className="mt-4 px-4 py-2 bg-white text-red-600 rounded-lg font-bold text-sm hover:bg-gray-100 transition-colors shadow-lg"
                    >
                      Permitir Ingreso Visitante
                    </button>
                  )}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
};

// ============================================================
// GuardView: componente principal
// detections y onDetection vienen de App.jsx (persisten entre tabs)
// ============================================================
const GuardView = ({ spots = [], alerts = [], plateEvent = null, detections = [], onDetection }) => {
  const free     = spots.filter(s => s.status === 'free').length;
  const occupied = spots.filter(s => s.status === 'occupied').length;
  const reserved = spots.filter(s => s.status === 'reserved').length;
  const disabled = spots.filter(s => s.status === 'disabled').length;
  const total    = spots.length;

  // ----------------------------------------------------------------
  // NFC Keyboard-Wedge capture directamente en el browser
  // El JT308 envía el UID como keystrokes al window con foco.
  // Capturamos los caracteres hasta el Enter y enviamos al backend.
  // ----------------------------------------------------------------
  const nfcBufferRef = useRef('');
  const nfcTimerRef  = useRef(null);
  const [nfcStatus, setNfcStatus] = useState(null); // 'reading' | 'sending' | null

  useEffect(() => {
    const NFC_CHARS = new Set('0123456789ABCDEFabcdef');
    const TIMEOUT_MS = 300; // ms entre teclas para distinguir humano vs RFID

    const handleKey = (e) => {
      // Ignorar si el usuario está escribiendo en un input/textarea
      const tag = e.target.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || e.target.isContentEditable) return;

      if (e.key === 'Enter') {
        const uid = nfcBufferRef.current.toUpperCase().trim();
        nfcBufferRef.current = '';
        clearTimeout(nfcTimerRef.current);

        // Validar: UID hex de 6-16 chars
        if (uid.length >= 6 && uid.length <= 16 && [...uid].every(c => NFC_CHARS.has(c))) {
          setNfcStatus('sending');
          sendNfcToBackend(uid).finally(() => {
            setTimeout(() => setNfcStatus(null), 2000);
          });
        }
        return;
      }

      if (e.key.length === 1 && NFC_CHARS.has(e.key.toUpperCase())) {
        // Reset buffer si pasó mucho tiempo (fue un humano, no RFID)
        clearTimeout(nfcTimerRef.current);
        nfcTimerRef.current = setTimeout(() => {
          nfcBufferRef.current = '';
        }, TIMEOUT_MS);

        if (nfcBufferRef.current.length === 0) setNfcStatus('reading');
        nfcBufferRef.current += e.key;
      }
    };

    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, []);

  const sendNfcToBackend = async (uid) => {
    try {
      const res = await fetch(`${API_BASE}/api/hardware/nfc-arrival`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ uid })
      });
      const data = await res.json();
      console.log('[NFC-Browser]', uid, data);
    } catch (e) {
      console.error('[NFC-Browser] Error:', e.message);
    }
  };

  // ----------------------------------------------------------------
  // Guest entry handler
  // ----------------------------------------------------------------
  useEffect(() => {
    const handler = async (e) => {
      const plate = e.detail.plate;
      const name = prompt(`Ingrese el nombre para registrar la visita de la placa ${plate}:`);
      if (!name) return;
      try {
        const res = await fetch(`${API_BASE}/api/guard/guest-entry`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ plate, guest_name: name })
        });
        const data = await res.json();
        if (!data.authorized) alert(data.message);
      } catch (err) {
        alert('Error de red: ' + err.message);
      }
    };
    window.addEventListener('guest-entry-request', handler);
    return () => window.removeEventListener('guest-entry-request', handler);
  }, []);

  const handleOpenEmergency = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/hardware/open-barrier`, { method: 'POST' });
      const data = await res.json();
      if (!res.ok) alert(data.message);
    } catch (e) {
      alert('Error al enviar comando: ' + e.message);
    }
  };

  const statusIcon = (st) => {
    if (st === 'verified') return <CheckCircle2 size={14} className="text-green-600" />;
    if (st === 'unregistered' || st === 'denied') return <XCircle size={14} className="text-red-600" />;
    if (st === 'pending_nfc') return <Loader2 size={14} className="text-yellow-600 animate-spin" />;
    if (st === 'detected') return <Radio size={14} className="text-blue-500 animate-pulse" />;
    return <Radio size={14} className="text-gray-400" />;
  };

  const statusBadge = (st) => {
    if (st === 'verified') return 'bg-green-100 text-green-800';
    if (st === 'unregistered' || st === 'denied') return 'bg-red-100 text-red-800';
    if (st === 'pending_nfc') return 'bg-yellow-100 text-yellow-800';
    if (st === 'detected') return 'bg-blue-100 text-blue-800';
    return 'bg-gray-100 text-gray-600';
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold font-headline mb-3">Estado del Estacionamiento</h2>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <StatBadge label="Libres"        value={free}     color="border-green-500 text-green-700 bg-green-50" />
          <StatBadge label="Ocupados"      value={occupied} color="border-red-400 text-red-700 bg-red-50" />
          <StatBadge label="Reservados"    value={reserved} color="border-blue-400 text-blue-700 bg-blue-50" />
          <StatBadge label="Inhabilitados" value={disabled} color="border-gray-400 text-gray-600 bg-gray-50" />
        </div>
        {total > 0 && (
          <div className="mt-3 h-3 rounded-full bg-gray-200 overflow-hidden flex">
            <div style={{ width: `${(occupied/total)*100}%` }} className="bg-red-400 transition-all duration-700" />
            <div style={{ width: `${(reserved/total)*100}%` }} className="bg-blue-400 transition-all duration-700" />
            <div style={{ width: `${(free/total)*100}%` }} className="bg-green-400 transition-all duration-700" />
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="md:col-span-2 space-y-4">
          <CameraFeed plateEvent={plateEvent} onDetection={onDetection} />
          <div className="card flex gap-3 items-center flex-wrap">
            <button onClick={handleOpenEmergency} className="btn-primary bg-yellow-600 hover:bg-yellow-700 text-sm">
              <Unlock size={16} /> Abrir Barrera Emergencia
            </button>

            {/* NFC status indicator */}
            <div className={`flex items-center gap-2 text-xs px-3 py-1.5 rounded-full border transition-all ${
              nfcStatus === 'reading'  ? 'bg-yellow-50 border-yellow-300 text-yellow-700' :
              nfcStatus === 'sending' ? 'bg-blue-50 border-blue-300 text-blue-700' :
              'bg-gray-50 border-gray-200 text-gray-400'
            }`}>
              <CreditCard size={13} className={nfcStatus ? 'animate-pulse' : ''} />
              <span>
                {nfcStatus === 'reading'  ? 'Leyendo tarjeta NFC...' :
                 nfcStatus === 'sending'  ? 'Verificando...' :
                 'NFC: listo'}
              </span>
            </div>

            <div className="ml-auto flex items-center gap-2 text-sm text-gray-500">
              <Car size={16} />
              <span>Activos: <strong className="text-gray-800">{total - disabled}</strong> / {total}</span>
            </div>
          </div>
        </div>

        <div className="flex flex-col gap-4">
          {/* Detection log */}
          <div className="card flex flex-col">
            <div className="flex items-center gap-2 border-b pb-3 mb-3">
              <Radio className="text-blue-500" size={18} />
              <h3 className="font-bold">Detecciones ALPR</h3>
              {detections.length > 0 && (
                <span className="ml-auto bg-blue-100 text-blue-700 text-[10px] font-bold px-2 py-0.5 rounded-full">{detections.length}</span>
              )}
            </div>
            <div className="overflow-y-auto space-y-1.5" style={{ minHeight: '150px', maxHeight: '250px' }}>
              {detections.length === 0 ? (
                <div className="text-center text-gray-400 mt-6 text-sm">Esperando detecciones...</div>
              ) : (
                detections.map(d => (
                  <div key={d.id} className="flex items-center gap-2 px-2 py-1.5 rounded-lg bg-gray-50 border border-gray-100 text-xs">
                    {statusIcon(d.status)}
                    <span className="font-mono font-bold flex-1">{d.plate}</span>
                    {d.confidence && (
                      <span className="text-[10px] text-gray-400">{Math.round(d.confidence * 100)}%</span>
                    )}
                    <span className={`text-[10px] px-1.5 py-0.5 rounded font-semibold ${statusBadge(d.status)}`}>
                      {d.status === 'verified' ? 'OK' :
                       d.status === 'unregistered' ? 'NO REG' :
                       d.status === 'denied' ? 'DENEGADO' :
                       d.status === 'pending_nfc' ? 'NFC...' :
                       d.status === 'detected' ? 'DET' : d.status}
                    </span>
                    <span className="text-[10px] text-gray-400">{d.time}</span>
                  </div>
                ))
              )}
            </div>
          </div>

          {/* Alerts */}
          <div className="card flex flex-col" style={{ minHeight: '200px' }}>
            <div className="flex items-center gap-2 border-b pb-3 mb-3">
              <AlertTriangle className="text-orange-500" size={18} />
              <h3 className="font-bold">Alertas del Sistema</h3>
              {alerts.length > 0 && (
                <span className="ml-auto bg-red-100 text-red-700 text-xs font-bold px-2 py-0.5 rounded-full">{alerts.length}</span>
              )}
            </div>
            <div className="flex-1 overflow-y-auto space-y-2">
              {alerts.length === 0 ? (
                <div className="text-center text-gray-400 mt-6 text-sm">Sin alertas recientes</div>
              ) : (
                alerts.map(alert => (
                  <div key={alert.id} className={`p-2.5 rounded-lg border text-xs flex gap-2 ${
                    alert.level === 'error' ? 'bg-red-50 border-red-200 text-red-800' :
                    alert.level === 'warning' ? 'bg-yellow-50 border-yellow-200 text-yellow-800' :
                    'bg-green-50 border-green-200 text-green-800'
                  }`}>
                    {alert.level === 'error' ? <XCircle size={14} className="mt-0.5 flex-shrink-0" /> :
                     alert.level === 'warning' ? <AlertTriangle size={14} className="mt-0.5 flex-shrink-0" /> :
                     <CheckCircle2 size={14} className="mt-0.5 flex-shrink-0" />}
                    <div>
                      <span className="font-mono text-[10px] opacity-60 block">{alert.time}</span>
                      {alert.message}
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default GuardView;
