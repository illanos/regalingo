"""Una partida completa a través de la web, como se jugaría de verdad."""

from fastapi.testclient import TestClient
from sqlmodel import select

from app.modelos import Estado, Jugador, Regalo
from tests.utilidades import foto


def test_partida_completa(app, cliente, nuevo, sesion):
    r = nuevo("Navidad")
    r.n_premios = 10  # 4 jugadores: hay para todos
    sesion.add(r)
    sesion.commit()
    admin = f"/admin/{r.admin_token}"
    moviles = {}
    for i, nombre in enumerate(["Ana", "Bea", "Dani"]):
        m = TestClient(app, client=(f"192.168.1.{80 + i}", 50000))
        m.__enter__()
        m.post(f"/r/{r.codigo}/unirse", data={"nombre": nombre})
        moviles[nombre] = m
    try:
        # --- Inscripción: Ana añade su regalo; Carlos juega en papel; el administrador sube el resto.
        moviles["Ana"].post(f"/r/{r.codigo}/mi-regalo", files={"foto": ("a.jpg", foto(), "image/jpeg")})
        cliente.post(f"{admin}/jugadores", data={"nombre": "Carlos"})
        cliente.post(f"{admin}/regalos", files=[("fotos", ("b.jpg", foto(), "image/jpeg"))], data={"sin_foto": "2"})
        cliente.post(f"{admin}/avanzar")
        sesion.refresh(r)
        assert r.estado == Estado.VOTACION

        jugadores = {j.nombre: j for j in sesion.exec(select(Jugador))}
        regalos = sesion.exec(select(Regalo).order_by(Regalo.numero)).all()
        de_ana = next(g for g in regalos if g.propietario_id == jugadores["Ana"].id)
        resto = [g for g in regalos if g.id != de_ana.id]
        # Los dueños de verdad de los regalos que subió el administrador.
        duenos = dict(zip([g.id for g in resto], ["Bea", "Carlos", "Dani"], strict=True))
        duenos[de_ana.id] = "Ana"

        # --- Votación: todos aciertan todo, salvo Dani, que intercambia los regalos de Ana y Carlos.
        for nombre, m in moviles.items():
            for g in regalos:
                if g.id == de_ana.id and nombre == "Ana":
                    continue
                dueno = duenos[g.id]
                if nombre == "Dani" and dueno in ("Ana", "Carlos"):
                    dueno = "Carlos" if dueno == "Ana" else "Ana"
                eleccion = "mio" if dueno == nombre else str(jugadores[dueno].id)
                m.post(f"/r/{r.codigo}/regalo/{g.numero}", data={"eleccion": eleccion})
        # Carlos juega en papel: el administrador copia sus votos (todos aciertos).
        papel = {
            f"regalo_{g.id}": ("mio" if duenos[g.id] == "Carlos" else str(jugadores[duenos[g.id]].id))
            for g in regalos
        }
        assert cliente.post(f"{admin}/votos/{jugadores['Carlos'].id}", data=papel, follow_redirects=False).status_code == 303
        assert "no han terminado de votar" not in cliente.get(admin).text
        cliente.post(f"{admin}/avanzar")
        sesion.refresh(r)
        assert r.estado == Estado.REVELACION

        # --- Revelación: el de Ana ya está identificado; el resto, por «Es el mío».
        for g in regalos:
            cliente.post(f"{admin}/revelacion/mostrar", data={"regalo_id": g.id})
            pantalla = moviles["Ana"].get(f"/pantalla/{r.codigo}").text
            assert "¿De quién es?" in pantalla
            panel = cliente.get(admin).text
            assert f"Dueño: <strong>{duenos[g.id]}</strong>" in panel
            cliente.post(f"{admin}/revelacion/revelar", data={"regalo_id": g.id, "dueno_id": jugadores[duenos[g.id]].id})
            assert f"Es de <strong>{duenos[g.id]}</strong>" in moviles["Ana"].get(f"/pantalla/{r.codigo}").text
            if duenos[g.id] in moviles:
                assert "Es tu regalo" in moviles[duenos[g.id]].get(f"/r/{r.codigo}").text
        cliente.post(f"{admin}/avanzar")
        sesion.refresh(r)
        assert r.estado == Estado.PREMIOS

        # --- Puntos (2 por acierto; dueño 5, −1 por cada acierto más, 0 si aciertan todos):
        #   regalo de Ana: aciertan Bea y Carlos → Ana 4.  Regalo de Carlos: aciertan Ana y Bea → Carlos 4.
        #   regalos de Bea y Dani: los aciertan todos → 0 para sus dueñas.
        #   Ana 3 aciertos + 4 = 10 · Carlos 3 + 4 = 10 · Bea 3 + 0 = 6 · Dani 1 + 0 = 2.
        assert "Mira la pantalla" in moviles["Ana"].get(f"/r/{r.codigo}").text
        while "º puesto</button>" in cliente.get(admin).text:
            cliente.post(f"{admin}/podio/siguiente")
        pantalla = moviles["Bea"].get(f"/pantalla/{r.codigo}").text
        podio = pantalla[pantalla.index('class="podio"') : pantalla.index("</ol>")]
        assert podio.count("🐘") == 2  # Ana y Carlos empatan en el primer puesto: los dos, elefante
        assert "1.º puesto · 10 puntos" in moviles["Ana"].get(f"/r/{r.codigo}").text
        assert "3.º puesto · 6 puntos" in moviles["Bea"].get(f"/r/{r.codigo}").text
        assert "4.º puesto · 2 puntos" in moviles["Dani"].get(f"/r/{r.codigo}").text

        # --- Trofeos: uno a uno después del podio; todo el mundo se lleva al menos uno.
        assert "Queda" in cliente.get(admin).text  # aviso de trofeos por entregar
        entregados = 0
        while "<button type=\"submit\">Entregar " in (panel := cliente.get(admin).text):
            cliente.post(f"{admin}/trofeos/siguiente")
            entregados += 1
            assert 'class="trofeo"' in moviles["Bea"].get(f"/pantalla/{r.codigo}").text
        assert entregados >= 2
        assert f"{entregados} de {entregados} entregados" in panel
        for nombre, m in moviles.items():
            mio = m.get(f"/r/{r.codigo}").text
            assert "Tus trofeos" in mio
            assert mio.count('<span class="emoji">') >= 1, nombre

        # --- Tómbola: 10 premios, por rondas y en 3 tandas como mucho. El administrador marca cada tanda sacada.
        assert 'class="trofeo"' in moviles["Bea"].get(f"/pantalla/{r.codigo}").text  # el último trofeo, en grande
        cliente.post(f"{admin}/tombola/empezar")
        assert "Turno de <strong>Ana</strong>" in cliente.get(admin).text
        vistos = []
        while "/tombola/sacado" in (panel := cliente.get(admin).text):
            pantalla = moviles["Bea"].get(f"/pantalla/{r.codigo}").text
            nombre = pantalla.split('<div class="nombre">')[1].split("<")[0]
            vistos.append(nombre)
            if nombre in moviles:
                assert "¡Te toca!" in moviles[nombre].get(f"/r/{r.codigo}").text
            cliente.post(f"{admin}/tombola/sacado")
        assert all(vistos.count(n) <= 3 for n in vistos)  # nadie sale más de 3 veces
        # Primera ronda: todos, por clasificación (empatados, por orden alfabético).
        assert vistos[:4] == ["Ana", "Carlos", "Bea", "Dani"]
        assert "Todos los premios repartidos" in moviles["Bea"].get(f"/pantalla/{r.codigo}").text
        assert "Ya tienes tus" in moviles["Dani"].get(f"/r/{r.codigo}").text

        cliente.post(f"{admin}/avanzar")
        sesion.refresh(r)
        assert r.estado == Estado.FINALIZADO
        final = moviles["Ana"].get(f"/pantalla/{r.codigo}").text
        assert "¡Gracias por jugar!" in final
        assert 'class="vitrina"' in final

        # --- Resumen final: cada uno el suyo en el móvil; el de Carlos (papel), desde el panel.
        assert "Ver tu resumen" in moviles["Ana"].get(f"/r/{r.codigo}").text
        resumen = moviles["Ana"].get(f"/r/{r.codigo}/resumen").text
        assert "Adivinaste" in resumen and "1.º <small>de 4</small>" in resumen
        assert "Te llevas" in resumen and "Tu regalo" in resumen
        resumen = moviles["Dani"].get(f"/r/{r.codigo}/resumen").text
        assert "4.º <small>de 4</small>" in resumen
        assert f"{admin}/resumenes" in cliente.get(admin).text
        pagina = cliente.get(f"{admin}/resumenes").text
        assert f'{admin}/resumen/{jugadores["Carlos"].id}' in pagina and "Carlos</strong> 📝" in pagina
        # Pase en la pantalla de juego: del último puesto (Dani) al primero.
        cliente.post(f"{admin}/pantalla/resumen/siguiente")
        assert "Resúmenes · 1 de 4" in moviles["Bea"].get(f"/pantalla/{r.codigo}").text
        assert '<div class="nombre">Dani</div>' in moviles["Bea"].get(f"/pantalla/{r.codigo}").text
        for _ in range(4):
            cliente.post(f"{admin}/pantalla/resumen/siguiente")
        assert "¡Gracias por jugar!" in moviles["Bea"].get(f"/pantalla/{r.codigo}").text  # tras el último, se quita
        resumen = cliente.get(f"{admin}/resumen/{jugadores['Carlos'].id}").text
        assert "¡Gracias por jugar, Carlos!" in resumen and "Volver al panel" in resumen
    finally:
        for m in moviles.values():
            m.__exit__(None, None, None)
