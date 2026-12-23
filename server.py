"""Stream Deck local: servidor Flask para controlar el PC desde una tablet."""

import ctypes
import ipaddress
import os
import platform
import shutil
import socket
import subprocess
import threading
import time
import webbrowser
from datetime import date, datetime, timedelta
from pathlib import Path

import recurring_ical_events
import requests
from dotenv import load_dotenv
from flask import Flask, abort, jsonify, render_template, request
from icalendar import Calendar

# =====================================================================
#  CONFIGURACIÓN
# =====================================================================
# La URL privada del calendario NO va en el código: se lee del archivo .env
# (que no se sube a GitHub) o de una variable de entorno llamada ICAL_URL.
# Si está vacía, se muestran eventos de ejemplo.
load_dotenv(Path(__file__).resolve().parent / ".env")
ICAL_URL = os.environ.get("ICAL_URL", "").strip()
PUERTO = 5000
CACHE_SEGUNDOS = 300

SISTEMA = platform.system()  # "Windows", "Linux" o "Darwin"


# =====================================================================
#  ACCIONES PERSONALIZADAS (edita aquí)
# =====================================================================
def lanzar(*comando):
    """Ejecuta un programa sin bloquear el servidor."""
    subprocess.Popen(list(comando), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def abrir(ruta_o_uri):
    """Abre un archivo, carpeta o URI con el programa predeterminado."""
    if SISTEMA == "Windows":
        os.startfile(ruta_o_uri)
    elif SISTEMA == "Darwin":
        lanzar("open", ruta_o_uri)
    else:
        lanzar("xdg-open", ruta_o_uri)


def primer_disponible(*comandos):
    """En Linux/macOS, lanza el primer programa de la lista que esté instalado."""
    for comando in comandos:
        if shutil.which(comando[0]):
            lanzar(*comando)
            return
    raise RuntimeError("No hay ningún programa compatible instalado")


def abrir_navegador():
    if not webbrowser.open("https://www.google.com"):
        raise RuntimeError("No se pudo abrir el navegador")


def abrir_descargas():
    carpeta = Path.home() / "Downloads"
    if SISTEMA == "Linux" and shutil.which("xdg-user-dir"):
        salida = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True)
        carpeta = Path(salida.stdout.strip() or carpeta)
    abrir(str(carpeta))


def bloquear_pc():
    if SISTEMA == "Windows":
        if not ctypes.windll.user32.LockWorkStation():
            raise RuntimeError("Windows no permitió bloquear la sesión")
    elif SISTEMA == "Darwin":
        lanzar("pmset", "displaysleepnow")
    else:
        primer_disponible(["loginctl", "lock-session"], ["xdg-screensaver", "lock"])


def abrir_spotify():
    abrir("spotify:")


def abrir_calculadora():
    if SISTEMA == "Windows":
        lanzar("calc.exe")
    elif SISTEMA == "Darwin":
        lanzar("open", "-a", "Calculator")
    else:
        primer_disponible(["gnome-calculator"], ["kcalc"], ["galculator"], ["xcalc"])


def abrir_terminal():
    if SISTEMA == "Windows":
        subprocess.Popen(["cmd.exe"], creationflags=subprocess.CREATE_NEW_CONSOLE)
    elif SISTEMA == "Darwin":
        lanzar("open", "-a", "Terminal")
    else:
        primer_disponible(["x-terminal-emulator"], ["gnome-terminal"], ["konsole"],
                          ["xfce4-terminal"], ["xterm"])


def abrir_youtube():
    if not webbrowser.open("https://www.youtube.com"):
        raise RuntimeError("No se pudo abrir el navegador")


def comando_personalizado():
    # Cambia el comando por el que quieras. Usa una lista: ["programa", "argumento"]
    if SISTEMA == "Windows":
        lanzar("notepad.exe")
    else:
        abrir(str(Path.home()))


# El orden define la posición en la cuadrícula 4x2.
# Iconos disponibles: globe, download, lock, music, calc, terminal, video, bolt
ACCIONES = {
    "navegador":   {"titulo": "Navegador",   "icono": "globe",    "color": "#3b82f6", "funcion": abrir_navegador},
    "descargas":   {"titulo": "Descargas",   "icono": "download", "color": "#22c55e", "funcion": abrir_descargas},
    "spotify":     {"titulo": "Spotify",     "icono": "music",    "color": "#1db954", "funcion": abrir_spotify},
    "youtube":     {"titulo": "YouTube",     "icono": "video",    "color": "#ef4444", "funcion": abrir_youtube},
    "calculadora": {"titulo": "Calculadora", "icono": "calc",     "color": "#f59e0b", "funcion": abrir_calculadora},
    "terminal":    {"titulo": "Terminal",    "icono": "terminal", "color": "#a855f7", "funcion": abrir_terminal},
    "comando":     {"titulo": "Mi comando",  "icono": "bolt",     "color": "#06b6d4", "funcion": comando_personalizado},
    "bloquear":    {"titulo": "Bloquear PC", "icono": "lock",     "color": "#f43f5e", "funcion": bloquear_pc},
}


