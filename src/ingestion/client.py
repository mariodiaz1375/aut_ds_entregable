import asyncio
import logging
import httpx

logger = logging.getLogger(__name__)

# Códigos HTTP que suelen ser problemas PASAJEROS: vale la pena reintentar.
# 429 = "demasiadas consultas", 5xx = el servidor tuvo un problema momentáneo.
CODIGOS_TRANSITORIOS = {429, 500, 502, 503, 504}


class DataCollector:
    """
    Administra las solicitudes a la API DummyJSON.

    Implementa el protocolo "async with": crea una sesion HTTP al iniciar
    el bloque y la libera automaticamente al terminar, incluso si aparece
    una excepcion:

        async with DataCollector(base_url="https://dummyjson.com") as collector:
            productos = await collector.obtener_categoria("laptops")
    """

    def __init__(self, base_url: str, timeout: float = 10, max_reintentos: int = 3, delay_ms: int = 0):
        self.base_url = base_url
        self.timeout = timeout                # segundos máximos de espera por respuesta
        self.max_reintentos = max_reintentos  # cuántas veces intentamos ante un error pasajero
        self.delay_ms = delay_ms              # demora artificial de DummyJSON (para simular una API lenta)
        self.client = None

    async def __aenter__(self):
        # Abrimos UNA sesión y la reutilizamos para todas las consultas
        self.client = httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout)
        logger.info(f"Sesión abierta con {self.base_url} (timeout={self.timeout}s)")
        return self

    async def __aexit__(self, *args):
        await self.client.aclose()
        logger.info("Sesión cerrada")

    async def obtener_categoria(self, categoria: str) -> list[dict]:
        """
        Recupera los productos asociados a una categoria.

        Los fallos temporales pueden desencadenar nuevos intentos. Si la
        consulta termina fallando, se registra y se devuelve una lista vacia
        para que el resto del programa pueda continuar.
        """
        url = f"/products/category/{categoria}"
        parametros = {"limit": 0}  # limit=0 -> DummyJSON devuelve todos los productos
        if self.delay_ms > 0:
            parametros["delay"] = self.delay_ms

        for intento in range(1, self.max_reintentos + 1):
            try:
                logger.info(f"Descargando '{categoria}' (intento {intento}/{self.max_reintentos})")
                respuesta = await self.client.get(url, params=parametros)
                respuesta.raise_for_status()  # si el código es 4xx o 5xx, lanza HTTPStatusError
                productos = respuesta.json()["products"]
                logger.info(f"'{categoria}': {len(productos)} productos descargados")
                return productos

            # --- ERRORES TRANSITORIOS: reintentamos ---
            except httpx.TimeoutException:
                logger.warning(f"'{categoria}': la API tardó más de {self.timeout}s (timeout)")
            except httpx.TransportError as error:  # sin internet, DNS, conexión rechazada...
                logger.warning(f"'{categoria}': problema de conexión -> {error!r}")

            except httpx.HTTPStatusError as error:
                codigo = error.response.status_code
                if codigo in CODIGOS_TRANSITORIOS:
                    logger.warning(f"'{categoria}': el servidor respondió {codigo}, reintentando")
                else:
                    # --- ERROR PERMANENTE (404, 401, 403...): reintentar no sirve ---
                    logger.error(f"'{categoria}': error permanente {codigo}. Se saltea esta categoría")
                    return []

            # Esperamos un poco antes de reintentar (1s, 2s, 4s...)
            if intento < self.max_reintentos:
                await asyncio.sleep(2 ** (intento - 1))

        logger.error(f"'{categoria}': no se pudo descargar después de {self.max_reintentos} intentos")
        return []