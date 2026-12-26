"""Lógica de la partida: crear regalingos y pasar de una fase a otra.

Aquí no hay nada de web (ni peticiones ni plantillas), para poder probarlo
y reutilizarlo fácilmente.
"""

import random
import secrets
from collections import Counter
from dataclasses import dataclass, field

from sqlmodel import Session, func, select

from app.modelos import Estado, Jugador, Regalingo, Regalo, SubidoPor, Voto

MIN_JUGADORES = 3

# Sin letras ni números que se confundan al leerlos o dictarlos (0/O, 1/I/L).
ALFABETO_CODIGO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
LARGO_CODIGO = 6

NOMBRES_ESTADO = {
    Estado.INSCRIPCION: "Inscripción",
    Estado.VOTACION: "Votación",
    Estado.REVELACION: "Revelación",
    Estado.PREMIOS: "Premios",
    Estado.FINALIZADO: "Finalizado",
}

SIGUIENTE_ESTADO = {
    Estado.INSCRIPCION: Estado.VOTACION,
    Estado.VOTACION: Estado.REVELACION,
    Estado.REVELACION: Estado.PREMIOS,
    Estado.PREMIOS: Estado.FINALIZADO,
}


class ErrorPartida(Exception):
    """Una acción que las reglas del juego no permiten. El mensaje es para el usuario."""


def generar_codigo() -> str:
    return "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(LARGO_CODIGO))


def crear_regalingo(sesion: Session, nombre: str, n_premios: int = 0) -> Regalingo:
    nombre = nombre.strip()
    if not nombre:
        raise ErrorPartida("Ponle un nombre al regalingo.")
    if n_premios < 0:
        raise ErrorPartida("El número de premios no puede ser negativo.")
    while True:
        codigo = generar_codigo()
        if not sesion.exec(select(Regalingo).where(Regalingo.codigo == codigo)).first():
            break
    regalingo = Regalingo(
        nombre=nombre, codigo=codigo, admin_token=secrets.token_urlsafe(16), n_premios=n_premios
    )
    sesion.add(regalingo)
    sesion.commit()
    sesion.refresh(regalingo)
    return regalingo


def buscar_por_codigo(sesion: Session, codigo: str) -> Regalingo | None:
    codigo = codigo.strip().upper()
    return sesion.exec(select(Regalingo).where(Regalingo.codigo == codigo)).first()


def jugadores(sesion: Session, regalingo: Regalingo) -> list[Jugador]:
    consulta = select(Jugador).where(Jugador.regalingo_id == regalingo.id).order_by(Jugador.unido_en)
    return list(sesion.exec(consulta))


def regalos(sesion: Session, regalingo: Regalingo) -> list[Regalo]:
    consulta = (
        select(Regalo)
        .where(Regalo.regalingo_id == regalingo.id)
        .order_by(Regalo.numero, Regalo.creado_en)
    )
    return list(sesion.exec(consulta))


def contar(sesion: Session, modelo, regalingo: Regalingo) -> int:
    consulta = select(func.count()).select_from(modelo).where(modelo.regalingo_id == regalingo.id)
    return sesion.exec(consulta).one()


def votos_que_faltan(sesion: Session, regalingo: Regalingo) -> dict[int, int]:
    """Cuántos votos le faltan a cada jugador (id del jugador → votos que faltan).

    Cada jugador tiene que votar (o marcar "Es el mío") todos los regalos,
    salvo el que añadió él mismo, que no le sale para votar.
    """
    lista_regalos = regalos(sesion, regalingo)
    anadio_el_suyo = {
        g.propietario_id for g in lista_regalos if g.subido_por == SubidoPor.JUGADOR
    }
    votos = Counter(
        sesion.exec(select(Voto.votante_id).where(Voto.regalingo_id == regalingo.id)).all()
    )
    faltan = {}
    for jugador in jugadores(sesion, regalingo):
        esperados = len(lista_regalos) - (1 if jugador.id in anadio_el_suyo else 0)
        faltan[jugador.id] = max(esperados - votos[jugador.id], 0)
    return faltan


@dataclass
class PasoSiguiente:
    """Qué hace falta para pasar a la siguiente fase."""

    destino: Estado | None
    bloqueos: list[str] = field(default_factory=list)  # impiden pasar
    avisos: list[str] = field(default_factory=list)  # se puede pasar, pero confirmando

    @property
    def posible(self) -> bool:
        return self.destino is not None and not self.bloqueos