# =====================================================================
#  MULTIMEDIA
# =====================================================================
TECLAS = {
    "play_pause": "playpause",
    "next": "nexttrack",
    "prev": "prevtrack",
    "vol_up": "volumeup",
    "vol_down": "volumedown",
    "mute": "volumemute",
}

TECLAS_X11 = {
    "play_pause": "XF86AudioPlay",
    "next": "XF86AudioNext",
    "prev": "XF86AudioPrev",
    "vol_up": "XF86AudioRaiseVolume",
    "vol_down": "XF86AudioLowerVolume",
    "mute": "XF86AudioMute",
}

COMANDOS_LINUX = {
    "play_pause": [["playerctl", "play-pause"]],
    "next": [["playerctl", "next"]],
    "prev": [["playerctl", "previous"]],
    "vol_up": [["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", "5%+"],
               ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "+5%"]],
    "vol_down": [["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "5%-"],
                 ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "-5%"]],
    "mute": [["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"],
             ["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"]],
}


def pulsar_multimedia(accion):
    if SISTEMA != "Linux":
        # pyautogui envía las teclas multimedia reales del sistema
        import pyautogui
        pyautogui.press(TECLAS[accion])
        return

    # En Linux pyautogui no envía teclas multimedia: se usan utilidades del sistema
    comandos = list(COMANDOS_LINUX[accion])
    if os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        comandos.append(["xdotool", "key", TECLAS_X11[accion]])

    for comando in comandos:
        if shutil.which(comando[0]):
            if subprocess.run(comando, capture_output=True, timeout=3).returncode == 0:
                return
    raise RuntimeError("Instala playerctl (y wpctl o pactl) o abre un reproductor")


# =====================================================================
#  CALENDARIO
# =====================================================================
_cache = {"calendario": None, "momento": 0.0, "intento": 0.0}
_candado = threading.Lock()


def eventos_de_ejemplo(ahora):
    base = ahora.replace(minute=0, second=0, microsecond=0)
    manana = (base + timedelta(days=1)).replace(hour=9)
    datos = [
        ("Reunión de equipo", base + timedelta(hours=1), 1),
        ("Revisar correo", base + timedelta(hours=3), 1),
        ("Gimnasio", base + timedelta(hours=5), 1),
        ("Café con Alex", manana, 1),
        ("Entrega del proyecto", manana + timedelta(hours=4), 2),
    ]
    return [(titulo, inicio, inicio + timedelta(hours=h), False) for titulo, inicio, h in datos]


def obtener_calendario():
    """Descarga el .ics como máximo una vez cada 5 minutos. Devuelve (calendario, desactualizado)."""
    with _candado:
        ahora = time.monotonic()
        if _cache["intento"] and ahora - _cache["intento"] < CACHE_SEGUNDOS:
            if _cache["calendario"] is None:
                raise RuntimeError("Calendario no disponible")
            return _cache["calendario"], ahora - _cache["momento"] >= CACHE_SEGUNDOS
        _cache["intento"] = ahora
        try:
            respuesta = requests.get(ICAL_URL.replace("webcal://", "https://", 1), timeout=15)
            respuesta.raise_for_status()
            _cache["calendario"] = Calendar.from_ical(respuesta.content)
            _cache["momento"] = ahora
            return _cache["calendario"], False
        except Exception as error:
            # No se imprime el error completo: contendría tu URL secreta
            print(f"[calendario] Error al descargar o leer: {type(error).__name__}")
            if _cache["calendario"] is None:
                raise RuntimeError("Calendario no disponible") from None
            return _cache["calendario"], True


def a_local(valor):
    """Convierte fecha o fecha-hora a hora local con zona. Devuelve (datetime, todo_el_dia)."""
    if isinstance(valor, datetime):
        return valor.astimezone(), False
    if isinstance(valor, date):
        return datetime(valor.year, valor.month, valor.day).astimezone(), True
    raise ValueError("Fecha no válida")


