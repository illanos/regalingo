# Plan de desarrollo de Regalingo

App web en Python que corre en un portátil, que hace de servidor en la Wi-Fi de casa. Todos juegan en la misma habitación. El administrador lleva la partida desde el portátil; los jugadores participan desde el navegador del móvil o, si no tienen móvil, apuntando sus votos en papel.

Es una variante de Dixit: en vez de adivinar de quién es cada carta, hay que adivinar quién ha traído cada regalo.

## Papeles

- **Administrador:** crea el regalingo y lleva la partida desde el portátil. **No juega**: no trae regalo ni vota. Controla en qué fase está la partida, puede añadir regalos, da de alta a los jugadores sin móvil e introduce los votos en papel o los que falten. No ve los votos de nadie (salvo los que él mismo introduce) ni de quién es cada regalo hasta la revelación.
- **Jugador con móvil:** se une escaneando el QR. Puede subir la foto de su regalo de forma anónima y vota desde el móvil.
- **Jugador con papel:** lo da de alta el administrador. Apunta sus votos en un papel y el administrador los introduce.

## Fases de la partida

El administrador decide cuándo se pasa de una fase a la siguiente. Dentro de cada fase, cada jugador va a su ritmo.

1. **Inscripción.** El administrador crea el regalingo y muestra el QR. Los jugadores con móvil se van uniendo; el administrador da de alta a los que no tienen móvil. Se van añadiendo regalos:
   - **el administrador** sube fotos de regalos; de estos no se sabe todavía de quién son;
   - **un jugador** sube la foto de su propio regalo de forma anónima; el regalo queda **identificado**, pero nadie lo ve hasta la revelación.

   La foto es opcional: se puede añadir un regalo sin foto. Para que todo sea lo más anónimo posible, **todos los regalos se identifican solo por su número**, tengan foto o no.

   Los regalos solo se pueden añadir en esta fase. Para pasar a la siguiente tiene que haber **al menos 3 jugadores** y **tantos regalos como jugadores** (sin contar al administrador).
2. **Votación.** Al empezar, los regalos se **ordenan al azar** y se les asigna su número definitivo, el que apuntan los jugadores en papel. Los regalos están en la habitación, a la vista de todos: el administrador los coloca o los marca con su número, y así cada jugador sabe cuál es el suyo. Cada jugador vota de quién cree que es cada uno de los **otros** regalos, usando los nombres de los demás jugadores:
   - si el jugador añadió su propio regalo, ese regalo no le sale para votar;
   - si no añadió su regalo, tiene un botón **"Es el mío"** para saltar el suyo. Ese salto queda guardado en secreto y sirve para identificar el regalo en la revelación. El botón sale en todos los regalos, no solo en los que añadió el administrador: si no, se sabría qué regalos añadieron los jugadores.
   - Cada nombre se usa **una sola vez**. Cambiar de opinión es sencillo: si eliges un nombre que ya habías puesto en otro regalo, se mueve a este y el otro regalo queda sin voto, marcado como pendiente.
   - Cada jugador vota a su ritmo y puede ir adelante y atrás para cambiar sus votos.
   - Durante la votación los votos de cada jugador solo los ve ese jugador. El administrador solo ve **si falta algún voto**: qué jugadores han votado todos los regalos y a cuáles les falta alguno.
   - El administrador introduce los votos de los jugadores en papel y puede rellenar los que falten.
   - El administrador cierra la votación cuando está todo. Si pasa algo, puede cerrarla aunque falten votos, tras confirmar; los votos que falten cuentan como fallo.
3. **Revelación.** El administrador va mostrando los regalos uno a uno. Si el regalo está identificado, aparece el nombre de su dueño. Si no, se pregunta en voz alta y el administrador elige el nombre entre los jugadores que aún no tienen regalo. Al revelar cada regalo, **los votos pasan a ser públicos**: se ve quién lo acertó y a quién se lo atribuyó cada uno.
4. **Premios.** Con todos los regalos identificados se calcula la puntuación y empieza la ceremonia:
   1. el **podio** con los N mejores (N configurable, 5 por defecto), revelados uno a uno;
   2. los **trofeos especiales**, entregados uno a uno;
   3. la **tómbola**: cada jugador saca de la bolsa los premios que le han tocado.
