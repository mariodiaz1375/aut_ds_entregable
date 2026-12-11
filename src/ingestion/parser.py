
"""Normaliza productos de Fake Store API para guardarlos en el CSV."""

from datetime import datetime


def limpiar_productos(productos_crudos: list[dict]) -> list[dict]:
    """Selecciona los campos disponibles y aplana la calificación.

    La API entrega la calificación dentro
    de un objeto, así que se conserva únicamente su valor numérico (`rate`).
    """
    fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    filas = []

    for p in productos_crudos:
        precio = p["price"]
        rating = p.get("rating")
        if isinstance(rating, dict):
            rating = rating.get("rate")

        filas.append({
            "id": p["id"],
            "producto": p["title"],
            "categoria": p["category"],
            "precio": precio,
            "rating": rating,
            "fecha_descarga": fecha,
        })
    return filas