# TiendaNube Retail: Ingesta de productos

Aplicacion practica que descarga productos de la API publica DummyJSON, compara dos formas de realizarlas consultas y guarda los resultados procesados en un archivo CSV.

## Que hace el programa

La ingesta sigue este flujo:

1. Carga la configuracion desde el archivo `.env`.
2. Configura los registros en la terminal y en `logs/ingesta.log`.
3. Abre una sesion HTTP reutilizable con `httpx`.
4. Descarga las categorias una por una y mide el tiempo.
5. Descarga todas las categorias en paralelo con `asyncio.gather()` y mide el tiempo.
6. Compara ambas estrategias.
7. Convierte los datos recibidos a filas comerciales.
8. Guarda el resultado en `data/productos.csv`.

La descarga secuencial es mas facil de seguir y sirve como referencia. La descarga en paralelo aprovecha las operaciones asincronicas y normalmente requiere menos tiempo.

## Requisitos

- Python 3.11 o Docker con VS Code Dev Containers.
- Conexion a Internet para consultar `https://dummyjson.com`.

Dependencias principales:

- `httpx`: solicitudes HTTP asincronicas.
- `python-dotenv`: carga de variables desde `.env`.
- `PyYAML`: procesamiento de configuracion YAML.
- `ipykernel`: soporte para notebooks.

## Estructura del proyecto

```text
entregable1/
├── .devcontainer/       Configuracion del Dev Container
├── config/
│   └── settings.yaml    Configuracion general del proyecto
├── data/
│   └── productos.csv    Resultado generado por la ingesta
├── logs/
│   └── ingesta.log      Registros de ejecucion
├── src/
│   ├── main.py          Orquesta el proceso completo
│   ├── check_env.py     Verifica el entorno y las variables
│   ├── ingestion/
│   │   ├── client.py    Comunica con la API y administra reintentos
│   │   ├── parser.py    Limpia y transforma los productos
│   │   └── storage.py   Exporta los datos a CSV
│   └── utils/
│       └── logger.py    Configura los logs
├── .env.example         Ejemplo de configuracion
├── Dockerfile           Imagen de desarrollo
└── requirements.txt     Dependencias de Python
```

## Configuracion

Copia el archivo de ejemplo para crear tu configuracion local:

```bash
cp .env.example .env
```

El archivo `.env` no debe subirse al repositorio. `.gitignore` lo excluye automaticamente.

Variables disponibles:

| Variable | Ejemplo | Funcion |
|---|---|---|
| `API_BASE_URL` | `https://dummyjson.com` | URL base de la API |
| `CATEGORIAS` | `smartphones,laptops,tablets` | Categorias separadas por comas |
| `TIMEOUT_SEGUNDOS` | `10` | Tiempo máximo de espera de cada solicitud |
| `MAX_REINTENTOS` | `3` | Cantidad máxima de intentos |
| `DELAY_MS` | `1000` | Demora simulada que agrega la API a la respuesta |
| `LOG_LEVEL` | `INFO` | Nivel de registro: DEBUG, INFO, WARNING o ERROR |

La configuracion tambien puede omitirse porque el programa contiene valores predeterminados. Por ejemplo, si no se define `CATEGORIAS`, usa `smartphones,laptops`.

## Instalacion

### Usando el entorno actual o Python

Desde la raiz del proyecto:

```bash
python -m pip install -r requirements.txt
cp .env.example .env
```

### Usando VS Code Dev Containers

1. Abre la carpeta del proyecto en VS Code.
2. Ejecuta `Dev Containers: Reopen in Container` desde la paleta de comandos.
3. VS Code construira la imagen definida en `Dockerfile`.
4. Ejecuta los comandos desde la terminal integrada del contenedor.

## Uso

### Verificar el entorno

```bash
python src/check_env.py
```

Este comando muestra la version de Python, confirma si se ejecuta dentro de Docker y verifica las variables requeridas. No imprime valores secretos.

### Ejecutar la ingesta

```bash
python src/main.py
```