5. **Final.** Cada jugador ve en el móvil un **resumen de su partida**, muy visual y divertido.

## Puntuación

Inspirada en Dixit. Para cada regalo, se cuenta cuántos jugadores, sin contar a su dueño, han acertado de quién es. Cada uno sabe cuál es su regalo, así que **votar el tuyo no da puntos ni trofeos** (ni con «Es el mío» ni poniendo otro nombre para despistar):

- **Si nadie lo acierta**, nadie se lleva puntos por ese regalo.
- **Los que aciertan** se llevan puntos.
- **El dueño** se lleva la puntuación máxima si lo acierta una sola persona, y un punto menos por cada persona más que lo acierte.
- **Los que fallan** no se llevan nada.

Valores acordados:

| Caso | Puntos |
|---|---|
| Acertar de quién es un regalo | 2 a cada uno de los que aciertan |
| Dueño, si lo acierta una sola persona | 5 |
| Dueño, por cada persona más que lo acierta | 1 menos (mínimo 0) |
| Dueño, si lo aciertan todos | 0 |
| Nadie lo acierta | 0 para todos |

Ejemplo con 10 jugadores: si un regalo lo aciertan 2 personas, cada una se lleva 2 puntos y el dueño 4.

El cálculo va en un módulo aparte, con los valores configurables, para poder ajustarlo sin tocar el resto.

## Trofeos especiales

Los **trofeos** son títulos divertidos; los **premios** son los regalos físicos de la tómbola (ver la sección siguiente). Cada trofeo da derecho a premios.

- **Los puede ganar cualquiera**, también los del podio, y también por su propio regalo (por cómo lo adivinaron los demás; el voto de cada uno a su propio regalo no cuenta para ningún trofeo).
- Los jugadores en papel optan igual que los demás: sus votos los introduce el administrador.
- No son aleatorios: salen de los votos y de la partida.
- **Todo el mundo se lleva al menos uno**, y **como mucho 3**: si quien gana un trofeo ya tiene 3, pasa al siguiente candidato. Así los trofeos (y sus premios) se reparten mejor.
- Los títulos son divertidos y **no evidentes**: no deben delatar que un trofeo es de consolación.
- Se programan como un **catálogo**: cada trofeo tiene un criterio que puntúa a los jugadores, para poder añadir y quitar trofeos fácilmente.

### Catálogo

**Aciertos**
- 🦅 **Ojo de halcón**: fue el único en acertar un regalo (puede haber varios).
- 🍀 **Trébol de cuatro hojas**: acertó el regalo más difícil.
- 🎯 **Francotirador**: más aciertos.
- 💯 **Pleno**: acertó todos los regalos.
- 🎰 **En racha**: más aciertos seguidos (por número de regalo).
- 🌅 **Empezó con buen pie**: acertó el regalo n.º 1.
- 🎬 **Final feliz**: acertó el último regalo.
- 📦 **Visión de rayos X**: acertó un regalo sin foto.

**Forma de votar**
- 🧠 **Mente colmena**: más veces votó lo mismo que la mayoría.
- 🦄 **Espíritu libre**: más votos que no coincidían con los de nadie.
- 🔀 **Lío de gemelos**: confundió a dos personas entre sí (puso a A en el regalo de B y a B en el de A).
- 🪞 **Narciso**: marcó como suyo un regalo que no era el suyo.
- 🔄 **Veleta**: más veces cambió sus votos (hay que empezar a contar los cambios).

**Parejas** (se lo llevan los dos)
- 💞 **Almas gemelas**: cada uno acertó el regalo del otro.
- 👯 **Pensamos igual**: los dos con los votos más parecidos.
- 🙃 **Polos opuestos**: los dos con los votos más distintos.

**Su propio regalo**
- 🎩 **Maestro del disfraz**: nadie adivinó que el regalo era suyo.
- 🤝 **Cómplice perfecto**: su regalo lo acertó una sola persona.
- 📖 **Libro abierto**: su regalo lo acertaron todos.
- 🕶️ **Pista falsa**: a su regalo le atribuyeron más nombres distintos.
- 🥸 **Doble de…**: la mayoría pensó que su regalo era de otra persona concreta («Doble de Bea»).