def leer_eventos(calendario, ahora):
    eventos = []
    ocurrencias = recurring_ical_events.of(calendario).between(ahora, ahora + timedelta(days=90))
    for componente in ocurrencias:
        if str(componente.get("STATUS", "")).upper() == "CANCELLED":
            continue
        try:
            inicio, todo_el_dia = a_local(componente.decoded("DTSTART"))
            if "DTEND" in componente:
                fin, _ = a_local(componente.decoded("DTEND"))
            elif "DURATION" in componente:
                fin = inicio + componente.decoded("DURATION")
            else:
                fin = inicio + timedelta(days=1) if todo_el_dia else inicio
        except (KeyError, ValueError):
            continue
        titulo = str(componente.get("SUMMARY", "(Sin título)"))
        eventos.append((titulo, inicio, fin, todo_el_dia))
    return eventos


def formatear(eventos, ahora):
    hoy = ahora.date()
    futuros = sorted(
        (e for e in eventos if e[2] > ahora or e[1] >= ahora),
        key=lambda e: (e[1], e[0]),
    )
    resultado = []
    for titulo, inicio, fin, todo_el_dia in futuros[:5]:
        dia_efectivo = max(inicio.date(), hoy)
        if dia_efectivo == hoy:
            dia = "hoy"
        elif dia_efectivo == hoy + timedelta(days=1):
            dia = "mañana"
        else:
            dia = ""
        resultado.append({
            "titulo": titulo,
            "inicio": inicio.isoformat(),
            "fin": fin.isoformat(),
            "hora_inicio": inicio.strftime("%H:%M"),
            "hora_fin": fin.strftime("%H:%M"),
            "todo_el_dia": todo_el_dia,
            "dia": dia,
        })
    return resultado


# =====================================================================
#  SERVIDOR
# =====================================================================
app = Flask(__name__)


@app.before_request
def solo_red_local():
    """Rechaza equipos ajenos a la red local y órdenes lanzadas desde otras webs."""
    try:
        ip = ipaddress.ip_address(request.remote_addr)
    except ValueError:
        abort(403)
    if not (ip.is_private or ip.is_loopback):
        abort(403)
    if request.method == "POST" and request.headers.get("X-StreamDeck") != "1":
        abort(403)


@app.get("/")
def inicio():
    return render_template("index.html")


@app.get("/api/actions")
def lista_acciones():
    return jsonify([
        {"nombre": nombre, "titulo": a["titulo"], "icono": a["icono"], "color": a["color"]}
        for nombre, a in ACCIONES.items()
    ])


@app.post("/api/media/<accion>")
def multimedia(accion):
    if accion not in TECLAS:
        return jsonify(ok=False, error="Acción multimedia desconocida"), 404
    try:
        pulsar_multimedia(accion)
    except Exception as error:
        print(f"[multimedia] {error}")
        return jsonify(ok=False, error=str(error)), 500
    return jsonify(ok=True)


@app.post("/api/action/<nombre>")
def accion_personalizada(nombre):
    accion = ACCIONES.get(nombre)
    if accion is None:
        return jsonify(ok=False, error="Acción desconocida"), 404
    try:
        accion["funcion"]()
    except Exception as error:
        print(f"[acción {nombre}] {error}")
        return jsonify(ok=False, error=str(error)), 500
    return jsonify(ok=True)


@app.get("/api/calendar")
def calendario():
    ahora = datetime.now().astimezone()
    if not ICAL_URL.strip():
        return jsonify(ejemplo=True, desactualizado=False,
                       eventos=formatear(eventos_de_ejemplo(ahora), ahora))
    try:
        datos, desactualizado = obtener_calendario()
        eventos = formatear(leer_eventos(datos, ahora), ahora)
    except Exception as error:
        print(f"[calendario] {type(error).__name__}")
        return jsonify(error="No se pudo cargar el calendario", eventos=[]), 502
    return jsonify(ejemplo=False, desactualizado=desactualizado, eventos=eventos)


def ip_local():
    """IP de la interfaz que usa el PC para salir a la red (no envía datos)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


if __name__ == "__main__":
    print("\n" + "=" * 52)
    print("  STREAM DECK en marcha")
    print(f"  En la tablet abre:  http://{ip_local()}:{PUERTO}")
    print("  Para salir: Ctrl+C")
    print("=" * 52 + "\n")
    app.run(host="0.0.0.0", port=PUERTO, debug=False, threaded=True)
