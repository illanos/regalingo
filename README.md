# 🎁 Regalingo

Un juego para grupos: cada persona trae un regalo y hay que **adivinar quién ha traído cada uno**. Esta app lleva la partida: los jugadores votan desde el móvil, la tele muestra el QR, las revelaciones y el podio, y al final cada uno ve un resumen de su partida.

Funciona en un ordenador que hace de servidor en la Wi-Fi de casa. No hay que instalar nada en los móviles y durante la partida no hace falta conexión a internet.

<p>
  <img src="docs/capturas/movil-votar.png" alt="Votar un regalo desde el móvil" width="200">
  <img src="docs/capturas/pantalla-podio.png" alt="Podio en la pantalla de juego" width="420">
  <img src="docs/capturas/movil-resumen.png" alt="Resumen final en el móvil" width="200">
</p>

## Qué hace falta

- **Un ordenador** con Ubuntu (u otro Linux), Windows 10 u 11, o Mac. Un portátil viene mejor. Hace de servidor y en él está el panel del administrador, que lleva la partida y **no juega**. No hace falta que sea potente: unos 300 MB libres y cualquier procesador de los últimos diez años.
- **Una Wi-Fi** a la que se conecten el ordenador y los móviles.
- **Una tele o un proyector** (opcional, pero mucho mejor) para la pantalla de juego: un segundo monitor o un cable HDMI.
- **Los móviles de los jugadores**, con cualquier navegador. Quien no tenga móvil juega con **papel y boli** y el administrador mete sus votos.
- **Al menos 3 jugadores**, cada uno con su regalo.
- **Premios para la tómbola** (opcional): regalos pequeños que se reparten al final según la clasificación y los trofeos.

## Instalarlo

