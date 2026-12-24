# Plan de desarrollo de Regalingo

App web en Python que corre en un portátil, que hace de servidor en la Wi-Fi de casa. El organizador crea un regalingo desde el portátil y sube una foto de cada regalo. Los participantes se unen desde el navegador del móvil escaneando un QR, reclaman su regalo y votan quién ha traído cada uno de los demás.

## Reglas del juego

- **Tantas personas como regalos.** Cada participante trae exactamente un regalo. Si hay X regalos, se pueden unir como máximo X personas, y la votación no se abre hasta que se hayan unido las X y cada una haya reclamado su regalo.
- **Cada nombre se usa una sola vez al votar.** Cada participante reparte los nombres de los otros X − 1 participantes entre los otros X − 1 regalos, sin repetir ninguno. No puede votarse a sí mismo.
- **Las fotos las sube solo el organizador**, normalmente desde el portátil. Los participantes solo ven las fotos.
- **Solo en la Wi-Fi de casa.** No hace falta acceso desde internet.
- **Gana quien más aciertos tenga.** Si hay empate, ganan todos los empatados.
- **El organizador no juega.** Es un papel independiente: sube las fotos, gestiona la partida y ve el progreso y los resultados, pero no trae regalo ni vota. Como no juega, desde su panel puede ver de quién es cada regalo y quién ha votado qué.

## Decisiones técnicas

| Tema | Elección | Motivo |
|---|---|---|
| Backend | **FastAPI** + Uvicorn | Moderno, rápido, buena gestión de subida de ficheros |
| Vistas | Plantillas **Jinja2** renderizadas en el servidor + CSS ligero (Pico.css) | Sin paso de compilación; funciona en cualquier navegador de móvil |
| Base de datos | **SQLite** con **SQLModel**/SQLAlchemy, en `data/regalingo.db` | Un único fichero, sin instalar servidor de BD. Guarda todos los regalingos, no solo la partida en curso |
| QR | Librería `qrcode` | Genera el PNG del QR con la URL para unirse |
| Imágenes | Guardadas en disco (`data/uploads/`), procesadas con **Pillow** | Se reducen de tamaño y se corrige la orientación de las fotos |
| Identidad | Sin cuentas: al unirse, cada participante recibe un token en una cookie | Rápido para una fiesta |
| Organizador | Enlace de administración secreto, generado al crear el regalingo | Solo quien lo creó puede gestionar la partida |
| Diseño | Panel del organizador pensado para portátil; páginas de participantes pensadas para móvil | Cada uno usa un dispositivo distinto |
| Dependencias | `venv` + `requirements.txt` (Python 3.14) | Simple |

**Red:** los participantes tienen que estar en la **misma Wi-Fi** que el portátil. El QR apunta a `http://<IP-local-del-portátil>:8000/...`. El firewall del portátil tiene que permitir conexiones a ese puerto.

## Modelo de datos

- **Regalingo:** `id`, `nombre`, `codigo` (corto, para la URL de unirse), `admin_token`, `estado` (`preparacion` → `inscripcion` → `votacion` → `finalizado`), `creado_en`
- **Regalo:** `id`, `regalingo_id`, `numero` (1..X), `foto` (ruta), `miniatura` (ruta), `descripcion` (opcional), `propietario_id` (participante que lo reclama, nulo hasta entonces; único)
- **Participante:** `id`, `regalingo_id`, `nombre` (único dentro del regalingo), `token` (cookie), `unido_en`
- **Voto:** `id`, `regalingo_id`, `votante_id`, `regalo_id`, `participante_votado_id`
  - único por (`votante`, `regalo`): un voto por regalo
  - único por (`votante`, `participante_votado`): cada nombre se usa una sola vez

## Flujo de la partida

1. **Preparación** (organizador, en el portátil): crea el regalingo y sube las fotos de los X regalos. Mientras está en este estado puede añadir, cambiar o borrar fotos.
2. **Inscripción** (organizador): cierra la lista de regalos y muestra el QR en pantalla. A partir de aquí el número de regalos queda fijo.
3. **Unirse y reclamar** (participantes, en el móvil): escanean el QR, escriben su nombre, reciben su cookie y eligen en secreto cuál es su regalo. Un regalo solo puede tener un propietario y se admiten como máximo X participantes.
4. **Votar**: cuando están los X participantes y los X regalos reclamados, el organizador abre la votación. Cada participante asigna un nombre distinto a cada uno de los otros X − 1 regalos.
5. **Cerrar y revelar** (organizador): cierra la votación y se calculan los aciertos. La pantalla de resultados muestra la clasificación, el ganador o ganadores, y de quién era cada regalo.