**Lo que pensaron los demás**
- 🎭 **Sospechoso habitual**: más gente le atribuyó regalos que no eran suyos.
- 🧲 **Imán de miradas**: más votos recibidos en total.
- 👻 **Agente secreto**: casi nadie pensó en él.

**La partida**
- ⚡ **Rayo veloz**: el primero en terminar de votar (solo jugadores con móvil: los votos en papel se guardan cuando los introduce el administrador).
- 🐢 **Sin prisa pero sin pausa**: el último en terminar de votar (ídem).
- 🐣 **Madrugador**: el primero en unirse.
- 🦉 **Llegada triunfal**: el último en unirse.
- 📸 **Reportero**: subió él mismo la foto de su regalo.

**Comodines** (solo para quien siga sin trofeo; se le da el que mejor le encaje)
- 🌈 **Imaginación desbordante**: más votos originales.
- 🎲 **Intuición salvaje**: más votos en contra de la mayoría.
- 💪 **Corazón valiente**: menos aciertos (último recurso: siempre hay alguien a quien dárselo).

### Reparto de trofeos

Los trofeos se calculan al pasar a la fase de premios y se guardan, para que no cambien después.

1. Cada trofeo puntúa a los jugadores según su criterio y se lo lleva el mejor; si hay empate, todos los empatados. Si lo comparten más de max(2, jugadores / 4), no es especial y no se entrega. Si nadie cumple el criterio (por ejemplo, nadie acertó el regalo n.º 1), tampoco.
2. **Primera ronda**, por orden de importancia: cada trofeo se entrega solo si alguno de sus ganadores aún no tiene ninguno (así se reparten entre más gente).
3. **Segunda ronda**: los que quedan, por orden de importancia, hasta llegar a **jugadores + la mitad** trofeos en total (12 con 8 jugadores), para que la ceremonia no se haga larga.
4. Si quien lo gana ya tiene 3 trofeos, pasa al siguiente mejor.
5. Al final, quien no tenga ningún trofeo recibe el comodín en el que mejor queda (mejor uno que no se haya dado aún).
6. En la ceremonia, después del podio, se entregan uno a uno: primero los comodines y al final los más importantes. La pantalla muestra el último en grande y cada jugador ve los suyos en el móvil.

## Premios de la tómbola

Aparte de los regalos del juego, se compran **X premios** para repartir al final.

- El administrador indica **cuántos premios hay** al crear el regalingo (y puede cambiarlo en los ajustes hasta la fase de premios). Con **0** no hay tómbola.
- **Se reparten todos**: los N primeros del podio reciben premios de mayor a menor, y cada trofeo especial da premios extra a quien lo gana.
- **Funciona como una tómbola**: todos los premios van a una bolsa y cada jugador mete la mano tantas veces como premios le han tocado. La app calcula cuántos le tocan a cada uno; la pantalla de juego va llamando a cada jugador por turnos y el administrador marca cuándo ha terminado. Para que la entrega no se haga larga, los premios de cada jugador se sacan en **3 tandas como mucho**, lo más iguales posible (12 = 4 + 4 + 4; 10 = 4 + 3 + 3); en cada ronda, cada jugador al que le quedan tandas saca una, por orden de clasificación, así que hay como mucho 3 rondas.
- El reparto se calcula al entrar en la fase de premios y se recalcula si se cambian los ajustes mientras la tómbola no haya empezado.
- La tómbola empieza cuando el administrador la abre, después del podio y de los trofeos (así el último trofeo se ve en grande).
- **Por rondas, sin robos** (decidido): cada turno es **un premio**. En cada ronda, cada jugador al que aún le quedan premios saca uno, por orden de clasificación (los empatados, por orden alfabético). Así nadie espera mucho y quien tiene más premios sigue sacando al final. La pantalla muestra la ronda, a quién le toca, quién va después y cuántos quedan en la bolsa; el administrador marca cada premio sacado y puede deshacer el último.
- Cada trofeo de cada jugador cuenta como uno: un trofeo compartido da premios a cada ganador.
- El cálculo del reparto va en un módulo aparte, con tests, como la puntuación.

### Reglas del reparto

Decididas:

