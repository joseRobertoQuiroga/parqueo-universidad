import React, { useState, useEffect, useRef, useCallback } from 'react';
import VisitorMap from './components/VisitorMap';
import Simulator from './components/Simulator';
import GuardView from './components/GuardView';
import AdminView from './components/AdminView';
import { LayoutDashboard, MessageCircle } from 'lucide-react';

function App() {
  const [activeTab, setActiveTab] = useState('visitor');
  const [spots, setSpots] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [plateEvent, setPlateEvent] = useState(null);
  const [detections, setDetections] = useState([]);
  const [loading, setLoading] = useState(true);
  const [backendOnline, setBackendOnline] = useState(false);
  const wsRef = useRef(null);
  // Ref to track auto-clear timeout so we can cancel on new events
  const autoClearTimerRef = useRef(null);

  const addAlert = useCallback((alert) => {
    setAlerts(prev => [{ id: Date.now(), ...alert, time: new Date().toLocaleTimeString() }, ...prev].slice(0, 20));
  }, []);

  const addDetection = useCallback((detect) => {
    setDetections(prev => {
      if (prev.length > 0 && prev[0].plate === detect.plate) {
        if (prev[0].status === detect.status) return prev;
        const copy = [...prev];
        copy[0] = { ...copy[0], status: detect.status, time: detect.time || new Date().toLocaleTimeString() };
        return copy;
      }
      return [{ id: Date.now(), ...detect, time: detect.time || new Date().toLocaleTimeString() }, ...prev].slice(0, 20);
    });
  }, []);

  useEffect(() => {
    const host = window.location.hostname;
    let reconnectTimer = null;

    const fetchSpots = async () => {
      try {
        setLoading(true);
        const response = await fetch(`http://${host}:8000/api/puestos`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        setSpots(data);
        setBackendOnline(true);
        console.log(`SmartPark: ${data.length} puestos cargados`);
      } catch (e) {
        console.warn("SmartPark: Backend no disponible, reintentando en 5s...", e.message);
        setBackendOnline(false);
        reconnectTimer = setTimeout(fetchSpots, 5000);
      } finally {
        setLoading(false);
      }
    };
    fetchSpots();

    const connect = () => {
      if (wsRef.current !== null && wsRef.current.readyState === WebSocket.OPEN) return;
      const socket = new WebSocket(`ws://${host}:8000/ws/mapa`);
      wsRef.current = socket;

      socket.onopen = () => console.log("SmartPark WS conectado");
      socket.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data.type === 'spot_update') {
            setSpots(prev => prev.map(s => s.id === data.spot_id ? { ...s, status: data.status } : s));
          }
          if (data.type === 'alert') {
            addAlert({ level: data.level, message: data.message });
          }
          if (data.type === 'plate_detected') {
            const evt = { plate: data.plate, status: data.status, user: data.user };
            setPlateEvent(evt);
            // Add to persistent detections list
            setDetections(prev => {
              if (prev.length > 0 && prev[0].plate === data.plate) {
                if (prev[0].status === data.status) return prev;
                const copy = [...prev];
                copy[0] = { ...copy[0], status: data.status, time: new Date().toLocaleTimeString() };
                return copy;
              }
              return [{ id: Date.now(), plate: data.plate, confidence: null, user: data.user, status: data.status, time: new Date().toLocaleTimeString(), source: 'server' }, ...prev].slice(0, 20);
            });
            // Auto-clear: verified 5s, denied 4s, pending_nfc 30s
            clearTimeout(autoClearTimerRef.current);
            if (data.status === 'verified') {
              autoClearTimerRef.current = setTimeout(() => setPlateEvent(null), 5000);
            } else if (data.status === 'pending_nfc') {
              autoClearTimerRef.current = setTimeout(() => {
                setPlateEvent(null);
                addAlert({ level: 'warning', message: 'NFC no recibido a tiempo. Estado reiniciado.' });
              }, 30000);
            } else if (data.status === 'denied') {
              autoClearTimerRef.current = setTimeout(() => setPlateEvent(null), 4000);
            }
          }
          if (data.type === 'cancel_pending') {
            setPlateEvent(null);
          }
        } catch (e) {}
      };
      socket.onerror = () => {};
      socket.onclose = () => {
        if (wsRef.current !== null) {
          setTimeout(connect, 3000);
        }
      };
    };

    // Esperar a que el backend esté listo antes de conectar WS
    const waitForBackend = setInterval(async () => {
      try {
        const r = await fetch(`http://${host}:8000/`);
        if (r.ok) {
          clearInterval(waitForBackend);
          connect();
          fetchSpots();
        }
      } catch (e) {}
    }, 2000);

    return () => {
      clearInterval(waitForBackend);
      if (reconnectTimer) clearTimeout(reconnectTimer);
      wsRef.current = null;
    };
  }, [addAlert]);

  // Clear plate overlay after 8s if no new WS event
  useEffect(() => {
    if (!plateEvent) return;
    if (plateEvent.status === 'pending_nfc') return; // handled above with 30s timer
    const t = setTimeout(() => setPlateEvent(null), 8000);
    return () => clearTimeout(t);
  }, [plateEvent]);

  const tabs = [
    { key: 'visitor',   label: 'Vista Visitante' },
    { key: 'guardia',   label: 'Vista Guardia' },
    { key: 'admin',     label: 'Administración' },
    { key: 'simulator', label: 'Simulador de Hardware' },
  ];

  return (
    <div className="min-h-screen bg-background text-on-background">
      {/* Navbar */}
      <header className="bg-white border-b border-surface-container h-16 sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-6 h-full flex items-center gap-8">
          <div className="flex items-center gap-2 flex-shrink-0">
            <div className="bg-primary text-white p-2 rounded-lg">
              <LayoutDashboard size={20} />
            </div>
            <h1 className="text-xl font-bold font-headline text-primary">
              SmartPark <span className="text-gray-400 font-normal">UDINOVA</span>
            </h1>
          </div>

          <nav className="flex gap-1">
            {tabs.map(t => (
              <button
                key={t.key}
                onClick={() => setActiveTab(t.key)}
                className={`px-4 py-2 rounded-lg text-sm font-semibold transition-all ${
                  activeTab === t.key ? 'bg-primary/10 text-primary' : 'text-gray-500 hover:bg-gray-100'
                }`}
              >
                {t.label}
              </button>
            ))}
          </nav>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-6xl mx-auto px-6 py-8">
        {activeTab === 'visitor' && (
          <div className="animate-in fade-in duration-300">
            <div className="mb-8 text-center">
              <h2 className="text-3xl font-bold font-headline">Disponibilidad en Tiempo Real</h2>
              <p className="text-gray-500">Consulta el estado de los puestos antes de ingresar al campus.</p>
            </div>
            <VisitorMap spots={spots} loading={loading} />
          </div>
        )}

        {activeTab === 'guardia' && (
          <div className="animate-in fade-in duration-300">
            <GuardView
              spots={spots}
              alerts={alerts}
              plateEvent={plateEvent}
              detections={detections}
              onDetection={addDetection}
            />
          </div>
        )}

        {activeTab === 'admin' && (
          <div className="animate-in fade-in duration-300">
            <AdminView spots={spots} />
          </div>
        )}

        {activeTab === 'simulator' && (
          <div className="animate-in fade-in duration-300">
            <div className="mb-8 text-center">
              <h2 className="text-3xl font-bold font-headline">Panel de Control de Ingeniería</h2>
              <p className="text-gray-500">Simula eventos físicos para validar la respuesta del servidor.</p>
            </div>
            <Simulator spots={spots} />
          </div>
        )}
      </main>

      {/* Footer */}
      <footer className="border-t border-surface-container bg-white mt-8 py-4">
        <div className="max-w-6xl mx-auto px-6 flex flex-col md:flex-row justify-between items-center gap-4">
          <span className="text-sm text-gray-400">© 2026 SmartPark UDINOVA v3.0</span>
          <a
            href="https://wa.me/1234567890"
            target="_blank"
            rel="noreferrer"
            className="btn-primary bg-[#25D366] hover:bg-[#128C7E] border-none shadow-lg shadow-green-200"
          >
            <MessageCircle size={20} />
            Reservar por WhatsApp
          </a>
        </div>
      </footer>
    </div>
  );
}

export default App;
