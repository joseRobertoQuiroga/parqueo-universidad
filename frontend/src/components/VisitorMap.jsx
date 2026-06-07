import React from 'react';
import { MapPin, Info, WifiOff } from 'lucide-react';

const VisitorMap = ({ spots = [], loading = false }) => {
  const stats = {
    free: spots.filter(s => s.status === 'free').length,
    occupied: spots.filter(s => s.status === 'occupied').length,
    reserved: spots.filter(s => s.status === 'reserved').length,
  };

  return (
    <div className="w-full max-w-5xl mx-auto p-4">
      {/* Header con estadísticas */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
        <div className="card border-l-4 border-spot-free flex justify-between items-center">
          <div>
            <p className="text-xs uppercase font-bold text-gray-500">Libres</p>
            <p className="text-2xl font-bold text-spot-free">{stats.free}</p>
          </div>
          <div className="bg-spot-free/10 p-2 rounded-full text-spot-free">
            <Info size={20} />
          </div>
        </div>
        <div className="card border-l-4 border-spot-occupied flex justify-between items-center">
          <div>
            <p className="text-xs uppercase font-bold text-gray-500">Ocupados</p>
            <p className="text-2xl font-bold text-spot-occupied">{stats.occupied}</p>
          </div>
          <div className="bg-spot-occupied/10 p-2 rounded-full text-spot-occupied">
            <Info size={20} />
          </div>
        </div>
        <div className="card border-l-4 border-spot-reserved flex justify-between items-center">
          <div>
            <p className="text-xs uppercase font-bold text-gray-500">Reservados</p>
            <p className="text-2xl font-bold text-spot-reserved">{stats.reserved}</p>
          </div>
          <div className="bg-spot-reserved/10 p-2 rounded-full text-spot-reserved">
            <Info size={20} />
          </div>
        </div>
      </div>

      {/* Plano 2D */}
      <div className="card bg-surface-container/50 min-h-[400px] relative overflow-hidden flex flex-col items-center justify-center border-dashed border-2">
        <div className="absolute top-4 left-4 flex items-center gap-2 text-primary font-bold">
          <MapPin size={20} />
          <span>Zona A - Campus Central</span>
        </div>

        {loading && (
          <div className="text-center text-gray-400">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary mx-auto mb-2" />
            <p className="text-sm">Cargando puestos...</p>
          </div>
        )}

        {!loading && spots.length === 0 && (
          <div className="text-center text-gray-400">
            <WifiOff size={40} className="mx-auto mb-2 opacity-50" />
            <p className="text-sm font-medium">No se pudieron cargar los puestos</p>
            <p className="text-xs mt-1">Verifica que el backend esté corriendo en <code className="bg-gray-100 px-1 rounded">backend:8000</code></p>
          </div>
        )}

        {spots.length > 0 && (
          <>
            <div className="w-full max-w-lg p-10 grid grid-cols-4 gap-3">
              {spots.map((spot) => (
                <div 
                  key={spot.id}
                  className={`
                    aspect-[3/4] rounded-lg border-2 flex flex-col items-center justify-center relative transition-all duration-500
                    ${spot.status === 'free' ? 'bg-green-50 border-green-300' : ''}
                    ${spot.status === 'occupied' ? 'bg-red-50 border-red-300' : ''}
                    ${spot.status === 'reserved' ? 'bg-blue-50 border-blue-300' : ''}
                    ${spot.status === 'disabled' ? 'bg-gray-100 border-gray-300' : ''}
                  `}
                >
                  <span className="text-xs font-mono absolute top-1.5 left-1.5 opacity-50">{spot.number}</span>
                  {spot.status === 'free' && <span className="text-green-600 text-xs font-bold">LIBRE</span>}
                  {spot.status === 'occupied' && (
                    <div className="w-4/5 h-2/5 bg-gray-400 rounded-sm shadow-inner" />
                  )}
                  {spot.status === 'reserved' && (
                    <span className="text-[11px] font-bold text-blue-600">RSV</span>
                  )}
                  {spot.status === 'disabled' && (
                    <span className="text-xl font-bold text-gray-400">×</span>
                  )}
                </div>
              ))}
            </div>
            
            <div className="w-full max-w-lg h-10 bg-surface-container border-y border-dashed border-gray-400 flex items-center justify-center gap-6 text-gray-300 text-sm">
              <span>⮟  ENTRADA  ⮟</span>
            </div>
          </>
        )}
      </div>
    </div>
  );
};

export default VisitorMap;
