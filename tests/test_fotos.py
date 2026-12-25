import pytest
from PIL import Image

from app.fotos import LADO_MAX, LADO_MINIATURA, ErrorFoto, borrar_fotos, guardar_foto
from tests.utilidades import foto


def abrir(carpeta, nombre):
    return Image.open(carpeta / nombre)


def test_guarda_grande_y_miniatura_reducidas(tmp_path):
    grande, mini = guardar_foto(foto(tamano=(4000, 3000)), tmp_path, 20)
    assert abrir(tmp_path, grande).size == (LADO_MAX, 1200)
    assert max(abrir(tmp_path, mini).size) == LADO_MINIATURA
    assert abrir(tmp_path, grande).format == "JPEG"


def test_no_agranda_fotos_pequenas(tmp_path):
    grande, _ = guardar_foto(foto(tamano=(300, 200)), tmp_path, 20)
    assert abrir(tmp_path, grande).size == (300, 200)


def test_nombres_aleatorios(tmp_path):
    a, _ = guardar_foto(foto(), tmp_path, 20)
    b, _ = guardar_foto(foto(), tmp_path, 20)
    assert a != b


def test_corrige_la_orientacion_y_quita_el_exif(tmp_path):
    exif = Image.Exif()
    exif[0x0112] = 6  # orientación: girada 90°
    exif[0x010F] = "Marca del móvil"
    grande, _ = guardar_foto(foto(tamano=(800, 600), exif=exif), tmp_path, 20)
    imagen = abrir(tmp_path, grande)
    assert imagen.size == (600, 800)
    assert len(imagen.getexif()) == 0


def test_png_transparente_queda_con_fondo_blanco(tmp_path):
    grande, _ = guardar_foto(foto("PNG", modo="RGBA", color=(0, 0, 0, 0)), tmp_path, 20)
    assert abrir(tmp_path, grande).getpixel((10, 10)) == (255, 255, 255)


@pytest.mark.parametrize("formato", ["PNG", "WEBP", "HEIF"])
def test_formatos_aceptados(tmp_path, formato):
    guardar_foto(foto(formato), tmp_path, 20)


def test_rechaza_lo_que_no_es_una_foto(tmp_path):
    with pytest.raises(ErrorFoto, match="no es una foto"):
        guardar_foto(b"esto no es una imagen", tmp_path, 20)


def test_rechaza_formatos_no_admitidos(tmp_path):
    with pytest.raises(ErrorFoto, match="no admitido"):
        guardar_foto(foto("BMP"), tmp_path, 20)


def test_rechaza_fotos_demasiado_grandes(tmp_path):
    with pytest.raises(ErrorFoto, match="demasiado grande"):
        guardar_foto(b"x" * (1024 * 1024 + 1), tmp_path, 1)


def test_borrar_fotos(tmp_path):
    nombres = guardar_foto(foto(), tmp_path, 20)
    borrar_fotos(tmp_path, *nombres, None, "no-existe.jpg")
    assert list(tmp_path.iterdir()) == []
