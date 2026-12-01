# Contador de Personas por Visión Artificial

Sistema que cuenta personas que cruzan una línea virtual frente a una cámara
(USB, HTTP o RTSP), evita contar dos veces a la misma persona mediante
re-identificación y guarda los resultados en **MySQL** (con **SQLite** como
respaldo automático). Usa Python, OpenCV, YOLOv8/Ultralytics + ByteTrack y
DeepFace.

## Contenido

1. [Descripción, objetivos y alcance](#1-descripción-objetivos-y-alcance)
2. [Requisitos de hardware y software](#2-requisitos-de-hardware-y-software)
3. [Instalación y ejecución](#3-instalación-y-ejecución) (Windows, macOS, Linux)
4. [Configuración](#4-configuración) (archivo local, cámaras, base de datos)
5. [Arquitectura y módulos](#5-arquitectura-y-módulos)
6. [Modelo de datos](#6-modelo-de-datos)
7. [Solución de problemas](#7-solución-de-problemas)
8. [Limitaciones conocidas](#8-limitaciones-conocidas)
9. [Desarrollo, pruebas y contribución](#9-desarrollo-pruebas-y-contribución)
10. [Estado de compatibilidad verificada](#10-estado-de-compatibilidad-verificada)

---

## 1. Descripción, objetivos y alcance

**Objetivo:** medir el flujo de personas en un punto de acceso (entradas,
salidas y aforo) y registrar estadísticas agregadas en una base de datos
relacional para su análisis posterior.

**Funciones:**

- Detección y seguimiento de personas con YOLOv8 + ByteTrack (modelo,
  confianza, IoU y resolución configurables).
- Conteo por cruce de línea (horizontal o vertical) con banda de histéresis y
  *cooldown* para evitar recuentos por temblor del tracker.
- Re-identificación (ReID): combina un embedding facial (DeepFace/Facenet) y un
  histograma de color de la ropa para reconocer a la misma persona cuando el
  tracker le asigna otro `track_id`.
- Atributos **aproximados**: género y edad (DeepFace), altura (geometría de la
  imagen), color de ropa y largo de cabello (heurísticas de color).
- Persistencia en MySQL/MariaDB o SQLite con el mismo esquema.
- Reconexión automática de cámaras WiFi; lectura de archivos de video para
  pruebas.
- Simulador y pruebas automatizadas que no requieren cámara ni MySQL.

**Fuera de alcance:** identificación de personas reales (no hay nombres ni
biometría persistente entre sesiones; la galería ReID vive solo en memoria),
mediciones antropométricas certificadas, varias cámaras coordinadas en un mismo
proceso y despliegue como servicio web.

---

## 2. Requisitos de hardware y software

### Hardware

| Componente | Mínimo | Recomendado |
|---|---|---|
| CPU | x86-64 o ARM64 de 4 núcleos | 6+ núcleos |
| RAM | 8 GB | 16 GB (TensorFlow + PyTorch cargan juntos) |
| Disco | ~6 GB libres (dependencias + modelos) | SSD |
| GPU | No necesaria | NVIDIA con CUDA para más FPS (requiere instalar las versiones CUDA de PyTorch/TensorFlow) |
| Cámara | Webcam USB UVC, celular con IP Webcam/DroidCam o cámara IP RTSP | 720p, buena iluminación, montada en alto |

En CPU, con `yolov8n.pt` y `imgsz=640`, se esperan unos pocos FPS a decenas de
FPS según el equipo; los análisis de DeepFace añaden pausas cuando aparece una
persona nueva. Estas cifras son orientativas: no se midieron formalmente.

### Software

- **Python 3.10, 3.11 o 3.12 (64 bits).** El entorno incluido se probó con
  Python 3.11.9 en Windows. Python 3.13 puede no tener aún binarios de
  TensorFlow/PyTorch para tu plataforma.
- Dependencias de `requirements.txt`: `ultralytics`, `torch`, `torchvision`,
  `lap`, `opencv-python`, `numpy`, `scipy`, `deepface`, `tensorflow`,
  `tf-keras`, `mysql-connector-python`.
- Opcional: MySQL 8.x / 5.7 o MariaDB 10.3+ (sin servidor, se usa SQLite).
- La primera ejecución descarga los pesos de DeepFace (~500 MB a
  `~/.deepface`) y, si cambias de modelo YOLO, sus pesos. Se necesita internet
  esa vez.

---

## 3. Instalación y ejecución

Todos los comandos se ejecutan **dentro de la carpeta del proyecto**
(`Contador de personas/`).

### Windows 10/11

```powershell
# 1) Instalar Python 3.11 o 3.12 desde https://www.python.org (marcar "Add to PATH")
# 2) Crear el entorno e instalar dependencias:
.\setup.bat
# 3) Editar config.json (se crea a partir de config.example.json)
# 4) Ejecutar:
.\iniciar.bat
# o bien:
.\.venv\Scripts\python.exe main.py
```

Si PowerShell bloquea la activación del entorno, no hace falta activarlo: usa
directamente `.\.venv\Scripts\python.exe`.

### macOS (Intel o Apple Silicon)

```bash
# Python 3.11/3.12: https://www.python.org o  brew install python@3.12
bash setup_unix.sh
bash iniciar_unix.sh
```

La primera vez, macOS pedirá permiso de **cámara** para la aplicación que
ejecuta Python (Terminal, iTerm o VS Code). Si lo denegaste: *Configuración del
Sistema → Privacidad y seguridad → Cámara*, actívalo y reinicia la terminal.

### Linux (Ubuntu/Debian y similares)

```bash
sudo apt install python3 python3-venv python3-pip libgl1 libglib2.0-0
bash setup_unix.sh
bash iniciar_unix.sh
```

- Tu usuario debe poder leer `/dev/video*`:
  `sudo usermod -aG video $USER` y cerrar/abrir sesión.
- Lista las cámaras con `v4l2-ctl --list-devices` (paquete `v4l-utils`).
- Para ver la ventana se necesita entorno gráfico (X11/Wayland). En un servidor
  sin pantalla usa `--sin-ventana`.

### Instalación manual (cualquier sistema)

```bash
python3 -m venv .venv
# Windows: .venv\Scripts\python -m pip install -r requirements.txt
# macOS/Linux:
.venv/bin/python -m pip install -r requirements.txt
cp config.example.json config.json      # Windows: copy config.example.json config.json
```

Si `pip` no encuentra `torch` o `tensorflow` para tu combinación de sistema y
Python, instala primero esos paquetes siguiendo su documentación oficial y luego
el resto de `requirements.txt`.

### Opciones de ejecución

```bash
python main.py                         # usa config.json y abre ventana
python main.py --sin-ventana           # sin ventana (detener con Ctrl+C)
python main.py --config otra.json      # otro archivo de configuración
python main.py --log-nivel DEBUG       # más detalle en consola
```

Teclas: **ESC** cierra la ventana. **Ctrl+C** detiene el programa en cualquier
modo; la cámara y la base de datos se liberan correctamente.

### Analizar videos en lugar de la cámara

```bash
python main.py --video                  # todos los videos de la carpeta ./videos
python main.py --video a.mp4 b.avi      # uno o varios archivos
python main.py --video D:/grabaciones   # todos los videos de otra carpeta
python main.py --elegir-video           # ventana para escoger los videos
```

En Windows basta con hacer doble clic en **`analizar_videos.bat`**: abre un
selector donde se pueden marcar uno o varios videos (Ctrl o Mayús + clic).

- Formatos: `.mp4 .avi .mov .mkv .wmv .m4v .webm .mpg .mpeg` (los que pueda
  leer OpenCV en tu equipo). En carpetas no se recorren subcarpetas.
- Cada video es una **sesión de conteo propia**: crea una fila nueva en
  `registro_conteo`; las personas se guardan en `personas` como con la cámara.
- Al terminar se muestra un resumen por video (entradas, salidas, personas
  únicas). **ESC** detiene el video actual y omite los siguientes.
- Los videos se procesan lo más rápido que permite el equipo, no a velocidad
  real; la línea de conteo y los demás parámetros son los de `config.json`.
- Los tiempos (`conteo.cooldown_reconteo_seg`, `reid.ttl_seg`) se miden en
  **tiempo del video** (frames ÷ FPS del archivo), no con el reloj; así 5 s
  significan 5 s de grabación aunque el análisis vaya más rápido o más lento.
  Con cámaras se usa el reloj.

**Videos de prueba.** `python generar_videos_prueba.py` crea en `videos/` tres
clips con personas reales recortadas de las fotos de ejemplo de Ultralytics,
que se deslizan cruzando la línea (no descarga nada):

| Video | Esperado | Obtenido (Windows 11, config por defecto) |
|---|---|---|
| `prueba_1_una_entrada.mp4` | 1 entrada | 1 entrada, 1 persona única |
| `prueba_2_entrada_y_salida.mp4` | 1 entrada, 1 salida | 1 entrada, 1 salida, 2 personas únicas |
| `prueba_3_grupo.mp4` | 3 entradas, 1 salida, 4 personas | 3 entradas, 1 salida, 4 personas únicas |

Son escenas artificiales: sirven para comprobar el conteo y el guardado, no la
precisión en una escena real. Para peatones reales se puede usar `vtest.avi`, el
video de ejemplo de OpenCV (`samples/data/vtest.avi` en su repositorio de GitHub),
copiándolo a `videos/`; no trae un recuento oficial, así que no sirve para medir
exactitud.

**Re-identificación (`reid`).** Antes, con un único umbral de 0.62, el programa
unía a personas distintas: en `prueba_3_grupo.mp4` dos personas compartieron
`ID_Persona`, y en `vtest.avi` un mismo ID cruzó la línea 5 veces. Medido en
`vtest.avi`, el histograma de color de la ropa da ≥ 0.62 entre personas
distintas visibles a la vez en el 15.6 % de los pares (0.8 % con ≥ 0.90). Ahora:

- quien está en pantalla en el mismo frame nunca se considera la persona nueva;
- sin rostro (solo ropa) se exige `reid.umbral_solo_cuerpo` = 0.90;
- si dos candidatos quedan a menos de `reid.margen_ambiguedad` = 0.05, se crea
  una persona nueva en lugar de elegir al azar.

Resultado en `vtest.avi`: antes 10 entradas / 3 salidas / 10 personas únicas;
con estas salvaguardas, 4 / 10 / 30, y solo un ID cruza dos veces; al medir
además el *cooldown* en tiempo del video (antes usaba el reloj y bloqueaba
cruces reales al analizar más rápido que en tiempo real), 5 / 11 / 30. El coste es el contrario: quien sale de cámara y vuelve sin que se le
vea la cara suele contarse como persona nueva (más `personas_unicas` de las
reales). Se prefirió así porque unir personas distintas también corrompe el
conteo (el *cooldown* de una persona bloquea los cruces de la otra).

Herramientas auxiliares:

```bash
python probar_mysql.py        # diagnostica la conexión MySQL
python ver_datos.py           # muestra las tablas (solo lectura)
python ver_datos.py --sqlite  # muestra el respaldo SQLite
python simular.py --headless  # simulación sin cámara ni MySQL
```

---

## 4. Configuración

### 4.1 Archivo local y credenciales

- `config.example.json` — **plantilla compartible**, sin contraseñas.
- `config.json` — **configuración local**, se crea copiando la plantilla
  (`setup.bat`/`setup_unix.sh` o el propio programa lo hacen si falta). Está en
  `.gitignore`: **no la subas ni la compartas**.
- Las claves que falten en `config.json` toman su valor por defecto.
- Un `config.json` con JSON inválido o valores fuera de rango detiene el
  programa con un mensaje que lista **todos** los problemas (antes se ignoraba
  en silencio y se usaban valores por defecto).

**Recomendado:** no guardes la contraseña en el archivo; usa variables de
entorno, que tienen prioridad sobre `config.json`:

| Variable | Equivale a |
|---|---|
| `CONTADOR_DB_PASSWORD` | `base_datos.password` |
| `CONTADOR_DB_USUARIO`, `CONTADOR_DB_HOST`, `CONTADOR_DB_PUERTO`, `CONTADOR_DB_NOMBRE` | resto de `base_datos` |
| `CONTADOR_DB_BACKEND` | `base_datos.backend` (`mysql`/`sqlite`) |
| `CONTADOR_CAMARA_URL` | `camara.url` (útil si la URL RTSP lleva clave) |
| `CONTADOR_CONFIG` | ruta de otro archivo de configuración |

```powershell
# Windows (solo la sesión actual de PowerShell)
$env:CONTADOR_DB_PASSWORD = "tu_clave"
# Windows (persistente para tu usuario; abre una terminal nueva después)
setx CONTADOR_DB_PASSWORD "tu_clave"
```

```bash
# macOS / Linux
export CONTADOR_DB_PASSWORD='tu_clave'
```

En macOS/Linux protege el archivo local con `chmod 600 config.json`. Las
contraseñas y las credenciales de URLs RTSP no se muestran en los registros.

Las rutas relativas (`sqlite_archivo`, `deteccion.modelo`, `carpeta_recortes`,
`registro.archivo`) se resuelven respecto a la **carpeta del proyecto**, no a la
carpeta desde la que se lanza el programa.

### 4.2 Cámaras

```json
"camara": {
  "tipo": "usb",          // "usb" | "http" | "rtsp" | "archivo"
  "fuente": 0,            // índice de la webcam (solo "usb")
  "backend": "auto",      // "auto" | "dshow" | "msmf" | "v4l2" | "avfoundation" | "any"
  "url": "",              // "http"/"rtsp"
  "archivo": "",          // "archivo": ruta del video
  "ancho": 1280, "alto": 720, "fps": 0,
  "reconectar": true, "reintentos_max": 0, "espera_reconexion_seg": 3.0,
  "timeout_apertura_seg": 10.0,
  "nombre": "camara_principal"
}
```

| Tipo | Uso | Ejemplo de `url` |
|---|---|---|
| `usb` | Webcam local. Si el índice no responde, se prueban 0–5. | — |
| `http` | Celular con *IP Webcam* / *DroidCam* en la misma red WiFi | `http://192.168.1.50:8080/video` |
| `rtsp` | Cámara IP | `rtsp://usuario:clave@192.168.1.50:554/stream1` |
| `archivo` | Video para pruebas (no se reconecta al terminar) | — |

**Backends USB con `"auto"`:**

| Sistema | Orden de prueba |
|---|---|
| Windows | DirectShow → Media Foundation → autodetección |
| macOS | AVFoundation → autodetección |
| Linux | V4L2 → autodetección |

Si una webcam abre pero da imagen negra o tarda mucho en Windows, prueba
`"backend": "msmf"` (o `"dshow"`). `ancho`/`alto`/`fps` son peticiones: el
driver puede ignorarlas. Las cámaras HTTP/RTSP usan FFmpeg (incluido en
`opencv-python`) y no dependen del backend USB.

### 4.3 Base de datos

```json
"base_datos": {
  "backend": "mysql", "host": "127.0.0.1", "puerto": 3306,
  "usuario": "root", "password": "", "nombre_bd": "practica",
  "timeout_conexion_seg": 5,
  "sqlite_archivo": "personas.db",
  "id_entidad": 1, "nombre_entidad": "Camara Contador"
}
```

- **MySQL**: al iniciar, crea la base `nombre_bd` y las tablas **solo si no
  existen** (`CREATE ... IF NOT EXISTS`). No altera, borra ni migra datos
  existentes. También puedes crear el esquema a mano:
  `mysql -u root -p < esquema_mysql.sql`.
- **Respaldo SQLite**: si MySQL no responde al iniciar (servidor apagado,
  credenciales incorrectas, falta el conector), el programa **lo avisa en el
  registro** y escribe en `sqlite_archivo`. Los datos de SQLite **no se copian
  después a MySQL** automáticamente.
- Si MySQL se cae durante la ejecución, cada operación intenta reconectar; si
  no lo consigue, se registra el error y la captura continúa (los eventos de
  ese momento no se guardan).
- `configurar_mysql_admin.bat` (solo Windows, como administrador) restablece la
  contraseña de `root@localhost` pidiéndola de forma oculta y crea `practica`.
  Detiene temporalmente el servicio MySQL: úsalo solo si olvidaste la clave.
  Para otras versiones de MySQL, define antes `MYSQL_BIN`, `MYSQL_INI` y
  `MYSQL_SERVICIO`.

### 4.4 Detección, conteo, ReID, altura y registro

| Sección | Claves principales |
|---|---|
| `deteccion` | `modelo` (`yolov8n.pt` rápido; `yolov8s/m.pt` más preciso), `confianza_min`, `iou`, `imgsz` |
| `conteo` | `orientacion_linea`, `posicion_relativa` (0–1), `margen_error` (px de histéresis), `cooldown_reconteo_seg` |
| `analisis` | `habilitar_genero`, `habilitar_edad`, `habilitar_altura`, `solo_cuerpo_completo` |
| `reid` | `habilitar`, `umbral_similitud` (con rostro), `umbral_solo_cuerpo` (solo ropa), `margen_ambiguedad` (más alto = más estricto), `ttl_seg`, `max_galeria`, `peso_rostro`, `peso_cuerpo` |
| `altura` | `metodo` = `referencia` (proporción con una persona de altura conocida) o `triangulacion` (FOV, altura e inclinación de la cámara) |
| `interfaz` | `mostrar_ventana`, `guardar_recortes` (guarda una imagen por persona nueva en `carpeta_recortes`) |
| `registro` | `nivel` (`DEBUG`/`INFO`/`WARNING`/`ERROR`), `archivo` (vacío = solo consola) |

**Sentido del conteo:** con línea horizontal, cruzar de arriba hacia abajo es
*Entrada* y de abajo hacia arriba es *Salida*; con línea vertical, de izquierda
a derecha es *Entrada*. Coloca la cámara de modo que eso coincida con tu
acceso.

> **Privacidad:** `guardar_recortes` almacena imágenes de personas. Actívalo
> solo con base legal o consentimiento y protege esa carpeta.

---

## 5. Arquitectura y módulos

```
 cámara (USB/HTTP/RTSP/archivo)
        │  camara.FuenteVideo  (reconexión, backends por SO)
        ▼
 YOLOv8 + ByteTrack  ──► cajas + track_id
        │
        ├─► reid.GaleriaReID  (rostro DeepFace + histograma de ropa) ──► ID_Persona
        ├─► analisis / altura / apariencia  (atributos aproximados, una vez por track)
        ├─► conteo.ContadorLineas  (cruce de línea con histéresis y cooldown)
        ▼
 database.BaseDatos  ──► MySQL  (o SQLite de respaldo)
```

| Archivo | Responsabilidad |
|---|---|
| `main.py` | Punto de entrada: argumentos, bucle por frame, dibujo en pantalla, cierre ordenado de recursos. |
| `config.py` | Carga, fusión con valores por defecto, variables de entorno, validación, rutas portables y logging. |
| `camara.py` | Fuente de video con reconexión; backends USB por sistema; timeouts HTTP/RTSP; credenciales ocultas en logs. |
| `conteo.py` | Lógica pura de cruce de línea. |
| `reid.py` | Galería de identidades por similitud coseno y extracción de rasgos. |
| `analisis.py` | Género/edad con DeepFace (carga única con diagnóstico) y detección de cuerpo completo. |
| `altura.py` | Estimación de altura por referencia o triangulación monocular (geometría pura). |
| `apariencia.py` | Color dominante de la ropa y largo de cabello aproximado. |
| `database.py` | Conexión MySQL/SQLite, creación de esquema, consultas parametrizadas, transacciones. |
| `gender.py` | Compatibilidad con código antiguo (`detectar_genero`). |
| `probar_mysql.py` | Diagnóstico de conexión MySQL. |
| `ver_datos.py` | Visor de tablas (solo lectura). |
| `simular.py` | Simulación de extremo a extremo sin hardware. |
| `generar_informe.py` | Genera el informe académico (requiere `requirements-dev.txt`). |
| `esquema_mysql.sql` | Script DDL del esquema. |
| `tests/` | Pruebas automatizadas (`unittest`). |
| `docs/` | Documentación académica (artículo, informes, modelos, resultados). |
| `videos/` | Carpeta por defecto para los videos a analizar (`--video` sin rutas). |
| `analizar_videos.bat` | Abre un selector de videos y los analiza (Windows). |
| `generar_videos_prueba.py` | Crea en `videos/` tres videos de prueba con personas. |
| `_chk_mysql.py`, `_inspeccion.py` | Scripts de inspección puntual de versiones previas; leen `config.json` directamente y no respetan las variables de entorno. |

La carpeta `docs/` reúne la documentación académica del proyecto: el artículo
MDPI (`.docx` y `.pdf`), los informes, el modelo físico (`.sql`) y relacional
(`.pdf`), los resultados de pruebas (`.xlsx`, `.json`) y un volcado de la base
`practica` (`practica_dump.sql`). La antigua carpeta hermana
`Contador de personas Mejorado/` (una variante anterior del programa) se retiró;
sus documentos son los que ahora están en `docs/`.

---

## 6. Modelo de datos

```
entidad (1) ────< registro_conteo (N)          personas (independiente)
```

**`entidad`** — punto de conteo (cámara/ubicación).

| Columna | Tipo | Notas |
|---|---|---|
| `ID_Entidad` | INT PK | Se crea automáticamente la configurada en `id_entidad`. |
| `Nombre` | VARCHAR(150) NOT NULL | |
| `Descripcion` | VARCHAR(255) | |
| `Contacto` | VARCHAR(150) | |
| `ID_Tipo_Entidad` | INT | Sin uso en la aplicación. |

**`registro_conteo`** — una fila por **sesión** (cada ejecución de `main.py`).

| Columna | Tipo | Notas |
|---|---|---|
| `ID_Registro` | INT PK | MAX+1 al iniciar. |
| `ID_Entidad` | INT FK → `entidad` | |
| `Fecha`, `Hora` | DATE, TIME | Inicio de la sesión (texto ISO en SQLite). |
| `Conteo_Hombres`, `Conteo_Mujeres` | INT | Se incrementan en cada **entrada**. |
| `Conteo_Total` | INT generado (solo MySQL) | `Conteo_Hombres + Conteo_Mujeres`. |

**`personas`** — una fila por identidad re-identificada.

| Columna | Tipo | Notas |
|---|---|---|
| `ID_Persona` | INT PK | MAX+1; coincide con el id mostrado en pantalla (`P<id>`). |
| `Genero_Aproximado` | VARCHAR(50) | `Hombre`/`Mujer`/`Desconocido`. |
| `Edad_Aproximada` | INT | Años estimados. |
| `Color_Aproximado` | VARCHAR(100) | Color de la ropa (torso). |
| `Corte_Cabello` | VARCHAR(100) | `Corto`/`Medio`/`Largo` o NULL. |
| `Altura_Aproximada` | DECIMAL(5,2) | cm, acotada a 80–230. |

Consideraciones del esquema (heredado de la base `practica`, no se modificó):

- Las **salidas** y las entradas de género `Desconocido` no se persisten; solo
  se ven en pantalla y en el registro del programa.
- No hay tabla de eventos con marca de tiempo por cruce; las estadísticas son
  agregadas por sesión.
- Los ids MAX+1 son seguros con **un único proceso** escribiendo a la vez. Para
  varias cámaras simultáneas sobre la misma BD habría que migrar a
  `AUTO_INCREMENT` (cambio de esquema no realizado).
- En SQLite, las tablas nuevas declaran la FK de `registro_conteo`; archivos
  `.db` creados por versiones anteriores se usan tal cual, sin migrarse.

---

## 7. Solución de problemas

| Síntoma | Causa probable / solución |
|---|---|
| `No se encontró ninguna webcam USB` | Otra app usa la cámara; permisos de cámara (ver §3); índice incorrecto (prueba `fuente` 1, 2…); en Windows prueba `"backend": "msmf"`; en Linux revisa el grupo `video`. |
| La webcam abre pero la imagen es negra | Cambia `backend`; baja `ancho`/`alto`; en portátiles, revisa el obturador físico. |
| Stream HTTP/RTSP no abre | El PC y la cámara deben estar en la misma red; prueba la URL en VLC; revisa firewall; sube `timeout_apertura_seg`. |
| `No se puede mostrar la ventana` | Sistema sin entorno gráfico u `opencv-python-headless` instalado. Usa `--sin-ventana`. |
| `DeepFace no está disponible ... tf-keras` | `pip install -r requirements.txt` (instala `tf-keras` de la misma versión que `tensorflow`). Sin DeepFace, género/edad quedan en `Desconocido` y la ReID usa solo la ropa. |
| `No se pudo conectar a MySQL (... 1045 Access denied)` | Contraseña/usuario incorrectos: revisa `config.json` o `CONTADOR_DB_PASSWORD`; ejecuta `python probar_mysql.py`. Mientras tanto los datos van a SQLite. |
| `... 2003 Can't connect` | Servidor MySQL apagado: `services.msc` (Windows), `sudo systemctl start mysql` (Linux), `brew services start mysql` (macOS). |
| Error de collation `utf8mb4_0900_ai_ci` | Ocurría en MariaDB/MySQL 5.7 con versiones anteriores; ahora se usa `utf8mb4_unicode_ci`. |
| `Configuración inválida: ...` | El mensaje indica cada clave a corregir en `config.json`. |
| Muy pocos FPS | Usa `yolov8n.pt`, baja `imgsz` a 480, desactiva `habilitar_edad`/`habilitar_genero` o `reid.habilitar`. |
| Cuenta de más | Aumenta `margen_error` y `cooldown_reconteo_seg`; si una misma persona se cuenta como varias, baja `umbral_solo_cuerpo` (p. ej. 0.85). Si se cuenta de menos, súbelo. |
| Cuenta de menos | Baja `confianza_min`; mejora la iluminación; coloca la línea donde las personas se vean completas. |
| `pip` no instala torch/tensorflow | Versión de Python no soportada (usa 3.10–3.12, 64 bits) o arquitectura sin binarios; instala esos paquetes según su documentación oficial. |

---

## 8. Limitaciones conocidas

- **Edad y género** son estimaciones de un modelo facial (DeepFace) aplicadas al
  recorte de la persona. Con rostro pequeño, de perfil, ocluido o con poca luz,
  el resultado puede ser **arbitrario** (en una prueba con una imagen gris sin
  rostro devolvió igualmente un género y una edad). El modelo puede tener
  sesgos por edad, etnia o expresión de género y clasifica solo en dos
  categorías. **No usar para decisiones sobre personas.**
- **Altura**: depende por completo de la calibración (`altura` en config).
  Errores de ±10 cm o más son esperables; con postura, perspectiva o recortes
  parciales puede ser mayor. Valores fuera de 80–230 cm se descartan.
- **Re-identificación**: no es identificación biométrica. La galería vive en
  memoria y se pierde al cerrar el programa, por lo que la misma persona en dos
  sesiones obtiene `ID_Persona` distintos. Personas con ropa similar y sin
  rostro visible pueden confundirse (falsos positivos), y cambios de luz o de
  ropa pueden generar identidades duplicadas (falsos negativos).
- **Color de ropa y corte de cabello** son heurísticas de color, no
  clasificadores entrenados.
- **Conteo**: oclusiones en grupos densos, personas que cruzan en el borde del
  encuadre o cámaras con ángulo bajo reducen la precisión. No se ha medido la
  exactitud con video real en este repositorio; los videos sintéticos usados
  hasta ahora (figuras geométricas) no los reconoce YOLO como personas.
- **Privacidad**: el sistema procesa imágenes de personas y, opcionalmente,
  guarda recortes. Infórmate sobre la normativa de protección de datos aplicable
  (en Colombia, Ley 1581 de 2012) antes de usarlo en espacios reales.

---

## 9. Desarrollo, pruebas y contribución

### Entorno de desarrollo

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt     # Windows: .venv\Scripts\python
```

### Ejecutar pruebas

```bash
python -m unittest discover -s tests -v
```

- `tests/test_simulado.py`: conteo, ReID, altura, SQLite y pipeline simulado.
- `tests/test_mejoras.py`: validación de configuración, variables de entorno,
  rutas, backends de cámara (sin hardware), lectura de video, colisión de ids
  en ReID, transacciones y respaldo SQLite.
- No requieren cámara, MySQL ni modelos (los tests no cargan YOLO ni DeepFace).
- Análisis estático: `python -m pyflakes *.py tests`.

En VS Code hay configuraciones de ejecución para la app, el simulador y las
pruebas (`.vscode/launch.json`); selecciona el intérprete de `.venv`.

### Pautas de contribución

1. Mantén la lógica pura (`conteo`, `reid.GaleriaReID`, `altura`) libre de
   dependencias de video para que siga siendo comprobable sin hardware.
2. Toda consulta con datos debe usar parámetros (`%s`/`?`); nunca formatees
   valores del usuario dentro del SQL.
3. No cambies el esquema de la BD sin un script de migración y sin documentarlo
   en §6; las tablas existentes no deben alterarse automáticamente.
4. Usa `logging` (`log = logging.getLogger("modulo")`) en lugar de `print` en
   los módulos de la aplicación.
5. Nuevas opciones: añádelas a `CONFIG_POR_DEFECTO` y `validar_config`
   (`config.py`), a `config.example.json` y a esta documentación.
6. No subas `config.json`, bases `.db`, recortes ni entornos virtuales (ver
   `.gitignore`).
7. Añade o actualiza pruebas y ejecútalas antes de entregar cambios.

---

## 10. Estado de compatibilidad verificada

| Plataforma | Estado |
|---|---|
| Windows 11, Python 3.11.9 | Pruebas automatizadas (41) superadas; `simular.py`, `ver_datos.py` y `main.py --video <carpeta> --sin-ventana` (los tres videos de prueba y `vtest.avi`, una sesión cada uno) ejecutados de extremo a extremo con SQLite; DeepFace carga y analiza una imagen. Con MySQL 8.0 local, `probar_mysql.py` conecta y una webcam USB abre con DirectShow y registra una persona. **No** se verificó todavía un cruce de línea real ante la webcam, el selector `--elegir-video` (requiere interacción) ni una cámara HTTP/RTSP real. |
| macOS | **No verificado.** El código usa AVFoundation y rutas portables; los scripts `.sh` se revisaron sintácticamente. |
| Linux | **No verificado.** El código usa V4L2 y rutas portables; los scripts `.sh` se revisaron sintácticamente. |
| MySQL | La conexión se probó contra un servidor local, que rechazó las credenciales configuradas (error 1045); la ruta de respaldo a SQLite sí se verificó. La creación de tablas en MySQL/MariaDB no se ejecutó en esta revisión. |
