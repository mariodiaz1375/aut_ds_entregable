import asyncio
import logging
from urllib.parse import quote

import httpx

logger = logging.getLogger(__name__)

CODIGOS_TRANSITORIOS = {429, 500, 502, 503, 504}


class FakeStoreCollector:
    """Consulta productos por categoría en Fake Store API."""

    def __init__(self, base_url: str, timeout: float = 10, max_reintentos: int = 3, delay_ms: int = 0):
        self.base_url = base_url
        self.timeout = timeout
        self.max_reintentos = max_reintentos
        self.client = None

    async def __aenter__(self):
        self.client = httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout)
        logger.info(f"Sesión abierta con {self.base_url} (timeout={self.timeout}s)")
        return self

    async def __aexit__(self, *args):
        if self.client is not None:
            await self.client.aclose()
            self.client = None
        logger.info("Sesión cerrada")

    async def obtener_categoria(self, categoria: str) -> list[dict]:
        """Descarga una categoría y devuelve la lista de productos recibida."""
        if self.client is None:
            raise RuntimeError("DataCollector debe usarse dentro de 'async with'")

        url = f"/products/category/{quote(categoria, safe='')}"

        for intento in range(1, self.max_reintentos + 1):
            try:
                logger.info(f"Descargando '{categoria}' (intento {intento}/{self.max_reintentos})")
                respuesta = await self.client.get(url)
                respuesta.raise_for_status()
                productos = respuesta.json()

                if not isinstance(productos, list) or not all(isinstance(producto, dict) for producto in productos):
                    logger.error(f"'{categoria}': la API devolvió un formato de productos inesperado")
                    return []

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
            except ValueError as error:
                logger.error(f"'{categoria}': la API devolvió JSON inválido -> {error!r}")
                return []

            if intento < self.max_reintentos:
                await asyncio.sleep(2 ** (intento - 1))

        logger.error(f"'{categoria}': no se pudo descargar después de {self.max_reintentos} intentos")
        return []