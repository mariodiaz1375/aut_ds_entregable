"""
Modulo de normalizacion de respuestas recibidas desde la API.

Convierte los registros originales en filas listas para analizar y exportar.
Mantener esta transformacion separada permite adaptar la estructura de datos
sin mezclar esos cambios con la logica de descarga.
"""
from datetime import datetime

UMBRAL_STOCK_BAJO = 10  # menos de 10 unidades = alerta de reposición


def limpiar_productos(productos_crudos: list[dict]) -> list[dict]:
    """Selecciona y calcula los campos comerciales necesarios."""
    fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    filas = []

    for p in productos_crudos:
        precio = p["price"]
        descuento = p.get("discountPercentage", 0)
        filas.append({
            "id": p["id"],
            "producto": p["title"],
            "categoria": p["category"],
            "marca": p.get("brand", "Sin marca"),  # algunos productos no traen marca
            "precio": precio,
            "descuento_pct": descuento,
            "precio_final": round(precio * (1 - descuento / 100), 2),
            "stock": p["stock"],
            "alerta_stock_bajo": p["stock"] < UMBRAL_STOCK_BAJO,
            "rating": p.get("rating"),
            "fecha_descarga": fecha,
        })
    return filas