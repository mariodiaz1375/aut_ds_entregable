"""
Punto de entrada del proceso de ingesta para TiendaNube Retail.

El flujo toma los ajustes de .env, consulta una lista de categorías,
compara una descarga consecutiva contra otra simultánea y transforma
la respuesta antes de crear data/productos.csv.

Ejecutarlo desde la raíz del proyecto:
    python src/main.py
"""
import asyncio
import logging
import os
import time
from pathlib import Path
from dotenv import load_dotenv

from ingestion.client import DataCollector
from ingestion.parser import limpiar_productos
from ingestion.storage import guardar_csv
from utils.logger import configurar_logging

RAIZ = Path(__file__).resolve().parent.parent

logger = logging.getLogger("main")


def cargar_config() -> dict:
    """Carga los ajustes necesarios desde las variables de entorno."""
    load_dotenv(RAIZ / ".env")
    return {
        "base_url": os.getenv("API_BASE_URL", "https://dummyjson.com"),
        "categorias": os.getenv("CATEGORIAS", "smartphones,laptops").split(","),
        "timeout": float(os.getenv("TIMEOUT_SEGUNDOS", "10")),
        "max_reintentos": int(os.getenv("MAX_REINTENTOS", "3")),
        "delay_ms": int(os.getenv("DELAY_MS", "0")),
        "nivel_log": os.getenv("LOG_LEVEL", "INFO"),
    }


async def descargar_secuencial(collector: DataCollector, categorias: list[str]) -> list[list[dict]]:
    """Obtiene una categoría tras otra y devuelve cada respuesta en orden."""
    resultados = []
    for categoria in categorias:
        resultados.append(await collector.obtener_categoria(categoria))
    return resultados


async def descargar_en_paralelo(collector: DataCollector, categorias: list[str]) -> list[list[dict]]:
    """Inicia todas las consultas juntas y espera el conjunto completo."""
    tareas = [collector.obtener_categoria(categoria) for categoria in categorias]
    return await asyncio.gather(*tareas)

#funcion para medir el tiempo de descarga de las categorias
async def medir(descargar):
    inicio = time.perf_counter()
    resultado = await descargar()
    return resultado, time.perf_counter() - inicio


async def main() -> None:
    config = cargar_config()
    configurar_logging(RAIZ / "logs", config["nivel_log"])
    categorias = [c.strip() for c in config["categorias"] if c.strip()]
    logger.info(f"Inicio de la ingesta. Categorías: {categorias}")

    # 1) Descargar productos de todas las categorías, primero secuencial y después en paralelo
    async with DataCollector(
        base_url=config["base_url"],
        timeout=config["timeout"],
        max_reintentos=config["max_reintentos"],
        delay_ms=config["delay_ms"],
    ) as collector:
        _, tiempo_secuencial = await medir(
            lambda: descargar_secuencial(collector, categorias)
        )

        resultados, tiempo_paralelo = await medir(
            lambda: descargar_en_paralelo(collector, categorias)
        )

    # Comparamos tiempos solo si se descargó algo: si todo falló, la comparación no dice nada
    if any(resultados):
        logger.info(f"Tiempo secuencial: {tiempo_secuencial:.2f}s | en paralelo: {tiempo_paralelo:.2f}s")
        logger.info(f"La versión en paralelo fue {tiempo_secuencial / tiempo_paralelo:.1f} veces más rápida")
    else:
        logger.warning("No se descargó ninguna categoría: no tiene sentido comparar tiempos")

    # 3) Limpiar y guardar
    filas = []
    for productos in resultados:
        filas.extend(limpiar_productos(productos))
    guardar_csv(filas, RAIZ / "data" / "productos.csv")

    con_datos = sum(1 for productos in resultados if productos)
    logger.info(f"Fin de la ingesta: {con_datos}/{len(categorias)} categorías OK, {len(filas)} productos")


if __name__ == "__main__":
    asyncio.run(main())