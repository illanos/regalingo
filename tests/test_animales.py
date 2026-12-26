"""Animales del ranking."""

from app.animales import ANIMALES, animal_del_puesto


def test_del_mas_grande_al_mas_pequeno():
    assert animal_del_puesto(1).nombre == "Elefante"
    assert animal_del_puesto(2).con_articulo == "la jirafa"
    assert animal_del_puesto(len(ANIMALES)).nombre == "Hormiga"


def test_pasado_el_ultimo_se_repite_el_ultimo():
    assert animal_del_puesto(100) == ANIMALES[-1]
    assert animal_del_puesto(0) == ANIMALES[0]


def test_no_se_repite_ningun_animal():
    assert len({a.emoji for a in ANIMALES}) == len(ANIMALES)
