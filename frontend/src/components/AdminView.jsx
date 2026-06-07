import React, { useState, useEffect, useRef } from 'react';
import { UserPlus, Car, Settings, BarChart3, Users, Activity, ParkingCircle, ClipboardList, RefreshCw, ArrowDownCircle, ArrowUpCircle, Clock, CreditCard, Radio } from 'lucide-react';

const KpiCard = ({ icon: Icon, label, value, sub, color }) => (
  <div className="card flex items-start gap-4">
    <div className={`p-3 rounded-xl ${color}`}>
      <Icon size={22} className="text-white" />
    </div>
    <div>
      <p className="text-xs text-gray-500 uppercase font-bold tracking-wide">{label}</p>
      <p className="text-3xl font-extrabold text-gray-800">{value ?? '—'}</p>
      {sub && <p className="text-xs text-gray-400 mt-0.5">{sub}</p>}
    </div>
  </div>
);

const STATUS_CONFIG = {
  pending:   { label: 'Pendiente',  cls: 'bg-yellow-100 text-yellow-800' },
  active:    { label: 'Activo',     cls: 'bg-green-100 text-green-800' },
  completed: { label: 'Completado', cls: 'bg-blue-100 text-blue-800' },
  cancelled: { label: 'Cancelado',  cls: 'bg-red-100 text-red-800' },
};

