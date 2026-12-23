# StreamDeck personalizado

Un Stream Deck casero para usar una tablet/móvil como panel de control táctil de mi PC a través del Wi-Fi local.

Es un proyecto personal que he hecho para aprender y experimentar con Python, Flask y una interfaz web táctil. No es un producto terminado ni profesional.

## Características

- **Control multimedia del PC:** reproducir/pausar, canción anterior y siguiente, subir y bajar volumen, y silenciar.
- **Acciones personalizadas:** una cuadrícula de 8 botones (4×2) que abren programas, carpetas o páginas web, y un botón para bloquear el PC (pide un segundo toque para confirmar). Se editan en `server.py`.
- **Reloj y fecha** en español.
- **Próximos eventos de Google Calendar:** muestra los 5 siguientes a partir de un enlace `.ics` privado. Se actualiza cada 5 minutos. Sin enlace, enseña eventos de ejemplo.
- **Interfaz táctil** oscura, pensada para una Samsung Galaxy Tab A7 Lite en horizontal (1340×800), sin scroll.
- **Comunicación por red local:** el PC sirve la web y la tablet la abre desde el navegador.

## Tecnologías

- Python y [Flask](https://flask.palletsprojects.com/) (servidor)
- `requests`, `icalendar` y `recurring-ical-events` (lectura del calendario `.ics`)
- `pyautogui` (teclas multimedia en Windows y macOS)
- `python-dotenv` (configuración con archivo `.env`)
- HTML, CSS y JavaScript sin librerías externas, todo en un único archivo

## Requisitos previos

- **Python 3.10 o superior**. Con versiones anteriores, `pip` no encuentra las versiones de las librerías.
- PC y tablet conectados a la **misma red Wi-Fi**.
- Opcional: la dirección secreta en formato iCal de Google Calendar.

## Instalación en Windows

Abre PowerShell dentro de la carpeta del proyecto:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

(Sirve cualquier Python 3.10 o superior; cambia `3.13` por la versión que tengas.)

### Configurar el calendario (opcional)

1. En Google Calendar, desde el PC, abre ⚙️ **Configuración** y elige tu calendario en la barra izquierda.
2. En **Integrar el calendario**, copia la **Dirección secreta en formato iCal**.
3. Copia `.env.example` como `.env` y pega el enlace:

   ```powershell
   Copy-Item .env.example .env
   ```

   ```
   ICAL_URL=https://calendar.google.com/calendar/ical/...
   ```

> Ese enlace da acceso a leer tu calendario. No lo compartas ni lo subas a GitHub. El archivo `.env` ya está excluido en `.gitignore`.

##  Uso

1. Arranca el servidor:

   ```powershell
   .\.venv\Scripts\python.exe server.py
   ```

2. En la consola aparecerá una dirección como `http://192.168.x.x:5000`.
3. Escríbela en el navegador de la tablet.
4. Para pantalla completa, toca el icono de la esquina del reloj.

Si Windows pregunta por el firewall, permite el acceso solo en **redes privadas**.

## 🛠️ Personalizar los botones

Las acciones están en el diccionario `ACCIONES` de `server.py`. Cada una tiene un título, un icono, un color y la función que ejecuta. Los iconos disponibles son `globe`, `download`, `lock`, `music`, `calc`, `terminal`, `video` y `bolt`.

## Estructura

```
.
├── server.py          # Servidor Flask: API multimedia, acciones y calendario
├── templates/
│   └── index.html     # Interfaz (HTML, CSS y JavaScript)
├── requirements.txt   # Dependencias de Python
├── .env.example       # Ejemplo de configuración (copiar como .env)
├── .gitignore         # Archivos que Git ignora
└── README.md
```

## Seguridad

La app **no tiene contraseña**. Solo acepta conexiones desde direcciones de red local y exige una cabecera en las órdenes, pero cualquier dispositivo de tu Wi-Fi podría usar los botones. Úsala solo en una red de confianza.

## Estado de las pruebas

- Probado en Linux: el servidor arranca, la interfaz cabe sin scroll en 1340×800 y el calendario se lee correctamente con un archivo `.ics` de prueba.
- **No probado todavía** en un PC con Windows en cuanto a teclas multimedia y acciones, ni en la tablet real. Se prueba en cada equipo y puede haber fallos.

## Posibles mejoras

- Probar y ajustar las acciones en Windows y en la tablet.
- Un botón de ajustes para editar las acciones sin tocar el código.
- Contraseña o PIN para la interfaz.
- Mostrar la canción que suena y el volumen actual.
- Más páginas de botones.