## Tareas

### Fase 0: Base del proyecto
- [ ] 0.1 Estructura de carpetas (`app/`, `app/templates/`, `app/static/`, `data/`, `tests/`)
- [ ] 0.2 `requirements.txt` y `.gitignore` (venv, `data/`, `__pycache__`)
- [ ] 0.3 App FastAPI mínima con una página de inicio
- [ ] 0.4 Configuración: puerto, carpeta de datos, IP local (detectada automáticamente o puesta a mano)
- [ ] 0.5 Script o comando para arrancar el servidor escuchando en `0.0.0.0`

### Fase 1: Base de datos
- [ ] 1.1 Modelos SQLModel (Regalingo, Regalo, Participante, Voto) con sus restricciones de unicidad
- [ ] 1.2 Creación de la BD SQLite al arrancar
- [ ] 1.3 Tests básicos de los modelos y de las restricciones

### Fase 2: Crear y gestionar un regalingo (organizador)
- [ ] 2.1 Formulario "Nuevo regalingo" → genera `codigo` y `admin_token`
- [ ] 2.2 Página de inicio en el portátil con la lista de regalingos guardados en la BD (solo visible desde el propio portátil, `localhost`)
- [ ] 2.3 Panel de administración (`/admin/<admin_token>`)
- [ ] 2.4 Generar y mostrar el QR de unión (`/r/<codigo>`), con opción de verlo a pantalla completa
- [ ] 2.5 Ver la lista de participantes, qué regalo ha reclamado cada uno y cómo van los votos, en tiempo casi real (refresco periódico)
- [ ] 2.6 Cambiar de estado: abrir la inscripción, abrir la votación (solo si están los X participantes y todos los regalos reclamados) y cerrarla

### Fase 3: Subida de imágenes (organizador)
- [ ] 3.1 Subir una o varias fotos de regalos a la vez desde el panel
- [ ] 3.2 Validar el tipo de archivo (JPEG, PNG, WebP; HEIC de iPhone si se puede con `pillow-heif`) y el tamaño máximo
- [ ] 3.3 Procesar con Pillow: corregir la orientación EXIF, redimensionar (p. ej. máx. 1600 px) y generar miniatura
- [ ] 3.4 Guardar con un nombre aleatorio (UUID) y servir desde `/media/...`
- [ ] 3.5 Borrar o reemplazar la foto de un regalo y editar su descripción (solo en `preparacion`)

### Fase 4: Participantes
- [ ] 4.1 Página de unión `/r/<codigo>`: formulario con el nombre → cookie con el token
- [ ] 4.2 Impedir nombres duplicados dentro del mismo regalingo
- [ ] 4.3 Si ya tiene cookie, entra directamente a su página
- [ ] 4.4 No admitir más participantes que regalos, ni unirse fuera del estado `inscripcion`

### Fase 5: Reclamar regalo y votar
- [ ] 5.1 Galería de regalos con foto; el participante marca cuál es el suyo (con confirmación). Los regalos ya reclamados no se pueden elegir
- [ ] 5.2 Pantalla de votación: para cada uno de los otros regalos, un desplegable con los nombres de los demás; los nombres ya usados desaparecen de los otros desplegables
- [ ] 5.3 Validaciones en el servidor: no votar su propio regalo, no votarse a sí mismo, un voto por regalo, cada nombre una sola vez, solo en estado `votacion`
- [ ] 5.4 Permitir cambiar los votos hasta que se cierre la votación
- [ ] 5.5 Indicador de progreso ("has votado 5 de 9")

### Fase 6: Resultados
- [ ] 6.1 Calcular los aciertos de cada participante
- [ ] 6.2 Clasificación con empates (varios ganadores)
- [ ] 6.3 Pantalla de revelación en el portátil: cada regalo con la foto y su dueño (posibilidad de revelarlos uno a uno)
- [ ] 6.4 Los participantes ven los resultados en su móvil

### Fase 7: Pulido y puesta en marcha
- [ ] 7.1 Revisar el diseño en móvil (participantes) y en portátil (organizador)
- [ ] 7.2 Tests de extremo a extremo del flujo completo (cliente de pruebas de FastAPI)
- [ ] 7.3 Instrucciones en el README: instalación, arranque, firewall, misma Wi-Fi
- [ ] 7.4 (Opcional) Exportar los resultados y hacer copia de seguridad de la BD