- **Todo el mundo recibe al menos un trofeo** y, por tanto, al menos un premio.
- **Se reparte en proporción al número de premios**: hay premios para el podio y para los trofeos, pero el **podio pesa más**.
- **El podio se reparte de mayor a menor.**
- **Empates: a partes iguales** entre los empatados (se suman los premios de los puestos que ocupan).
- **Si no hay premios para todos, solo hay premios para el podio.**

Regla concreta, confirmada (con X premios, J jugadores y T trofeos entregados):

1. Si **X < J**, todos los premios van al podio.
2. Si no, el **podio se lleva el 60 %** de los premios (porcentaje configurable) y los **trofeos el 40 %**:
   - los premios de los trofeos se reparten a partes iguales entre todos los trofeos, con **al menos 1 por trofeo** (si el 40 % no llega, se completa con premios del podio);
   - si hay premios para todos los jugadores pero no para todos los trofeos (J ≤ X < T), cada jugador recibe 1 por uno de sus trofeos y el resto va al podio;
   - lo que sobre al repartir los trofeos vuelve al podio;
   - el podio se reparte en proporción N, N−1, …, 1 (redondeando hacia abajo; lo que sobre, para los primeros puestos).
3. Si al repartir un empate sobra algún premio, se sortea entre los empatados.

Ejemplo: 10 jugadores, podio de 5, 12 trofeos y 50 premios. Trofeos: 40 % = 20 → 1 por trofeo (12) y sobran 8. Podio: 30 + 8 = 38 → 13, 11, 7, 5 y 2. Con 200 premios: trofeos 80 → 6 por trofeo (72) y sobran 8; podio 120 + 8 = 128 → 43, 35, 25, 17 y 8.

## Resumen final

Al terminar, cada jugador ve en el móvil un **resumen de su partida**, muy visual y divertido, como una sucesión de tarjetas con animaciones:

- su puesto y sus puntos;
- sus aciertos: qué regalos adivinó y cuáles no;
- su regalo: cuántos lo adivinaron y quién creían que lo había traído;
- los trofeos que ha ganado;
- cuántos premios de la tómbola le han tocado.

Se puede volver a ver al final. Los jugadores en papel no tienen móvil: su resumen se puede ver en la pantalla de juego o en el portátil.

**Animales en lugar de medallas** (decidido): cada puesto tiene un animal, del más grande al más pequeño (🐘 elefante, 🦒 jirafa, 🦛 hipopótamo… 🐜 hormiga); los empatados comparten puesto y animal. Sale en el podio, en la clasificación y en los resúmenes.

**El administrador tiene todos los resúmenes** (decidido): al terminar, el panel enlaza una página «Resúmenes» con una ficha por jugador, su resumen completo y un pase por la pantalla de juego, del último puesto al primero, que el administrador va avanzando.

Hecho así: tarjetas a pantalla completa que se pasan deslizando (o con «Seguir»), con las cifras contando desde cero, los elementos apareciendo uno a uno y confeti en el podio y en los trofeos; sin animaciones si el dispositivo pide reducir el movimiento. El jugador lo abre con «Ver tu resumen» en el móvil al terminar la partida; el panel enlaza el de cada jugador (los de papel marcados con 📝) para abrirlo en el portátil o en la tele. Cada tarjeta tiene su enlace (`#diapo-puesto`, `#diapo-aciertos`…).

## Dudas abiertas

- Revisar el catálogo de trofeos (títulos y criterios) cuando se pruebe con datos reales.

## Decisiones técnicas

