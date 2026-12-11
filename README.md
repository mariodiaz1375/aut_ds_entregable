# TiendaNube Retail: Ingesta de productos

Aplicacion practica que descarga productos de Fake Store API, compara consultas secuenciales y concurrentes, y guarda los datos normalizados en un archivo CSV.

## Que hace el programa

La ingesta sigue este flujo:

1. Carga la configuracion desde `.env`, con valores predeterminados para Fake Store API.
2. Configura los registros en la terminal y en `logs/ingesta.log`.
3. Abre una sesion HTTP reutilizable con `httpx`.
4. Descarga las categorias una por una y mide el tiempo.
5. Vuelve a descargar las categorias concurrentemente con `asyncio.gather()` y mide el tiempo.
6. Compara las duraciones cuando se recibieron productos.
7. Normaliza los resultados de la descarga concurrente.
8. Guarda las filas en `data/productos.csv`.

La comparacion realiza dos consultas por categoria: primero secuencialmente y luego de forma concurrente. El CSV se genera con los resultados de la segunda descarga.

## Requisitos

- Python 3.11 o Docker con VS Code Dev Containers.
- Conexion a Internet para consultar `https://fakestoreapi.com`.

Dependencias principales:

- `httpx`: solicitudes HTTP asincronicas.
- `python-dotenv`: carga de variables desde `.env`.
- `PyYAML` e `ipykernel`: dependencias auxiliares incluidas en el entorno.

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
| `API_BASE_URL` | `https://fakestoreapi.com` | URL base de Fake Store API |
| `CATEGORIAS` | `electronics,jewelery` | Categorias separadas por comas |
| `TIMEOUT_SEGUNDOS` | `10` | Tiempo máximo de espera de cada solicitud |
| `MAX_REINTENTOS` | `3` | Cantidad máxima de intentos |
| `LOG_LEVEL` | `INFO` | Nivel de registro: DEBUG, INFO, WARNING o ERROR |

Si no se define `CATEGORIAS`, el programa usa `electronics`, `jewelery`, `men's clothing` y `women's clothing`. Los nombres deben coincidir con los de Fake Store API; se separan por comas y las categorias con espacios se codifican al construir la URL. `DELAY_MS` ya no se utiliza.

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

Este comando muestra la version de Python, confirma si se ejecuta dentro de Docker y revisa variables de integraciones externas (`OPENAI_API_KEY`, `MLFLOW_TRACKING_URI` y `DATABASE_URL`). No imprime valores secretos. Estas variables no son necesarias para ejecutar la ingesta de Fake Store API; el diagnóstico puede terminar con código de error si no están configuradas.

### Ejecutar la ingesta

```bash
python src/main.py
```

Durante la ejecucion se muestra en la terminal:

- las categorias seleccionadas;
- la apertura y cierre de la sesion HTTP;
- los resultados de cada solicitud;
- los tiempos secuencial y concurrente;
- la cantidad de categorias y productos procesados.

## Como funciona la descarga

### Secuencial

`download_sequentially()` solicita una categoria, espera su respuesta y despues pide la siguiente:

```python
for category in categories:
    await collector.obtener_categoria(category)
```

### En paralelo

`download_concurrently()` inicia una solicitud por categoria y espera todas con `asyncio.gather()`:

```python
products_by_category = await asyncio.gather(*requests)
```

Las mediciones usan `time.perf_counter()`, que resulta apropiada para comparar duraciones de operaciones cortas.

### Sesion HTTP

`FakeStoreCollector` implementa `async with`. Al entrar al bloque:

- se crea un `httpx.AsyncClient`;
- se reutiliza la sesion durante ambas mediciones;
- al salir se cierra de manera segura.

Esto evita abrir un cliente nuevo para cada solicitud y evita intentar usar una conexion ya cerrada.

## Reintentos y errores

`obtener_categoria()` consulta `/products/category/{categoria}` y espera que el cuerpo JSON sea una lista de productos. Antes de aceptar los datos, valida la respuesta HTTP y el formato de esa lista.

El codigo reintenta automaticamente ante:

- timeout;
- errores de transporte;
- respuestas HTTP temporales: `429`, `500`, `502`, `503` y `504`.

Los errores permanentes, el JSON invalido y las respuestas con formato inesperado no se reintentan. Si una categoria falla despues de los intentos configurados, se conserva como una lista vacia y el programa continua con las demas.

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
| `precio` | Precio informado por Fake Store API |
| `rating` | Calificacion numerica (`rating.rate`) |
| `fecha_descarga` | Fecha y hora local de la normalizacion |

Fake Store API no proporciona marca, descuento ni stock, por lo que esas columnas no se generan. El cliente recibe `id`, `title`, `price`, `category` y `rating`; el parser transforma `title` en `producto` y extrae `rating.rate`.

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

### Error por usar la sesion HTTP fuera de `async with`

El cliente HTTP solo permanece abierto dentro del bloque `async with FakeStoreCollector(...)`. Ejecuta ambas estrategias de descarga dentro de ese bloque.

### No se genera `data/productos.csv`

Puede ocurrir si todas las solicitudes fallaron o si no se obtuvo ninguna fila. Revisa `logs/ingesta.log` y ejecuta de nuevo con `LOG_LEVEL=DEBUG` o `INFO`.

### Error de timeout

Aumenta `TIMEOUT_SEGUNDOS` en `.env` si la API tarda mas de lo esperado. Fake Store API no ofrece el parametro de demora artificial `DELAY_MS`.