const AdminView = ({ spots }) => {
  const host = window.location.hostname;
  
  const getLocalDateString = () => {
    const localDate = new Date();
    const offset = localDate.getTimezoneOffset();
    return new Date(localDate.getTime() - (offset * 60 * 1000)).toISOString().slice(0, 10);
  };

  const [users, setUsers]       = useState([]);
  const [stats, setStats]       = useState(null);
  const [activity, setActivity] = useState([]);
  const [actDate, setActDate]   = useState(getLocalDateString());
  const [loadingAct, setLoadingAct] = useState(false);
  const [form, setForm]         = useState({ full_name: '', email: '', role: 'user', plate: '', vehicle_model: '', vehicle_color: '', nfc_uid: '', nfc_label: '' });
  const [registrando, setRegistrando] = useState(false);
  const [resForm, setResForm]   = useState({ user_id: '', spot_id: '' });
  const [capturingNfc, setCapturingNfc] = useState(false);
  const captureTimerRef = useRef(null);

  const startCaptureNfc = () => {
    setCapturingNfc(true);
    const poll = async () => {
      const res = await fetch(`http://${host}:8000/api/hardware/latest-reading?type=nfc`);
      const data = await res.json();
      if (data.found) {
        setForm(prev => ({ ...prev, nfc_uid: data.value }));
        setCapturingNfc(false);
        clearTimeout(captureTimerRef.current);
      } else {
        captureTimerRef.current = setTimeout(poll, 1000);
      }
    };
    poll();
    setTimeout(() => { setCapturingNfc(false); }, 30000);
  };

  const fetchUsers = async () => {
    try {
      const res  = await fetch(`http://${host}:8000/api/users`);
      const data = await res.json();
      setUsers(data);
      if (data.length > 0) setResForm(prev => ({ ...prev, user_id: data[0].id }));
    } catch (e) { console.error(e); }
  };

  const fetchStats = async () => {
    try {
      const res  = await fetch(`http://${host}:8000/api/stats`);
      const data = await res.json();
      setStats(data);
    } catch (e) { console.error(e); }
  };

  const fetchActivity = async (dateStr) => {
    setLoadingAct(true);
    try {
      const res  = await fetch(`http://${host}:8000/api/activity?date=${dateStr}`);
      const data = await res.json();
      setActivity(data);
    } catch (e) { console.error(e); }
    finally { setLoadingAct(false); }
  };

  useEffect(() => {
    fetchUsers();
    fetchStats();
    fetchActivity(actDate);
    const freeSpot = spots.find(s => s.status === 'free');
    if (freeSpot) setResForm(prev => ({ ...prev, spot_id: freeSpot.id }));
    // Auto-refresh de actividad cada 30 segundos
    const interval = setInterval(() => { fetchStats(); fetchActivity(actDate); }, 30000);
    return () => clearInterval(interval);
  }, [spots]);

  const handleCreateUser = async (e) => {
    e.preventDefault();
    setRegistrando(true);
    try {
      const res = await fetch(`http://${host}:8000/api/register`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(form)
      });
      const data = await res.json();
      if (res.ok) {
        alert(`Usuario registrado exitosamente\n\n${data.data.user.full_name}\n${data.data.vehicle ? `Placa: ${data.data.vehicle.plate}` : ''}${data.data.fingerprint ? '\nHuella registrada' : ''}${data.data.nfc ? '\nNFC registrado' : ''}`);
      } else {
        alert(`Error: ${data.detail || 'Error desconocido'}`);
      }
      fetchUsers(); fetchStats();
      setForm({ full_name: '', email: '', role: 'user', plate: '', vehicle_model: '', vehicle_color: '', nfc_uid: '', nfc_label: '' });
    } catch (e) { alert('Error de conexión con el servidor'); }
    finally { setRegistrando(false); }
  };

  const handleSpotAction = async (spotId, action) => {
    try {
      await fetch(`http://${host}:8000/api/spots/${spotId}/${action}`, { method: 'POST' });
      fetchStats();
    } catch (e) { console.error(e); }
  };

  const handleManualRes = async (e) => {
    e.preventDefault();
    try {
      const res  = await fetch(`http://${host}:8000/api/admin/reservations`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: parseInt(resForm.user_id), spot_id: parseInt(resForm.spot_id) })
      });
      const data = await res.json();
      alert(data.error || data.message);
      fetchStats();
    } catch (e) { console.error(e); }
  };

  return (
    <div className="space-y-8">
      {/* ── KPIs ── */}
      <div>
        <h2 className="text-xl font-bold font-headline mb-4">Indicadores del Sistema</h2>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <KpiCard icon={ParkingCircle} label="Puestos Libres"    value={stats?.free}               sub={`de ${stats?.total} totales`}       color="bg-green-500" />
          <KpiCard icon={Activity}      label="Tasa Ocupación"    value={stats ? `${stats.occupancy_rate}%` : '—'} sub="vehículos dentro"   color="bg-red-500" />
          <KpiCard icon={Users}         label="Usuarios Reg."     value={stats?.total_users}         sub="en el sistema"                      color="bg-blue-500" />
          <KpiCard icon={BarChart3}     label="Reservas Activas"  value={stats?.active_reservations} sub={`de ${stats?.total_reservations} totales`} color="bg-purple-500" />
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Gestión de Puestos */}
        <div className="card">
          <div className="flex items-center gap-2 border-b pb-3 mb-4">
            <Settings size={18} className="text-gray-500" />
            <h3 className="font-bold text-lg">Gestión del Parqueo</h3>
          </div>
          <div className="overflow-y-auto max-h-64">
            <table className="w-full text-sm text-left">
              <thead className="bg-gray-50 text-gray-700 sticky top-0">
                <tr>
                  <th className="p-2">Puesto</th>
                  <th className="p-2">Estado</th>
                  <th className="p-2">Acción</th>
                </tr>
              </thead>
              <tbody>
                {spots.map(spot => (
                  <tr key={spot.id} className="border-b hover:bg-gray-50">
                    <td className="p-2 font-mono font-bold">{spot.number}</td>
                    <td className="p-2">
                      <span className={`px-2 py-0.5 rounded text-xs font-semibold ${
                        spot.status === 'free'     ? 'bg-green-100 text-green-800' :
                        spot.status === 'occupied' ? 'bg-red-100 text-red-800' :
                        spot.status === 'reserved' ? 'bg-blue-100 text-blue-800' :
                        'bg-gray-200 text-gray-700'
                      }`}>
                        {spot.status.toUpperCase()}
                      </span>
                    </td>
                    <td className="p-2">
                      {spot.status !== 'disabled' ? (
                        <button onClick={() => handleSpotAction(spot.id, 'disable')}
                          className="text-xs bg-red-50 hover:bg-red-100 text-red-600 px-3 py-1 rounded border border-red-200">
                          Inhabilitar
                        </button>
                      ) : (
                        <button onClick={() => handleSpotAction(spot.id, 'enable')}
                          className="text-xs bg-green-50 hover:bg-green-100 text-green-600 px-3 py-1 rounded border border-green-200">
                          Habilitar
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Reserva Manual */}
        <div className="card">
          <div className="flex items-center gap-2 border-b pb-3 mb-4">
            <Car size={18} className="text-primary" />
            <h3 className="font-bold text-lg">Generar Reserva Directa</h3>
          </div>
          <form onSubmit={handleManualRes} className="space-y-4">
            <div>
              <label className="block text-sm font-medium mb-1">Usuario</label>
              <select value={resForm.user_id} onChange={e => setResForm({ ...resForm, user_id: e.target.value })} className="w-full border p-2 rounded">
                {users.map(u => <option key={u.id} value={u.id}>{u.full_name} ({u.email})</option>)}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Puesto (Solo Libres)</label>
              <select value={resForm.spot_id} onChange={e => setResForm({ ...resForm, spot_id: e.target.value })} className="w-full border p-2 rounded">
                {spots.filter(s => s.status === 'free').map(s => <option key={s.id} value={s.id}>{s.number}</option>)}
              </select>
            </div>
            <button type="submit" className="btn-primary w-full justify-center">Crear Reserva Urgente</button>
          </form>
        </div>

        {/* Gestión de Usuarios */}
        <div className="card md:col-span-2">
          <div className="flex items-center gap-2 border-b pb-3 mb-4">
            <UserPlus size={18} className="text-blue-500" />
            <h3 className="font-bold text-lg">Gestión de Usuarios</h3>
          </div>
          <div className="flex flex-col md:flex-row gap-6">
            <form onSubmit={handleCreateUser} className="space-y-3 md:w-2/5">
              <div className="grid grid-cols-2 gap-3">
                <div className="col-span-2">
                  <label className="text-xs font-semibold text-gray-500 mb-1 block">Datos del Usuario</label>
                  <input required type="text" placeholder="Nombre completo" className="w-full border p-2 rounded text-sm"
                    value={form.full_name} onChange={e => setForm({ ...form, full_name: e.target.value })} />
                  <input required type="email" placeholder="Correo electrónico" className="w-full border p-2 rounded text-sm mt-2"
                    value={form.email} onChange={e => setForm({ ...form, email: e.target.value })} />
                </div>
                <select className="w-full border p-2 rounded text-sm" value={form.role} onChange={e => setForm({ ...form, role: e.target.value })}>
                  <option value="user">Usuario Regular</option>
                  <option value="guard">Guardia</option>
                  <option value="admin">Administrador</option>
                </select>
              </div>

              <div>
                <label className="text-xs font-semibold text-gray-500 mb-1 flex items-center gap-1">
                  <Car size={12} /> Vehículo (opcional)
                </label>
                <div className="grid grid-cols-3 gap-2">
                  <input type="text" placeholder="Placa ej: ABC-123" className="border p-2 rounded text-sm uppercase font-mono col-span-3"
                    value={form.plate} onChange={e => setForm({ ...form, plate: e.target.value.toUpperCase() })} />
                  <input type="text" placeholder="Modelo" className="border p-2 rounded text-sm"
                    value={form.vehicle_model} onChange={e => setForm({ ...form, vehicle_model: e.target.value })} />
                  <input type="text" placeholder="Color" className="border p-2 rounded text-sm"
                    value={form.vehicle_color} onChange={e => setForm({ ...form, vehicle_color: e.target.value })} />
                </div>
              </div>

              <div>
                <label className="text-xs font-semibold text-gray-500 mb-1 flex items-center gap-1">
                  <CreditCard size={12} /> Tarjeta NFC (obligatorio)
                </label>
                <div className="grid grid-cols-3 gap-2">
                  <input type="text" placeholder="UID ej: 8A3F229C" className="border p-2 rounded text-sm font-mono col-span-3 uppercase"
                    value={form.nfc_uid} onChange={e => setForm({ ...form, nfc_uid: e.target.value.toUpperCase() })} />
                  <div className="col-span-3 flex gap-1">
                    <input type="text" placeholder="Etiqueta (ej: Tarjeta Carlos)" className="flex-1 border p-2 rounded text-sm"
                      value={form.nfc_label} onChange={e => setForm({ ...form, nfc_label: e.target.value })} />
                    <button type="button" onClick={startCaptureNfc} disabled={capturingNfc}
                      className={`px-3 py-2 rounded text-sm font-medium whitespace-nowrap transition-all ${
                        capturingNfc
                          ? 'bg-yellow-100 text-yellow-700 border border-yellow-300 animate-pulse'
                          : 'bg-blue-50 text-blue-600 border border-blue-200 hover:bg-blue-100'
                      }`}>
                      <CreditCard size={14} className="inline mr-1" />{capturingNfc ? 'Esperando NFC...' : 'Leer NFC'}
                    </button>
                  </div>
                </div>
              </div>

              <button type="submit" disabled={registrando} className="bg-blue-600 hover:bg-blue-700 text-white font-semibold py-2 px-4 rounded w-full disabled:opacity-50 transition-all">
                {registrando ? 'Registrando...' : 'Registro Completo'}
              </button>
            </form>
            <div className="md:w-3/5 overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="bg-gray-50 text-gray-700">
                  <tr>
                    <th className="p-2">ID</th>
                    <th className="p-2">Nombre</th>
                    <th className="p-2">Email</th>
                    <th className="p-2">Rol</th>
                    <th className="p-2">Placa</th>
                    <th className="p-2">NFC</th>
                  </tr>
                </thead>
                <tbody>
                  {users.map(u => (
                    <tr key={u.id} className="border-b hover:bg-gray-50">
                      <td className="p-2 text-gray-400">{u.id}</td>
                      <td className="p-2 font-medium">{u.full_name}</td>
                      <td className="p-2 text-gray-600 text-xs">{u.email}</td>
                      <td className="p-2">
                        <span className={`text-xs px-2 py-0.5 rounded font-semibold ${
                          u.role === 'admin' ? 'bg-purple-100 text-purple-700' :
                          u.role === 'guard' ? 'bg-yellow-100 text-yellow-700' :
                          'bg-gray-100 text-gray-600'
                        }`}>{u.role}</span>
                      </td>
                      <td className="p-2">
                        {u.plate
                          ? <span className="font-mono text-xs bg-gray-100 px-1.5 py-0.5 rounded">{u.plate}</span>
                          : <span className="text-gray-300">—</span>
                        }
                      </td>
                      <td className="p-2">
                        {u.nfc_uid
                          ? <span className="font-mono text-[10px] bg-blue-50 text-blue-700 px-1 py-0.5 rounded">{u.nfc_uid}</span>
                          : <span className="text-gray-300">—</span>
                        }
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>

      </div>

      {/* ── Registro de Movimientos Diarios ── */}
      <div className="card">
        <div className="flex flex-col md:flex-row md:items-center gap-4 border-b pb-4 mb-4">
          <div className="flex items-center gap-2">
            <ClipboardList size={20} className="text-primary" />
            <h3 className="font-bold text-lg">Registro de Movimientos</h3>
          </div>

          {/* Selector de fecha */}
          <div className="flex items-center gap-2 md:ml-auto">
            <Clock size={15} className="text-gray-400" />
            <input
              type="date"
              value={actDate}
              max={new Date().toISOString().slice(0, 10)}
              onChange={e => { setActDate(e.target.value); fetchActivity(e.target.value); }}
              className="border rounded px-3 py-1.5 text-sm"
            />
            <button
              onClick={() => fetchActivity(actDate)}
              disabled={loadingAct}
              className="flex items-center gap-1 text-xs px-3 py-1.5 rounded border hover:bg-gray-100 disabled:opacity-50 transition-all"
            >
              <RefreshCw size={13} className={loadingAct ? 'animate-spin' : ''} />
              Actualizar
            </button>
          </div>

          {/* Contadores rápidos */}
          <div className="flex gap-3 text-xs font-semibold">
            <span className="bg-green-100 text-green-800 px-2 py-1 rounded">
              {activity.filter(a => a.status === 'active').length} Activos
            </span>
            <span className="bg-blue-100 text-blue-800 px-2 py-1 rounded">
              {activity.filter(a => a.status === 'completed').length} Completados
            </span>
            <span className="bg-yellow-100 text-yellow-800 px-2 py-1 rounded">
              {activity.filter(a => a.status === 'pending').length} Pendientes
            </span>
          </div>
        </div>

        {activity.length === 0 && !loadingAct ? (
          <div className="text-center py-12 text-gray-400">
            <ClipboardList size={36} className="mx-auto mb-2 opacity-30" />
            <p className="text-sm">Sin movimientos registrados para esta fecha.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-gray-50 text-gray-600 uppercase text-xs tracking-wide">
                <tr>
                  <th className="p-3">Tipo</th>
                  <th className="p-3">Matrícula</th>
                  <th className="p-3">Usuario</th>
                  <th className="p-3">Rol</th>
                  <th className="p-3">Puesto</th>
                  <th className="p-3">Entrada</th>
                  <th className="p-3">Salida</th>
                  <th className="p-3">Estado</th>
                  <th className="p-3">Código</th>
                </tr>
              </thead>
              <tbody>
                {activity.map(row => {
                  const st = STATUS_CONFIG[row.status] || { label: row.status, cls: 'bg-gray-100 text-gray-700' };
                  const isEntry = row.status === 'active';
                  return (
                    <tr key={row.id} className="border-b hover:bg-gray-50 transition-colors">
                      {/* Tipo entrada/salida */}
                      <td className="p-3">
                        {isEntry
                          ? <span className="flex items-center gap-1 text-green-600 font-semibold"><ArrowDownCircle size={14} /> Entrada</span>
                          : row.status === 'completed'
                            ? <span className="flex items-center gap-1 text-blue-600 font-semibold"><ArrowUpCircle size={14} /> Salida</span>
                            : <span className="flex items-center gap-1 text-yellow-600 font-semibold"><Clock size={14} /> Reservado</span>
                        }
                      </td>
                      {/* Matrícula */}
                      <td className="p-3">
                        <span className="font-mono font-bold bg-gray-100 px-2 py-0.5 rounded text-gray-800">
                          {row.plate}
                        </span>
                      </td>
                      {/* Usuario */}
                      <td className="p-3 font-medium">{row.user_name}</td>
                      {/* Rol */}
                      <td className="p-3">
                        <span className={`text-xs px-2 py-0.5 rounded font-semibold ${
                          row.user_role === 'admin'   ? 'bg-purple-100 text-purple-700' :
                          row.user_role === 'guard'   ? 'bg-yellow-100 text-yellow-700' :
                          row.user_role === 'visitor' ? 'bg-gray-100 text-gray-600' :
                          'bg-blue-100 text-blue-700'
                        }`}>{row.user_role}</span>
                      </td>
                      {/* Puesto */}
                      <td className="p-3 font-mono font-bold text-primary">{row.spot}</td>
                      {/* Entrada */}
                      <td className="p-3 text-gray-700">{row.entry_time}</td>
                      {/* Salida */}
                      <td className="p-3 text-gray-500">{row.exit_time}</td>
                      {/* Estado */}
                      <td className="p-3">
                        <span className={`text-xs px-2 py-0.5 rounded font-semibold ${st.cls}`}>
                          {st.label}
                        </span>
                      </td>
                      {/* Código */}
                      <td className="p-3 font-mono text-xs text-gray-400">{row.code}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

    </div>
  );
};

export default AdminView;