| Tema | Elección | Motivo |
|---|---|---|
| Backend | **FastAPI** + Uvicorn | Moderno, rápido, buena gestión de subida de ficheros |
| Vistas | Plantillas **Jinja2** renderizadas en el servidor + CSS ligero (Pico.css) | Sin paso de compilación; funciona en cualquier navegador de móvil |
| Tiempo real | Refresco periódico (polling cada pocos segundos) | Suficiente para una partida en casa y mucho más simple que WebSockets |
| Base de datos | **SQLite** con **SQLModel**/SQLAlchemy, en `data/regalingo.db` | Un único fichero, sin instalar servidor de BD. Guarda todos los regalingos |
| QR | Librería `qrcode` | Genera el PNG del QR con la URL para unirse |
| Imágenes | Guardadas en disco (`data/uploads/`), procesadas con **Pillow** (+ `pillow-heif` para fotos de iPhone) | Se reducen de tamaño y se corrige la orientación de las fotos del móvil |
| Identidad | Sin cuentas: al unirse, cada jugador con móvil recibe un token en una cookie | Rápido para una fiesta |
| Administrador | Enlace de administración secreto, generado al crear el regalingo | Solo quien lo creó puede gestionar la partida |
| Pantallas | **Panel del administrador** (controles) separado de una **pantalla de juego** sin controles, para la tele o un proyector; páginas de jugador pensadas para móvil | Lo que se proyecta no debe enseñar los controles del administrador |
| Dependencias | **uv** + `pyproject.toml` + `uv.lock` (Python 3.14) | Se instala sin `sudo`, descarga la versión de Python correcta y fija las versiones exactas: funciona igual en cualquier ordenador |
| Configuración | Variables de entorno `REGALINGO_*` o fichero `.env` | La misma app sirve en el portátil, en otro ordenador o en Docker sin tocar el código |
| Recursos web | Pico.css servido desde el portátil, sin CDN | La partida funciona aunque la Wi-Fi no tenga internet |

**Preparado para Docker:** no se usa Docker por ahora, pero la app está pensada para poder meterla en un contenedor sin cambios: toda la configuración va por variables de entorno, todos los datos están en una sola carpeta (`data/`), escucha en `0.0.0.0` y tiene un endpoint `/salud`. En Docker o en un servidor web hay que fijar `REGALINGO_URL_PUBLICA`, porque la detección automática de la IP no sirve ahí.

**Red:** los jugadores tienen que estar en la **misma Wi-Fi** que el portátil. El QR apunta a `http://<IP-local-del-portátil>:8000/...`. El firewall del portátil tiene que permitir conexiones a ese puerto.

## Modelo de datos

- **Regalingo:** `id`, `nombre`, `codigo` (corto, para la URL de unirse), `admin_token`, `estado` (`inscripcion` → `votacion` → `revelacion` → `premios` → `finalizado`), `regalo_revelando` (el que se muestra en la revelación), `top_n` (5 por defecto), `puntos_acierto` (2), `puntos_dueno_max` (5), `creado_en`
- **Jugador:** `id`, `regalingo_id`, `nombre` (único dentro del regalingo, sin distinguir mayúsculas), `tipo` (`movil` o `papel`), `token` (cookie; nulo en los de papel), `unido_en`
- **Regalo:** `id`, `regalingo_id`, `numero` (nulo en la inscripción; 1..X, asignado al azar al empezar la votación), `foto` y `miniatura` (opcionales), `subido_por` (`admin` o `jugador`), `propietario_id` (nulo hasta que se identifica; único), `revelado` (sí/no)
- **Voto:** `id`, `regalingo_id`, `votante_id`, `regalo_id`, `votado_id` (nulo si es un salto), `es_mio` (sí/no: el jugador ha pulsado "Es el mío"), `introducido_por_admin` (sí/no), `actualizado_en`
  - único por (`votante`, `regalo`): un voto por regalo
  - único por (`votante`, `votado`): cada nombre una sola vez
  - como máximo un "Es el mío" por jugador
- **Trofeo:** `id`, `regalingo_id`, `clave` (del catálogo en `app/trofeos.py`), `jugador_id`, `detalle` (por qué lo ha ganado), `orden` (paso de la ceremonia; los empatados comparten paso)
- En **Regalingo**, `puestos_revelados` y `trofeos_revelados` (por dónde va la ceremonia); en **Jugador**, `cambios_voto` (para la Veleta)
- **Reparto** (tómbola): `id`, `regalingo_id`, `jugador_id`, `premios_podio`, `premios_trofeos`, `orden` (orden en cada ronda), `sacados` (premios ya sacados de la bolsa; avanza de tanda en tanda). Se calcula al entrar en premios, para que no cambie después
- En **Regalingo**: `n_premios` (premios de la tómbola, 0 por defecto), `porcentaje_podio` (60 por defecto), `tombola_empezada` y `resumen_en_pantalla` (pase de resúmenes)

## Tareas

