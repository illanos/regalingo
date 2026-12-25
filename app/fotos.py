"""Procesado de las fotos de los regalos.

Cada foto se guarda en dos tamaños (grande y miniatura) como JPEG, con la
orientación corregida y **sin metadatos EXIF**: las fotos del móvil pueden
llevar la ubicación GPS o el modelo del teléfono, y eso podría delatar al
dueño del regalo.
"""

import io
import uuid
from pathlib import Path

import pillow_heif
from PIL import Image, ImageOps, UnidentifiedImageError

pillow_heif.register_heif_opener()  # fotos HEIC de iPhone

LADO_MAX = 1600
LADO_MINIATURA = 400
FORMATOS_ACEPTADOS = {"JPEG", "MPO", "PNG", "WEBP", "HEIF", "GIF"}


class ErrorFoto(Exception):
    """La foto no se puede usar. El mensaje es para el usuario."""


def guardar_foto(datos: bytes, carpeta: Path, tamano_max_mb: int) -> tuple[str, str]:
    """Procesa y guarda la foto. Devuelve los nombres de fichero (grande, miniatura)."""
    if len(datos) > tamano_max_mb * 1024 * 1024:
        raise ErrorFoto(f"La foto es demasiado grande (máximo {tamano_max_mb} MB).")
    try:
        imagen = Image.open(io.BytesIO(datos))
        formato = imagen.format
        imagen = ImageOps.exif_transpose(imagen)  # gira las fotos hechas con el móvil de lado
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as e:
        raise ErrorFoto("El archivo no es una foto válida (JPEG, PNG, WebP o HEIC).") from e
    if formato not in FORMATOS_ACEPTADOS:
        raise ErrorFoto("Formato de foto no admitido: usa JPEG, PNG, WebP o HEIC.")

    imagen = _a_rgb(imagen)
    carpeta.mkdir(parents=True, exist_ok=True)
    base = uuid.uuid4().hex
    nombres = (f"{base}.jpg", f"{base}_mini.jpg")
    for nombre, lado in zip(nombres, (LADO_MAX, LADO_MINIATURA), strict=True):
        copia = imagen.copy()
        copia.thumbnail((lado, lado))
        copia.save(carpeta / nombre, "JPEG", quality=85, optimize=True)
    return nombres


def borrar_fotos(carpeta: Path, *nombres: str | None) -> None:
    for nombre in nombres:
        if nombre:
            (carpeta / nombre).unlink(missing_ok=True)


def _a_rgb(imagen: Image.Image) -> Image.Image:
    """Convierte a RGB; las zonas transparentes quedan en blanco."""
    if imagen.mode in ("RGBA", "LA", "P"):
        imagen = imagen.convert("RGBA")
        fondo = Image.new("RGB", imagen.size, "white")
        fondo.paste(imagen, mask=imagen.getchannel("A"))
        return fondo
    return imagen.convert("RGB")
