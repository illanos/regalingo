"""Utilidades para los tests: fotos de prueba generadas al vuelo."""

import io

from PIL import Image


def foto(formato="JPEG", tamano=(800, 600), color="red", modo="RGB", exif=None) -> bytes:
    imagen = Image.new(modo, tamano, color)
    datos = io.BytesIO()
    opciones = {"exif": exif} if exif is not None else {}
    imagen.save(datos, format=formato, **opciones)
    return datos.getvalue()