### Fase 0: Base del proyecto
- [x] 0.1 Estructura de carpetas (`app/`, `app/templates/`, `app/static/`, `data/`, `tests/`)
- [x] 0.2 Proyecto con `uv` (`pyproject.toml`, `uv.lock`), `.gitignore` y `.env.example`
- [x] 0.3 App FastAPI mínima con una página de inicio y el endpoint `/salud`
- [x] 0.4 Configuración: puerto, carpeta de datos, URL pública (IP local detectada automáticamente o puesta a mano)
- [x] 0.5 Script `./arrancar.sh` que arranca el servidor en `0.0.0.0` y muestra la dirección para los móviles

### Fase 1: Base de datos
- [x] 1.1 Modelos SQLModel (Regalingo, Jugador, Regalo, Voto, Premio especial) con sus restricciones
- [x] 1.2 Creación de la BD SQLite al arrancar (claves foráneas activadas y modo WAL)
- [x] 1.3 Tests de los modelos y de las restricciones

### Fase 2: Crear y administrar un regalingo
- [x] 2.1 Formulario "Nuevo regalingo" → genera `codigo` y `admin_token`
- [x] 2.2 Página de inicio en el portátil con la lista de regalingos guardados (solo visible desde el propio portátil; en el móvil pide el código para unirse)
- [x] 2.3 Panel de administración (`/admin/<admin_token>`) con la fase actual y el botón para pasar a la siguiente (avisando si no se cumplen las condiciones)
- [x] 2.4 Pantalla de juego (`/pantalla/<codigo>`) sin controles, que se actualiza sola (el contenido de cada fase se completa en las fases siguientes)
- [x] 2.5 QR de unión (`/r/<codigo>`), visible en la pantalla de juego durante la inscripción
- [x] 2.6 Ajustes del regalingo: nombre, `top_n`, valores de puntuación

### Fase 3: Inscripción
- [x] 3.1 Página de unión `/r/<codigo>`: formulario con el nombre → cookie con el token; si ya tiene cookie, entra directamente
- [x] 3.2 Alta de jugadores con papel desde el panel (solo el nombre); editar y borrar jugadores
- [x] 3.3 Impedir nombres duplicados
- [x] 3.4 Alta de regalos por el administrador: subir varias fotos a la vez o añadir regalos sin foto
- [x] 3.5 Alta anónima de su propio regalo por el jugador desde el móvil, con foto (cámara o galería) o sin ella; queda identificado sin mostrar el dueño
- [x] 3.6 Validar el tipo de archivo (JPEG, PNG, WebP, HEIC) y el tamaño máximo; corregir la orientación EXIF, redimensionar (p. ej. máx. 1600 px) y generar miniatura; guardar con nombre UUID y servir desde `/media/...`
- [x] 3.7 Reemplazar, quitar o borrar (el administrador cualquier regalo; el jugador solo el suyo)
- [x] 3.8 Contador "N jugadores · M regalos" en vivo y aviso de lo que falta para poder empezar

### Fase 4: Votación
- [x] 4.1 Al abrir la votación: ordenar los regalos al azar y asignarles su número
- [x] 4.1b Mostrar en el panel la lista para colocar o marcar los regalos de la habitación
- [x] 4.2 Pantalla de juego: cuadrícula con todos los regalos numerados (los que no tienen foto, solo con su número) y la lista de jugadores, para que los de papel puedan apuntar
- [x] 4.3 Votación en el móvil: foto de cada regalo con la lista de nombres; navegación libre adelante y atrás
- [x] 4.4 Cambio sencillo de votos: elegir un nombre ya usado lo mueve a este regalo y deja el otro pendiente; resumen con todos los votos para revisarlos
- [x] 4.5 Botón "Es el mío" en todos los regalos (solo si el jugador no ha añadido el suyo, para no delatar qué regalos añadieron los jugadores)
- [x] 4.6 Indicador de progreso en el móvil ("has votado 5 de 9") y aviso de los regalos pendientes
- [x] 4.7 Cuadro de control del administrador: jugadores × regalos, marcando solo si cada casilla está completa o no (voto o "Es el mío"), sin mostrar a quién se ha votado; el regalo que añadió cada jugador sale como completo para no delatar cuál es
- [x] 4.8 Introducción rápida de votos desde el panel (jugadores en papel o votos que falten): elegir jugador y rellenar un formulario con todos los regalos (número y miniatura) y un desplegable de nombres en cada uno, con la opción "Es el mío", pensado para hacerse rápido con el teclado
- [x] 4.9 Validaciones en el servidor: un voto por regalo, cada nombre una vez, no votarse a sí mismo, un solo "Es el mío", no votar el regalo que añadió uno mismo, solo en estado `votacion`
- [x] 4.10 Cerrar la votación; si faltan votos, pedir confirmación

