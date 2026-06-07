"""
SmartPark — Diagnosticar Lector de Huellas USB
Escanea puertos COM + USB en busca del sensor
"""

import sys
import time

print("=" * 55)
print("  SmartPark — Diagnostico de Sensor de Huella")
print("=" * 55)

# ─── 1. Escanear USB con pyusb ───
print("\n[1] Buscando dispositivos USB...")
try:
    import usb.core
    import usb.util
    
    devices = usb.core.find(find_all=True)
    found_fp = False
    for d in devices:
        vid = d.idVendor
        pid = d.idProduct
        desc = usb.util.get_string(d, d.iProduct) if d.iProduct else "Desconocido"
        print(f"  VID={vid:#06x}  PID={pid:#06x}  {desc}")
        
        # DP 4500
        if vid == 0x05BA and pid == 0x000A:
            print("    >>> DIGITAL PERSONA 4500 DETECTADO <<<")
            found_fp = True
        # Otros fingerprint comunes
        elif vid == 0x138A:  # Validity
            print("    >>> SENSOR DE HUELLA VALIDITY <<<")
            found_fp = True
        elif vid == 0x0483 and pid == 0x2016:  # STMicroelectronics fingerprint
            print("    >>> POSIBLE SENSOR DE HUELLA ST <<<")
            found_fp = True
        elif vid == 0x10A8:  # Asian Micro / EgisTec
            print("    >>> POSIBLE SENSOR DE HUELLA EgisTec <<<")
            found_fp = True
    
    if not found_fp:
        print("  Ningun sensor de huella USB detectado.")
        print("  -> Si usas AS608 con adaptador USB-TTL, debe aparecer como COM.")
        
except ImportError:
    print("  pyusb no instalado")
except Exception as e:
    print(f"  Error: {e}")

# ─── 2. Escanear puertos COM ───
print("\n[2] Buscando puertos COM...")
try:
    import serial.tools.list_ports
    ports = list(serial.tools.list_ports.comports())
    if ports:
        for p in ports:
            print(f"  {p.device}: {p.description}")
    else:
        print("  No se encontraron puertos COM.")
    
    # Probar AS608 en cada COM
    print("\n[3] Probando cada COM a 57600 baud (AS608)...")
    for p in ports:
        port_name = p.device
        print(f"  {port_name}...", end=" ")
        try:
            ser = serial.Serial(port_name, 57600, timeout=2)
            time.sleep(1.5)
            ser.write(b"FP_VERIFY\n")
            resp = ser.readline().decode().strip()
            if resp:
                print(f"RESPONDE: {resp}")
            else:
                print("sin respuesta")
            ser.close()
        except Exception as e:
            print(f"error: {e}")
except Exception as e:
    print(f"  Error: {e}")

print("\n" + "=" * 55)
print("RESUMEN:")
print("  - Si aparece 'DIGITAL PERSONA 4500' -> usa DP4500Reader")
print("  - Si aparece en COM con respuesta -> usa AS608Reader")
print("  - Si no aparece nada -> modo SIMULADO")
print("=" * 55)