Hazlo antes de la partida: la primera vez necesita internet. El lanzador instala él solo [uv](https://docs.astral.sh/uv/), que descarga Python y lo que necesita Regalingo. Todo queda dentro de tu usuario: no hace falta `sudo` ni permisos de administrador, y no toca el Python del sistema.

Cada versión de Regalingo se publica en **[Versiones (Releases)](https://github.com/illanos/regalingo/releases/latest)** con un ZIP listo para jugar, `regalingo-vX.Y.Z.zip`.

### En Ubuntu

1. **Descarga Regalingo.** Baja el ZIP de la [última versión](https://github.com/illanos/regalingo/releases/latest), descomprímelo (clic derecho → **Extraer aquí**) y abre una terminal en esa carpeta (clic derecho dentro → **Abrir en una terminal**).

   Si prefieres git: `git clone https://github.com/illanos/regalingo.git && cd regalingo`.
2. **Arráncalo:**
   ```bash
   ./arrancar.sh
   ```
   La primera vez tarda uno o dos minutos. Si falta `curl`, te dirá cómo instalarlo.
3. **Abre el puerto en el cortafuegos** (ver [más abajo](#abrir-el-puerto-en-el-cortafuegos)).

### En Windows

1. **Descarga Regalingo.** Baja el ZIP de la [última versión](https://github.com/illanos/regalingo/releases/latest) y descomprímelo donde quieras, por ejemplo en el Escritorio: clic derecho → **Extraer todo**.
2. **Doble clic en `arrancar.bat`**, dentro de la carpeta.
   - Si Windows avisa con «Windows protegió su PC», pulsa **Más información → Ejecutar de todas formas**. Avisa porque el fichero viene de internet.
   - La primera vez instala uv y descarga lo necesario. Tarda uno o dos minutos.
   - Cuando Windows pregunte si Python puede comunicarse en la red, marca **Redes privadas** y pulsa **Permitir**.
3. La Wi-Fi tiene que estar configurada como **red privada**, no pública. Si no, Windows bloquea a los móviles. Se cambia en Configuración → Red e Internet → Wi-Fi → (tu red) → Tipo de perfil de red → **Privada**.

Deja abierta la ventana negra mientras dure la partida. Para pararlo, ciérrala o pulsa `Ctrl+C`.

### En Mac

Igual que en Ubuntu: descárgalo y, en la terminal, `./arrancar.sh`. Si macOS pregunta si Python puede aceptar conexiones entrantes, pulsa **Permitir**.

### Actualizar a una versión nueva

Con el ZIP: descarga el de la última versión y copia en él la carpeta `data/` del antiguo. Ahí están las partidas. Con git: `git pull` en la carpeta de Regalingo. Al arrancar, la app pone la base de datos al día ella sola (ver [Datos y copias de seguridad](#datos-y-copias-de-seguridad)).

## El día de la partida

1. Conecta el ordenador a la Wi-Fi y a la corriente. **Desactiva la suspensión**: si se duerme, los móviles pierden la conexión.
2. Arranca Regalingo: `./arrancar.sh` en Ubuntu o Mac, doble clic en `arrancar.bat` en Windows. Muestra algo así:
   ```
     Regalingo en marcha
     · En este portátil:          http://localhost:8000
     · Móviles (misma Wi-Fi):     http://192.168.1.150:8000
     Si los móviles no conectan, abre el puerto en el cortafuegos:
       sudo ufw allow from 192.168.1.0/24 to any port 8000 proto tcp
     Para pararlo: Ctrl+C
   ```
3. En ese ordenador, abre **http://localhost:8000** en el navegador y crea el regalingo. Los regalingos solo se pueden crear desde ese ordenador.
4. Desde el panel, abre la **pantalla de juego** y llévala a la tele.
5. **Comprueba con un móvil** que puede escanear el QR de la pantalla de juego o abrir la dirección de «Móviles».

Si cierras Regalingo o se apaga el ordenador, vuelve a arrancarlo: la partida sigue donde estaba.

### Abrir el puerto en el cortafuegos

Los móviles se conectan al puerto 8000 del ordenador, y el cortafuegos tiene que dejarles entrar.

**Ubuntu.** Con `ufw`, permitiendo solo los equipos de tu red local:

```bash
sudo ufw allow from 192.168.1.0/24 to any port 8000 proto tcp
```

Cambia `192.168.1.0/24` por la red de tu Wi-Fi: son los tres primeros números de la dirección de «Móviles», seguidos de `.0/24`. Por ejemplo, si muestra `http://192.168.0.23:8000`, usa `192.168.0.0/24`. `./arrancar.sh` ya te muestra la orden con tu red. Si cambiaste el puerto con `REGALINGO_PUERTO`, usa ese.

Cuando termine la partida, puedes volver a cerrarlo:

```bash
sudo ufw delete allow from 192.168.1.0/24 to any port 8000 proto tcp
```

**Windows y Mac.** Basta con pulsar **Permitir** cuando el sistema pregunte la primera vez (ver la instalación). Si dijiste que no por error:
- En Windows: Panel de control → Firewall de Windows Defender → **Permitir una aplicación a través del Firewall**. Busca Python y marca **Privada**.
- En Mac: Ajustes del Sistema → Red → Cortafuegos → Opciones.

## Cómo se juega

El administrador va pasando de una fase a otra desde su panel. Dentro de cada fase, cada jugador va a su ritmo. La **pantalla de juego** muestra lo que pasa, pero sin los controles, y se actualiza sola.

### 1. Inscripción

- Al crear el regalingo, el administrador indica cuántos **premios** hay para la tómbola (0 si no hay tómbola).
- Los jugadores **escanean el QR** de la tele y escriben su nombre. Si quieren, suben la foto de su regalo. Nadie más la ve hasta el final.
- El administrador da de alta a **los que juegan en papel** y puede subir fotos de regalos o añadir regalos sin foto.
- Para empezar a votar hace falta **tantos regalos como jugadores**, y al menos 3.

### 2. Votación

- Al empezar, los regalos se **numeran al azar**. El administrador pone a cada regalo de la habitación su número, como sale en el panel y en la tele.
- Cada jugador vota **de quién cree que es cada regalo**, con los nombres de los demás. Cada nombre se usa una sola vez. Su propio regalo lo salta con **«Es el mío»**. Si subió la foto, ese regalo ya no le sale.
- Los votos son secretos: el administrador solo ve **a quién le falta votar**, nunca qué ha votado nadie. Mete los votos en papel y puede rellenar los que falten.

### 3. Revelación

- El administrador muestra los regalos uno a uno en la tele. Si la app sabe de quién es, sale el dueño. Si no, se pregunta en voz alta y el administrador lo elige.
- Al revelar cada regalo se ve quién lo acertó y qué votó cada uno.

### 4. Premios

La ceremonia va en este orden, y el administrador avanza paso a paso:

1. **El podio**, del último al primero. Cada puesto es un animal, del más grande al más pequeño: 🐘 🦒 🦏…
2. **Los trofeos**: títulos divertidos que salen de los votos, como 🦅 *Ojo de halcón* o 🎩 *Maestro del disfraz*. Todo el mundo se lleva al menos uno, y como mucho 3.
3. **La tómbola**: los premios van a una bolsa. Cada jugador saca los suyos en 3 tandas como mucho (con 12 premios, 4 cada vez). En cada ronda, todos los que tienen tandas pendientes sacan una, por orden de clasificación.

### 5. Final

Cada jugador ve en el móvil **el resumen de su partida**: su animal, sus aciertos, quién adivinó su regalo, sus trofeos y sus premios. El administrador puede ver los de todos y pasarlos por la tele uno a uno.

### Puntuación

Inspirada en Dixit. Por cada regalo:

| Caso | Puntos |
|---|---|
| Acertar de quién es | 2 a cada uno de los que aciertan |
| Al dueño, si lo acierta una sola persona | 5 |
| Al dueño, por cada persona más que lo acierta | 1 menos (mínimo 0) |
| Nadie lo acierta | 0 para todos |

Todos saben cuál es su regalo, así que votar el tuyo nunca da puntos ni trofeos. Los puntos por acierto, los máximos del dueño y los puestos del podio se cambian en **Enlaces y ajustes**, en el panel.

### Premios de la tómbola

Se reparten todos. Una parte va al podio, de más a menos premios. El resto va a los trofeos, al menos 1 por trofeo. El porcentaje para el podio es el 60 % y se puede cambiar en los ajustes. El catálogo de trofeos y el detalle del reparto están en [PLAN.md](PLAN.md).

## Problemas frecuentes

**Los móviles no abren la página.**
- El móvil tiene que estar en **la misma Wi-Fi** que el ordenador, no con datos móviles.
- Revisa el **cortafuegos** (ver arriba). En Windows, la Wi-Fi tiene que ser **red privada**.
- Algunas redes de invitados y algunos routers **aíslan a los dispositivos** entre sí («aislamiento de clientes» o «AP isolation»). Usa la red principal o desactiva esa opción.
- Si el ordenador ha cambiado de red, su dirección también cambia. El QR de la tele se actualiza solo: vuelve a escanearlo.

**Un jugador ha perdido el acceso.** Cada móvil recuerda a su jugador durante una semana. Si alguien cambia de móvil o de navegador, o borra las cookies, el administrador le da su **QR de acceso**: en «Editar», junto a su nombre, o en «Enlaces y ajustes», en cualquier fase. Sirve una sola vez, y el navegador que usaba antes pierde el acceso.

**A alguien se le acaba la batería.** Que siga en papel: el administrador puede rellenar los votos que le falten.

**El administrador ha cerrado el panel.** En el ordenador servidor, la página de inicio (http://localhost:8000) muestra los regalingos guardados con el enlace a su panel.

**Otra cosa usa el puerto 8000.** Cambia el puerto en el fichero `.env` (ver [Configuración](#configuración)), por ejemplo `REGALINGO_PUERTO=8080`. En Ubuntu también vale `REGALINGO_PUERTO=8080 ./arrancar.sh`.

## Configuración

Todo es opcional. Para cambiar algo, copia [.env.example](.env.example) como `.env` en la misma carpeta y quita el `#` de lo que quieras cambiar:

| Variable | Por defecto | Para qué sirve |
|---|---|---|
| `REGALINGO_PUERTO` | `8000` | Puerto del servidor |
| `REGALINGO_HOST` | `0.0.0.0` | Dirección en la que escucha (`0.0.0.0` = accesible desde la Wi-Fi) |
| `REGALINGO_CARPETA_DATOS` | `data` | Carpeta con la base de datos y las fotos |
| `REGALINGO_URL_PUBLICA` | (automática) | Dirección del QR, si la detectada no sirve |
| `REGALINGO_ADMIN_SOLO_LOCAL` | `true` | Crear regalingos solo desde el ordenador servidor |
| `REGALINGO_TAMANO_MAX_FOTO_MB` | `20` | Tamaño máximo de cada foto |

## Datos y copias de seguridad

Las partidas y las fotos se guardan en la carpeta `data/`. Para guardar una partida, copia esa carpeta.

Al actualizar Regalingo no borres `data/`. Al arrancar, la app pone la base de datos al día ella sola y antes guarda una copia en `data/copias/`. Si encuentra una base de datos de antes de que existieran estas actualizaciones automáticas, la aparta como `data/regalingo-antigua-<fecha>.db` y empieza una nueva.

## Desarrollo

Hecho con FastAPI, plantillas Jinja2, [Pico.css](https://picocss.com/) y SQLite (con SQLModel). Las páginas se generan en el servidor y se actualizan solas con un poco de JavaScript.

```bash
uv run pytest                    # tests
uv run python -m app --recarga   # servidor que se reinicia al cambiar el código
```

- [app/](app/): la lógica del juego va en módulos sin nada de web (`inscripcion`, `votacion`, `revelacion`, `puntuacion`, `trofeos`, `tombola`, `resumen`…). Las páginas están en [app/rutas/](app/rutas/) y [app/templates/](app/templates/).
- [tests/](tests/): tests de la lógica y de las páginas.
- [PLAN.md](PLAN.md): el plan de desarrollo, con las reglas del juego al detalle.

### Publicar una versión

1. Sube el número de versión en [pyproject.toml](pyproject.toml), por ejemplo a `0.2.0`, y fusiónalo en `main`.
2. Crea y sube la etiqueta:
   ```bash
   git checkout main && git pull
   git tag v0.2.0
   git push origin v0.2.0
   ```

GitHub Actions ([.github/workflows/publicar.yml](.github/workflows/publicar.yml)) pasa los tests, prepara el ZIP sin los tests y crea la versión con las notas de los PR fusionados. Si la etiqueta no coincide con la versión de `pyproject.toml`, no publica nada.

### Cambiar las tablas de la base de datos

Los cambios de la base de datos se guardan como migraciones de [Alembic](https://alembic.sqlalchemy.org/) en [migraciones/versions/](migraciones/versions/). Si cambias un modelo de [app/modelos.py](app/modelos.py):

1. Genera la migración. Alembic compara los modelos con una base de datos al día:
   ```bash
   uv run alembic revision --autogenerate -m "Qué cambia"
   ```
2. Revísala. Alembic no detecta los índices con expresiones (como `lower(nombre)`) ni los cambios de nombre de columnas o tablas: esos van a mano. Si añades una columna obligatoria a una tabla con datos, dale un `server_default`.
3. Pruébala con `uv run pytest`. `tests/test_migraciones.py` falla si los modelos y las migraciones no coinciden.

La app aplica las migraciones pendientes al arrancar. Para aplicarlas a mano: `uv run alembic upgrade head`. Para ver en qué versión está la base de datos: `uv run alembic current`.
