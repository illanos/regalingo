// Los avisos llegan en la dirección (?aviso=...). Una vez mostrados, se quitan
// de la dirección para que no se repitan al recargar ni al refrescar.
const direccion = new URL(location.href);
if (direccion.searchParams.has("aviso")) {
  direccion.searchParams.delete("aviso");
  history.replaceState(null, "", direccion);
}

// Actualiza solo las zonas marcadas con data-refresco="<segundos>" sin recargar
// la página: pide la misma página al servidor y cambia el contenido de esa zona
// si ha cambiado. No refresca mientras el usuario está usando algo de esa zona
// (escribiendo, con una casilla marcada o con una foto elegida sin enviar).

function enUso(zona) {
  if (zona.contains(document.activeElement) && document.activeElement !== document.body) return true;
  return [...zona.querySelectorAll("input, textarea, select")].some((campo) => {
    if (campo.type === "file") return campo.files.length > 0;
    if (campo.type === "checkbox" || campo.type === "radio") return campo.checked !== campo.defaultChecked;
    if (campo.tagName === "SELECT") return [...campo.options].some((o) => o.selected !== o.defaultSelected);
    return campo.value !== campo.defaultValue;
  });
}

// Los avisos puntuales (data-aviso, p. ej. «¡Has votado todos los regalos!») hablan
// de cómo estaba la partida al cargar la página. Si la partida cambia (por ejemplo,
// de fase), ya no valen: se quitan, pero no antes de dejar tiempo para leerlos.
const cargada = Date.now();
const LECTURA_MS = 8000;

function quitarAvisos() {
  const quitar = () => document.querySelectorAll("[data-aviso]").forEach((aviso) => aviso.remove());
  const falta = LECTURA_MS - (Date.now() - cargada);
  if (falta > 0) setTimeout(quitar, falta);
  else quitar();
}

document.querySelectorAll("[data-refresco]").forEach((zona) => {
  const ms = Number(zona.dataset.refresco) * 1000;
  setInterval(async () => {
    if (enUso(zona)) return;
    try {
      const respuesta = await fetch(location.href, { cache: "no-store" });
      if (!respuesta.ok) return;
      const pagina = new DOMParser().parseFromString(await respuesta.text(), "text/html");
      const nueva = pagina.getElementById(zona.id);
      if (nueva && nueva.innerHTML !== zona.innerHTML) {
        zona.innerHTML = nueva.innerHTML;
        quitarAvisos();
      }
    } catch {
      // Sin conexión momentánea: se reintenta en el siguiente ciclo.
    }
  }, ms);
});

// Botones con data-confirmar="mensaje": piden confirmación antes de enviar.
document.addEventListener("submit", (evento) => {
  const boton = evento.submitter;
  const mensaje = boton?.dataset.confirmar ?? evento.target.dataset.confirmar;
  if (mensaje && !confirm(mensaje)) evento.preventDefault();
});

// Botón para elegir fotos (label.elegir-archivo): muestra qué se ha elegido y,
// si es una sola foto y hay sitio para ello, una vista previa.
document.addEventListener("change", (evento) => {
  const campo = evento.target;
  const caja = campo.closest && campo.closest(".elegir-archivo");
  if (!caja || campo.type !== "file") return;
  const nombre = caja.querySelector(".nombre-archivo");
  const previa = caja.querySelector(".vista-previa");
  const n = campo.files.length;
  if (nombre) {
    if (!nombre.dataset.inicial) nombre.dataset.inicial = nombre.textContent;
    nombre.textContent = n === 0 ? nombre.dataset.inicial : n === 1 ? campo.files[0].name : `${n} fotos elegidas`;
  }
  if (previa) {
    if (previa.src) URL.revokeObjectURL(previa.src);
    previa.hidden = n !== 1;
    if (n === 1) previa.src = URL.createObjectURL(campo.files[0]);
  }
});
