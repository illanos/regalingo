// Actualiza solo las zonas marcadas con data-refresco="<segundos>" sin recargar
// la página: pide la misma página al servidor y cambia el contenido de esa zona
// si ha cambiado. No refresca mientras el usuario está usando algo de esa zona.
document.querySelectorAll("[data-refresco]").forEach((zona) => {
  const ms = Number(zona.dataset.refresco) * 1000;
  setInterval(async () => {
    if (zona.contains(document.activeElement)) return;
    try {
      const respuesta = await fetch(location.href, { cache: "no-store" });
      if (!respuesta.ok) return;
      const pagina = new DOMParser().parseFromString(await respuesta.text(), "text/html");
      const nueva = pagina.getElementById(zona.id);
      if (nueva && nueva.innerHTML !== zona.innerHTML) zona.innerHTML = nueva.innerHTML;
    } catch {
      // Sin conexión momentánea: se reintenta en el siguiente ciclo.
    }
  }, ms);
});
