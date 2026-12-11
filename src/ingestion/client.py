import asyncio
import logging
import httpx

logger = logging.getLogger(__name__)

CODIGOS_TRANSITORIOS = {429, 500, 502, 503, 504}


class DataCollector:

    def __init__(self, base_url: str, timeout: float = 10, max_reintentos: int = 3, delay_ms: int = 0):
        self.base_url = base_url
        self.timeout = timeout                
        self.max_reintentos = max_reintentos  
        self.delay_ms = delay_ms              
        self.client = None

    async def __aenter__(self):
        
        self.client = httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout)
        logger.info(f"Sesión abierta con {self.base_url} (timeout={self.timeout}s)")
        return self

    async def __aexit__(self, *args):
        await self.client.aclose()
        logger.info("Sesión cerrada")

    async def obtener_categoria(self, categoria: str) -> list[dict]:
        
        url = f"/products/category/{categoria}"
        parametros = {"limit": 0}  
        if self.delay_ms > 0:
            parametros["delay"] = self.delay_ms

        for intento in range(1, self.max_reintentos + 1):
            try:
                logger.info(f"Descargando '{categoria}' (intento {intento}/{self.max_reintentos})")
                respuesta = await self.client.get(url, params=parametros)
                respuesta.raise_for_status()  
                productos = respuesta.json()["products"]
                logger.info(f"'{categoria}': {len(productos)} productos descargados")
                return productos

            
            except httpx.TimeoutException:
                logger.warning(f"'{categoria}': la API tardó más de {self.timeout}s (timeout)")
            except httpx.TransportError as error:  
                logger.warning(f"'{categoria}': problema de conexión -> {error!r}")

            except httpx.HTTPStatusError as error:
                codigo = error.response.status_code
                if codigo in CODIGOS_TRANSITORIOS:
                    logger.warning(f"'{categoria}': el servidor respondió {codigo}, reintentando")
                else:
                    
                    logger.error(f"'{categoria}': error permanente {codigo}. Se saltea esta categoría")
                    return []

            if intento < self.max_reintentos:
                await asyncio.sleep(2 ** (intento - 1))

        logger.error(f"'{categoria}': no se pudo descargar después de {self.max_reintentos} intentos")
        return []