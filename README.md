# Regalingo

App web para organizar partidas de **Regalingo**.

## ¿Qué es un Regalingo?

Regalingo es un juego para grupos: cada participante lleva un regalo y el objetivo es **adivinar quién ha traído cada regalo**. Quien más acierte, gana un premio.

## Cómo funciona

1. **Crear un Regalingo.** Alguien crea una nueva partida.
2. **Dar de alta los regalos.** Se registran los X regalos que participan.
3. **Añadir participantes.** Se van uniendo las X personas que juegan, una por regalo.
4. **Reclamar y votar.** Cada persona:
   - reclama su propio regalo, y
   - vota quién cree que ha traído cada uno de los otros X − 1 regalos.
5. **Resultados.** Al final se comprueba quién ha acertado más regalos y esa persona (o personas) se lleva el premio.

## Cómo arrancarlo

Regalingo funciona en una red local: el portátil hace de servidor y los jugadores se conectan desde el móvil a la misma Wi-Fi.

1. Instala [uv](https://docs.astral.sh/uv/) (solo la primera vez, no necesita `sudo`):
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```
2. Arranca el servidor desde la carpeta del proyecto:
   ```bash
   ./arrancar.sh
   ```
   La primera vez descarga Python y las dependencias. Al arrancar muestra la dirección a la que se conectan los móviles, por ejemplo `http://192.168.1.150:8000`. En Windows o Mac, usa `uv run python -m app`.
3. Abre el puerto en el cortafuegos del portátil para que los móviles de la Wi-Fi puedan conectarse (ver abajo).

### Abrir el puerto en el cortafuegos

Para que la app sea visible desde la red interna, el cortafuegos del portátil tiene que permitir conexiones al puerto 8000. En Ubuntu, con `ufw`, permitiendo solo los equipos de tu red local:

```bash
sudo ufw allow from 192.168.1.0/24 to any port 8000 proto tcp
```

Cambia `192.168.1.0/24` por la red de tu Wi-Fi: son los tres primeros números de la dirección que muestra `./arrancar.sh` al arrancar, seguidos de `.0/24` (por ejemplo, si muestra `http://192.168.0.23:8000`, usa `192.168.0.0/24`). Si cambiaste el puerto con `REGALINGO_PUERTO`, usa ese.

Cuando termine la partida, puedes volver a cerrarlo:

```bash
sudo ufw delete allow from 192.168.1.0/24 to any port 8000 proto tcp
```

### Si un jugador pierde el acceso

Cada móvil recuerda a su jugador con una cookie. Si alguien cambia de móvil o de navegador, o borra las cookies, el administrador le da su **QR de acceso** desde el panel: en «Editar» junto a su nombre, o en «Enlaces y ajustes» en cualquier fase. El QR sirve una sola vez, y el navegador que tenía antes deja de tener acceso.

La configuración se puede cambiar con un fichero `.env` (ver [.env.example](.env.example)). Las partidas y las fotos se guardan en la carpeta `data/`.

Al actualizar Regalingo no hace falta borrar `data/`: al arrancar, la app pone la base de datos al día ella sola y antes guarda una copia en `data/copias/`. Si encuentra una base de datos de una versión anterior a las migraciones, la aparta como `data/regalingo-antigua-<fecha>.db` y empieza una nueva.

## Desarrollo

```bash
uv run pytest                    # tests
uv run python -m app --recarga   # servidor que se reinicia al cambiar el código
```

### Cambiar las tablas de la base de datos

Los cambios de la base de datos se guardan como migraciones de [Alembic](https://alembic.sqlalchemy.org/) en [migraciones/versions/](migraciones/versions/). Si cambias un modelo de [app/modelos.py](app/modelos.py):

1. Genera la migración (compara los modelos con una base de datos al día):
   ```bash
   uv run alembic revision --autogenerate -m "Qué cambia"
   ```
2. Revísala. Alembic no detecta los índices con expresiones (como `lower(nombre)`) ni los cambios de nombre de columnas o tablas: esos van a mano. Si añades una columna obligatoria a una tabla con datos, dale un `server_default`.
3. Pruébala con `uv run pytest`: `tests/test_migraciones.py` falla si los modelos y las migraciones no coinciden.

La app aplica las migraciones pendientes al arrancar. A mano: `uv run alembic upgrade head`; para ver en qué versión está la base de datos, `uv run alembic current`.

El plan de desarrollo está en [PLAN.md](PLAN.md).

## Estado del proyecto

En desarrollo: ver las tareas en [PLAN.md](PLAN.md).