### Fase 5: Revelación
- [x] 5.1 Pantalla de revelación regalo a regalo, avanzando desde el panel
- [x] 5.2 El dueño se sabe si el regalo lo añadió un jugador o si un solo jugador pulsó "Es el mío"; en ese caso se muestra su nombre. Si no, o si hay conflicto, el administrador pregunta y elige el nombre entre los jugadores que aún no tienen regalo
- [x] 5.3 Al revelar cada regalo, mostrar quién lo acertó y a quién se lo atribuyó cada uno
- [x] 5.4 Los móviles siguen la revelación y cada jugador ve si ha acertado

### Fase 6: Puntuación, trofeos, tómbola y resumen
- [x] 6.1 Módulo de puntuación separado y configurable, con tests de los casos (nadie acierta, uno acierta, varios aciertan, todos aciertan)
- [x] 6.2 Clasificación con empates
- [x] 6.3 Pantalla de podio con los N mejores, revelados de uno en uno (del puesto N al 1)
- [x] 6.4 Catálogo de trofeos especiales, cada uno con su criterio, y reparto: al menos 1 y como mucho 3 por jugador, con comodines
- [x] 6.4b Contar los cambios de voto de cada jugador (para el trofeo Veleta)
- [x] 6.5 Pantalla de entrega de trofeos especiales, uno a uno
- [x] 6.6 Los jugadores ven en el móvil su puntuación y su posición
- [x] 6.7 Número de premios de la tómbola: al crear el regalingo y en los ajustes (0 = sin tómbola)
- [x] 6.8 Módulo de reparto de premios, separado y con tests: se reparten todos, de mayor a menor en el podio y extra por cada trofeo
- [x] 6.9 Tómbola: la pantalla de juego llama a cada jugador con cuántos premios saca; el administrador marca cuándo ha terminado
- [x] 6.10 Resumen final de cada jugador en el móvil, con tarjetas animadas: puesto, aciertos, su regalo, trofeos y premios
- [x] 6.11 Resumen de los jugadores en papel, en la pantalla de juego o en el portátil

### Fase 7: Pulido y puesta en marcha
- [x] 7.1 Revisar el diseño en móvil (jugadores) y en portátil o tele (administrador y pantalla de juego), también en modo oscuro: colores propios con versión oscura, singular y plural («1 punto»), botón propio para elegir fotos con vista previa, espera del podio en el móvil y fase como etiqueta en la pantalla de juego
- [x] 7.2 Tests de extremo a extremo de una partida completa, con jugadores de móvil y de papel
- [x] 7.3 Instrucciones en el README: instalación en Ubuntu, Windows y Mac (lanzadores `arrancar.sh` y `arrancar.bat` que instalan uv solos), arranque, cortafuegos, cómo se juega y problemas frecuentes
- [ ] 7.4 (Opcional) Exportar los resultados y hacer copia de seguridad de la BD
- [ ] 7.5 (Opcional) `Dockerfile` y `compose.yaml`, con la carpeta `data/` como volumen y `REGALINGO_URL_PUBLICA` configurada
- [x] 7.6 Migraciones de la base de datos con Alembic: la app las aplica al arrancar (con copia en `data/copias/` antes de migrar) y aparta las bases de datos de antes de las migraciones. Las restricciones tienen nombre fijo para que SQLite pueda recrear tablas. Cómo crear una migración: ver el README
- [x] 7.7 Recuperar el acceso de un jugador con móvil que cambia de navegador o borra las cookies: desde el panel, «📱 QR de acceso» genera un QR (y enlace) personal de un solo uso. Al abrirlo pide confirmar («¿Eres Ana?») para que las vistas previas de enlaces no lo gasten; al entrar, el jugador recibe un token nuevo y el navegador anterior pierde el acceso. Funciona en cualquier fase