Durante la ejecucion se muestra en la terminal:

- las categorias seleccionadas;
- la apertura y cierre de la sesion HTTP;
- los resultados de cada solicitud;
- el tiempo secuencial;
- el tiempo paralelo;
- la cantidad de categorias y productos procesados.

## Como funciona la descarga

### Secuencial

`descargar_secuencial()` solicita una categoria, espera su respuesta y recien despues pide la siguiente:

```python
for categoria in categorias:
    await collector.obtener_categoria(categoria)
```

### En paralelo

`descargar_en_paralelo()` crea una tarea por categoria y ejecuta todas simultaneamente con `asyncio.gather()`:

```python
resultados = await asyncio.gather(*tareas)
```

Las mediciones usan `time.perf_counter()`, que resulta apropiada para comparar duraciones de operaciones cortas.

### Sesion HTTP

`DataCollector` implementa `async with`. Al entrar al bloque:

- se crea un `httpx.AsyncClient`;
- se reutiliza la sesion durante ambas mediciones;
- al salir se cierra de manera segura.

Esto evita abrir un cliente nuevo para cada solicitud y evita intentar usar una conexion ya cerrada.

## Reintentos y errores

Antes de aceptar un resultado, `obtener_categoria()` valida la respuesta HTTP.

El codigo reintenta automaticamente ante:

- timeout;
- errores de transporte;
- respuestas HTTP temporales: `429`, `500`, `502`, `503` y `504`.

Los errores permanentes no se reintentan. Si una categoria falla despues de todos los intentos, se conserva como una lista vacia y el programa continúa con las demas.

## Datos generados

El archivo generado es:

```text
data/productos.csv
```

La carpeta `data/` se conserva en Git mediante `.gitkeep`, pero los contenidos locales como `productos.csv` se ignoran.

Las columnas del CSV son:

| Columna | Contenido |
|---|---|
| `id` | Identificador del producto |
| `producto` | Nombre del producto |
| `categoria` | Categoria original |
| `marca` | Marca; usa `Sin marca` si falta |
| `precio` | Precio original |
| `descuento_pct` | Porcentaje de descuento |
| `precio_final` | Precio con descuento aplicado |
| `stock` | Cantidad disponible |
| `alerta_stock_bajo` | `true` si el stock es menor que 10 |
| `rating` | Calificacion del producto |
| `fecha_descarga` | Fecha y hora de la transformacion |

## Registros

La configuracion de logging se realiza una sola vez al iniciar `main.py`.

Los mensajes se envian simultaneamente a:

- la terminal;
- `logs/ingesta.log`.

La carpeta `logs/` se ignora en Git para evitar subir registros locales.

## Uso con Docker

Construir la imagen:

```bash
docker build -t ingesta-retail .
```

Ejecutar la comprobacion de entorno:

```bash
docker run --rm ingesta-retail
```

El `Dockerfile` configura Python 3.11 y ejecuta `src/check_env.py` como comando predeterminado. Para ejecutar la ingesta dentro de un contenedor creado manualmente:

```bash
docker run --rm -v "$PWD/.env:/app/.env:ro" ingesta-retail python src/main.py
```

## Compilar los archivos para comprobar sintaxis

```bash
python -m compileall -q src
```

Este comando verifica que los archivos Python puedan analizarse sin errores de sintaxis.

## Problemas frecuentes

### `RuntimeError: Cannot send a request, as the client has been closed`

Indica que se intento usar `AsyncClient` despues de haber salido de `async with`. La descarga secuencial y la paralela deben ejecutarse dentro del mismo bloque que mantiene abierta la sesion.

### No se genera `data/productos.csv`

Puede ocurrir si todas las solicitudes fallaron o si no se obtuvo ninguna fila. Revisa `logs/ingesta.log` y ejecuta de nuevo con `LOG_LEVEL=DEBUG` o `INFO`.

### Error de timeout

Aumenta `TIMEOUT_SEGUNDOS` en `.env` o reduce `DELAY_MS` para disminuir la demora simulada de la API.