def paso_siguiente(sesion: Session, regalingo: Regalingo) -> PasoSiguiente:
    paso = PasoSiguiente(destino=SIGUIENTE_ESTADO.get(regalingo.estado))

    if regalingo.estado == Estado.INSCRIPCION:
        n_jugadores = contar(sesion, Jugador, regalingo)
        n_regalos = contar(sesion, Regalo, regalingo)
        if n_jugadores < MIN_JUGADORES:
            paso.bloqueos.append(f"Hacen falta al menos {MIN_JUGADORES} jugadores.")
        if n_regalos != n_jugadores:
            paso.bloqueos.append(
                f"Hay {n_jugadores} jugadores y {n_regalos} regalos: tiene que haber los mismos."
            )

    elif regalingo.estado == Estado.VOTACION:
        faltan = votos_que_faltan(sesion, regalingo)
        sin_terminar = sum(1 for n in faltan.values() if n)
        if sin_terminar:
            paso.avisos.append(
                f"{sin_terminar} jugadores no han terminado de votar "
                f"({sum(faltan.values())} votos sin hacer). Los votos que falten contarán como fallo."
            )

    elif regalingo.estado == Estado.REVELACION:
        lista_regalos = regalos(sesion, regalingo)
        sin_revelar = sum(1 for g in lista_regalos if not g.revelado)
        sin_dueno = sum(1 for g in lista_regalos if g.propietario_id is None)
        if sin_revelar:
            paso.bloqueos.append(f"Quedan {sin_revelar} regalos por revelar.")
        if sin_dueno:
            paso.bloqueos.append(f"Quedan {sin_dueno} regalos sin dueño.")

    elif regalingo.estado == Estado.PREMIOS:
        from app.revelacion import podio
        from app.trofeos import ceremonia

        if not podio(sesion, regalingo).completo:
            paso.avisos.append("Aún no se ha mostrado todo el podio.")
        trofeos = ceremonia(sesion, regalingo)
        if not trofeos.completa:
            faltan = len(trofeos.entregas) - trofeos.reveladas
            paso.avisos.append(
                "Queda 1 trofeo por entregar." if faltan == 1 else f"Quedan {faltan} trofeos por entregar."
            )
        from app.tombola import tombola

        bolsa = tombola(sesion, regalingo)
        if bolsa and not bolsa.completa:
            faltan = len(bolsa.turnos) - bolsa.recogidos
            paso.avisos.append(
                "Queda 1 jugador por sacar sus premios de la tómbola."
                if faltan == 1
                else f"Quedan {faltan} jugadores por sacar sus premios de la tómbola."
            )

    return paso


def avanzar(sesion: Session, regalingo: Regalingo, forzar: bool = False) -> None:
    """Pasa a la siguiente fase. Con avisos pendientes, solo si se fuerza."""
    paso = paso_siguiente(sesion, regalingo)
    if paso.destino is None:
        raise ErrorPartida("La partida ya ha terminado.")
    if paso.bloqueos:
        raise ErrorPartida(" ".join(paso.bloqueos))
    if paso.avisos and not forzar:
        raise ErrorPartida("Confirma que quieres pasar de fase: " + " ".join(paso.avisos))

    if paso.destino == Estado.VOTACION:
        numerar_regalos_al_azar(sesion, regalingo)
    elif paso.destino == Estado.PREMIOS:
        from app.tombola import calcular_reparto  # imports locales: estos módulos usan este
        from app.trofeos import calcular_trofeos

        calcular_trofeos(sesion, regalingo)
        sesion.flush()
        calcular_reparto(sesion, regalingo)
    regalingo.estado = paso.destino
    sesion.add(regalingo)
    sesion.commit()


def numerar_regalos_al_azar(sesion: Session, regalingo: Regalingo) -> None:
    """Asigna a los regalos los números 1..X en orden aleatorio e impredecible."""
    lista_regalos = regalos(sesion, regalingo)
    numeros = list(range(1, len(lista_regalos) + 1))
    random.SystemRandom().shuffle(numeros)
    for regalo, numero in zip(lista_regalos, numeros, strict=True):
        regalo.numero = numero
        sesion.add(regalo)


def actualizar_ajustes(
    sesion: Session,
    regalingo: Regalingo,
    nombre: str,
    top_n: int,
    puntos_acierto: int,
    puntos_dueno_max: int,
    n_premios: int | None = None,
    porcentaje_podio: int | None = None,
) -> None:
    """Cambia los ajustes. En la fase de premios se recalcula la tómbola si aún no ha empezado."""
    from app.tombola import calcular_reparto, tombola

    if regalingo.estado == Estado.FINALIZADO:
        raise ErrorPartida("La partida ya ha terminado: no se pueden cambiar los ajustes.")
    n_premios = regalingo.n_premios if n_premios is None else n_premios
    porcentaje_podio = regalingo.porcentaje_podio if porcentaje_podio is None else porcentaje_podio
    nombre = nombre.strip()
    if not nombre:
        raise ErrorPartida("Ponle un nombre al regalingo.")
    if top_n < 1:
        raise ErrorPartida("En el podio tiene que haber al menos 1 puesto.")
    if puntos_acierto < 0 or puntos_dueno_max < 0:
        raise ErrorPartida("Los puntos no pueden ser negativos.")
    if n_premios < 0:
        raise ErrorPartida("El número de premios no puede ser negativo.")
    if not 0 <= porcentaje_podio <= 100:
        raise ErrorPartida("El porcentaje del podio tiene que estar entre 0 y 100.")

    antes = (regalingo.top_n, regalingo.puntos_acierto, regalingo.puntos_dueno_max,
             regalingo.n_premios, regalingo.porcentaje_podio)
    despues = (top_n, puntos_acierto, puntos_dueno_max, n_premios, porcentaje_podio)
    recalcular = regalingo.estado == Estado.PREMIOS and antes != despues
    if recalcular:
        bolsa = tombola(sesion, regalingo)
        if bolsa and bolsa.empezada:
            raise ErrorPartida(
                "La tómbola ya ha empezado: ya no se pueden cambiar los puntos, el podio ni los premios."
            )
    regalingo.nombre = nombre
    regalingo.top_n = top_n
    regalingo.puntos_acierto = puntos_acierto
    regalingo.puntos_dueno_max = puntos_dueno_max
    regalingo.n_premios = n_premios
    regalingo.porcentaje_podio = porcentaje_podio
    sesion.add(regalingo)
    if recalcular:
        sesion.flush()
        calcular_reparto(sesion, regalingo)
    sesion.commit()
