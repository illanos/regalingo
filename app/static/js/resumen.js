// Resumen final: tarjetas que se pasan deslizando (o con los botones).
// Al aparecer cada tarjeta se animan sus elementos, las cifras cuentan desde
// 0 y, si toca, cae confeti. Sin JavaScript, las tarjetas se ven igual.

const carrusel = document.getElementById("diapositivas");
const diapos = [...carrusel.querySelectorAll(".diapo")];
const puntos = document.querySelector(".puntos-diapo");
const sinMovimiento = matchMedia("(prefers-reduced-motion: reduce)").matches;

document.body.classList.add("con-js");

diapos.forEach(() => puntos.appendChild(document.createElement("span")));

function ir(diapo) {
  diapo.scrollIntoView({ behavior: sinMovimiento ? "auto" : "smooth", inline: "start", block: "nearest" });
}

carrusel.addEventListener("click", (evento) => {
  const diapo = evento.target.closest(".diapo");
  if (evento.target.closest(".siguiente")) {
    const siguiente = diapos[diapos.indexOf(diapo) + 1];
    if (siguiente) ir(siguiente);
  } else if (evento.target.closest(".volver-a-ver")) {
    diapos.forEach((d) => d.classList.remove("visible"));
    ir(diapos[0]);
  }
});

document.addEventListener("keydown", (evento) => {
  const actual = diapos.findIndex((d) => d.classList.contains("actual"));
  if (evento.key === "ArrowRight" && diapos[actual + 1]) ir(diapos[actual + 1]);
  if (evento.key === "ArrowLeft" && diapos[actual - 1]) ir(diapos[actual - 1]);
});

function contar(elemento) {
  const fin = Number(elemento.dataset.contar);
  if (sinMovimiento || !fin) {
    elemento.textContent = fin;
    return;
  }
  const inicio = performance.now();
  const duracion = Math.min(1500, 300 + fin * 60);
  const paso = (ahora) => {
    const avance = Math.min(1, (ahora - inicio) / duracion);
    elemento.textContent = Math.round(fin * (1 - Math.pow(1 - avance, 3)));
    if (avance < 1) requestAnimationFrame(paso);
  };
  elemento.textContent = 0;
  requestAnimationFrame(paso);
}

function confeti(diapo) {
  if (sinMovimiento) return;
  const piezas = ["🎉", "✨", "🎊", "⭐", "🎁"];
  for (let i = 0; i < 28; i++) {
    const pieza = document.createElement("span");
    pieza.className = "confeti";
    pieza.textContent = piezas[i % piezas.length];
    pieza.style.left = `${Math.random() * 100}%`;
    pieza.style.animationDelay = `${Math.random() * 0.8}s`;
    pieza.style.animationDuration = `${2 + Math.random() * 1.5}s`;
    diapo.appendChild(pieza);
    pieza.addEventListener("animationend", () => pieza.remove());
  }
}

const observador = new IntersectionObserver(
  (entradas) => {
    for (const entrada of entradas) {
      if (!entrada.isIntersecting) continue;
      const diapo = entrada.target;
      diapos.forEach((d, i) => {
        d.classList.toggle("actual", d === diapo);
        puntos.children[i].classList.toggle("activo", d === diapo);
      });
      if (diapo.classList.contains("visible")) continue;
      diapo.classList.add("visible");
      diapo.querySelectorAll("[data-contar]").forEach(contar);
      if (diapo.hasAttribute("data-confeti")) confeti(diapo);
    }
  },
  { root: carrusel, threshold: 0.6 },
);
diapos.forEach((d) => observador.observe(d));
