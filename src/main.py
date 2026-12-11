
"""Coordina la descarga, comparación y exportación de productos."""

import asyncio
import logging
import os
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from dotenv import load_dotenv

from ingestion.client import FakeStoreCollector
from ingestion.parser import limpiar_productos
from ingestion.storage import guardar_csv
from utils.logger import configurar_logging

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_API_URL = "https://fakestoreapi.com"
DEFAULT_CATEGORIES = ("electronics", "jewelery", "men's clothing", "women's clothing")

logger = logging.getLogger("main")
Result = TypeVar("Result")


@dataclass(frozen=True)
class IngestionConfig:
    """Opciones necesarias para consultar Fake Store API."""

    api_url: str
    categories: tuple[str, ...]
    timeout_seconds: float
    max_retries: int
    log_level: str


def load_config() -> IngestionConfig:
    """Carga `.env` y usa Fake Store API como configuración predeterminada."""
    load_dotenv(PROJECT_ROOT / ".env")

    raw_categories = os.getenv("CATEGORIAS", ",".join(DEFAULT_CATEGORIES))
    categories = tuple(category.strip() for category in raw_categories.split(",") if category.strip())
    if not categories:
        raise ValueError("CATEGORIAS debe contener al menos una categoría")

    return IngestionConfig(
        api_url=os.getenv("API_BASE_URL", DEFAULT_API_URL).strip() or DEFAULT_API_URL,
        categories=categories,
        timeout_seconds=float(os.getenv("TIMEOUT_SEGUNDOS", "10")),
        max_retries=int(os.getenv("MAX_REINTENTOS", "3")),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
    )


async def download_sequentially(
    collector: FakeStoreCollector,
    categories: tuple[str, ...],
) -> list[list[dict]]:
    """Solicita cada categoría después de completar la anterior."""
    products_by_category = []
    for category in categories:
        products_by_category.append(await collector.obtener_categoria(category))
    return products_by_category


async def download_concurrently(
    collector: FakeStoreCollector,
    categories: tuple[str, ...],
) -> list[list[dict]]:
    """Solicita todas las categorías a la vez y conserva su orden."""
    requests = [collector.obtener_categoria(category) for category in categories]
    return await asyncio.gather(*requests)


async def measure(operation: Callable[[], Awaitable[Result]]) -> tuple[Result, float]:
    """Devuelve el resultado de una operación y su duración."""
    started_at = time.perf_counter()
    result = await operation()
    return result, time.perf_counter() - started_at


def log_comparison(
    sequential_seconds: float,
    concurrent_seconds: float,
    products_by_category: list[list[dict]],
) -> None:
    """Registra los tiempos solo si la API devolvió datos comparables."""
    if not any(products_by_category):
        logger.warning("No se descargaron productos; se omite la comparación de tiempos")
        return

    logger.info(
        "Secuencial: %.2fs | concurrente: %.2fs",
        sequential_seconds,
        concurrent_seconds,
    )
    if concurrent_seconds == 0:
        logger.info("La duración concurrente fue demasiado corta para calcular la relación de velocidad")
    elif sequential_seconds >= concurrent_seconds:
        logger.info("La descarga concurrente fue %.1fx más rápida", sequential_seconds / concurrent_seconds)
    else:
        logger.info("La descarga concurrente fue %.1fx más lenta", concurrent_seconds / sequential_seconds)


async def main() -> None:
    """Ejecuta ambas estrategias y guarda en CSV el resultado concurrente."""
    config = load_config()
    configurar_logging(PROJECT_ROOT / "logs", config.log_level)
    logger.info("Iniciando la ingesta para las categorías: %s", config.categories)

    async with FakeStoreCollector(
        base_url=config.api_url,
        timeout=config.timeout_seconds,
        max_reintentos=config.max_retries,
    ) as collector:
        _, sequential_seconds = await measure(
            lambda: download_sequentially(collector, config.categories)
        )
        products_by_category, concurrent_seconds = await measure(
            lambda: download_concurrently(collector, config.categories)
        )

    log_comparison(sequential_seconds, concurrent_seconds, products_by_category)

    rows = [
        row
        for products in products_by_category
        for row in limpiar_productos(products)
    ]
    guardar_csv(rows, PROJECT_ROOT / "data" / "productos.csv")

    completed_categories = sum(bool(products) for products in products_by_category)
    logger.info(
        "Ingesta finalizada: %d/%d categorías, %d productos",
        completed_categories,
        len(config.categories),
        len(rows),
    )


if __name__ == "__main__":
    asyncio.run(main())