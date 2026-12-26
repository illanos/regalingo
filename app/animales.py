"""Animales del ranking: en lugar de medallas, cada puesto tiene un animal, del más grande al más pequeño.

Los empatados comparten puesto (1, 1, 3…) y, por tanto, animal. Pasado el
último de la lista, todos los puestos tienen el último animal.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Animal:
    emoji: str
    nombre: str
    femenino: bool = False

    @property
    def con_articulo(self) -> str:
        """«el elefante», «la jirafa»."""
        return ("la " if self.femenino else "el ") + self.nombre.lower()


ANIMALES = [
    Animal("🐘", "Elefante"),
    Animal("🦒", "Jirafa", femenino=True),
    Animal("🦛", "Hipopótamo"),
    Animal("🦏", "Rinoceronte"),
    Animal("🐃", "Búfalo"),
    Animal("🐻", "Oso"),
    Animal("🐎", "Caballo"),
    Animal("🦁", "León"),
    Animal("🐅", "Tigre"),
    Animal("🦌", "Ciervo"),
    Animal("🐆", "Leopardo"),
    Animal("🐺", "Lobo"),
    Animal("🐐", "Cabra", femenino=True),
    Animal("🐕", "Perro"),
    Animal("🦊", "Zorro"),
    Animal("🦝", "Mapache"),
    Animal("🐈", "Gato"),
    Animal("🐇", "Conejo"),
    Animal("🦔", "Erizo"),
    Animal("🐿️", "Ardilla", femenino=True),
    Animal("🐹", "Hámster"),
    Animal("🐁", "Ratón"),
    Animal("🐌", "Caracol"),
    Animal("🐜", "Hormiga", femenino=True),
]


def animal_del_puesto(puesto: int) -> Animal:
    return ANIMALES[min(max(puesto, 1), len(ANIMALES)) - 1]
