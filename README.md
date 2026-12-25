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
3. Si los móviles no consiguen conectar, revisa que el cortafuegos del portátil permita conexiones al puerto 8000.

La configuración se puede cambiar con un fichero `.env` (ver [.env.example](.env.example)). Las partidas y las fotos se guardan en la carpeta `data/`.

## Desarrollo

```bash
uv run pytest                    # tests
uv run python -m app --recarga   # servidor que se reinicia al cambiar el código
```

El plan de desarrollo está en [PLAN.md](PLAN.md).

## Estado del proyecto

En desarrollo: ver las tareas en [PLAN.md](PLAN.md).
