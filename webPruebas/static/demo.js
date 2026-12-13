"use strict";
// Página de demostración: lanza la misma entrada contra las dos versiones y las
// muestra lado a lado. Todo el texto se inserta con textContent (sin innerHTML).
const ataques = JSON.parse(document.getElementById("ataques").textContent);
const versiones = JSON.parse(document.getElementById("versiones").textContent);
const porId = Object.fromEntries(ataques.map(a => [a.id, a]));
const botones = [...document.querySelectorAll("button.ataque")];
const formulario = document.getElementById("formulario");
const campoCaso = document.getElementById("caso");
const campoEntrada = document.getElementById("entrada");
let seleccionado = null;

function elemento(etiqueta, texto, clase) {
  const nodo = document.createElement(etiqueta);
  if (texto !== undefined) nodo.textContent = texto;
  if (clase) nodo.className = clase;
  return nodo;
}

function seleccionar(id) {
  seleccionado = porId[id] || null;
  for (const boton of botones) boton.setAttribute("aria-pressed", String(boton.dataset.id === id));
  if (!seleccionado) return;
  document.getElementById("ficha-tecnica").textContent = seleccionado.tecnica;
  document.getElementById("ficha-titulo").textContent = seleccionado.titulo;
  document.getElementById("ficha-objetivo").textContent = seleccionado.objetivo;
  campoCaso.value = seleccionado.caso;
  campoEntrada.value = seleccionado.entrada;
  history.replaceState(null, "", `#${id}`);
}

// En la vulnerable se resalta la entrada dentro del SQL; en la corregida, el marcador %s.
function pintarSql(codigo, datos) {
  codigo.replaceChildren();
  if (datos.parametros === null) {
    const [antes, ...resto] = datos.plantilla.split("{{entrada}}");
    codigo.append(antes);
    for (const trozo of resto) codigo.append(elemento("mark", datos.entrada, "inyectado"), trozo);
  } else {
    const partes = datos.sql.split("%s");
    partes.forEach((trozo, i) => {
      codigo.append(trozo);
      if (i < partes.length - 1) codigo.append(elemento("mark", "%s", "parametro"));
    });
  }
}

function pintarTabla(contenedor, datos) {
  contenedor.replaceChildren();
  if (!datos.filas || !datos.filas.length) return;
  const tabla = elemento("table");
  const cabecera = elemento("tr");
  for (const nombre of datos.columnas) cabecera.append(elemento("th", nombre));
  tabla.append(elemento("thead"));
  tabla.tHead.append(cabecera);
  const cuerpo = elemento("tbody");
  for (const fila of datos.filas) {
    const tr = elemento("tr");
    for (const valor of fila) tr.append(elemento("td", valor === null ? "NULL" : valor));
    cuerpo.append(tr);
  }
  tabla.append(cuerpo);
  contenedor.append(tabla);
}

function textoVeredicto(datos, ataque) {
  if (datos.comprometida) return ["Inyección con éxito", "exito"];
  if (ataque && datos.version === "vulnerables" && !ataque.esperado_vulnerable) {
    return ["Bloqueada por defensa en profundidad", "parcial"];
  }
  return ["Inyección bloqueada", "bloqueada"];
}

function pintar(respuesta) {
  const ataque = respuesta.ataque;
  for (const version of versiones) {
    const datos = respuesta.resultados[version];
    const columna = document.querySelector(`.columna[data-version="${version}"]`);
    pintarSql(columna.querySelector(".sql code"), datos);
    columna.querySelector(".parametros").textContent = datos.parametros === null
      ? "Sin parámetros: la entrada ya forma parte del texto SQL."
      : `Parámetros enviados por separado: ${JSON.stringify(datos.parametros)}`;
    const caja = columna.querySelector(".respuesta");
    caja.classList.toggle("error", Boolean(datos.error));
    columna.querySelector(".mensaje").textContent = datos.mensaje;
    columna.querySelector(".medicion").textContent =
      `HTTP ${datos.estado_http} · ${datos.tiempo_ms} ms · ${datos.filas.length} filas`;
    pintarTabla(columna.querySelector(".tabla"), datos);
    const veredicto = columna.querySelector(".veredicto");
    veredicto.hidden = !("comprometida" in datos);
    if (!veredicto.hidden) {
      const [texto, clase] = textoVeredicto(datos, ataque);
      veredicto.textContent = texto;
      veredicto.className = `veredicto ${clase}`;
    }
    columna.querySelector(".explicacion").textContent = ataque ? ataque[version === "vulnerables" ? "vulnerable" : "corregida"] : "";
  }
}

async function lanzar(cuerpo) {
  const peticion = await fetch("/api/demo", {
    method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(cuerpo),
  });
  const datos = await peticion.json();
  if (!peticion.ok) throw new Error(datos.mensaje || `HTTP ${peticion.status}`);
  return datos;
}

async function enviarFormulario(evento) {
  evento.preventDefault();
  const boton = formulario.querySelector("button[type=submit]");
  boton.disabled = true;
  try {
    const cuerpo = {caso: campoCaso.value, entrada: campoEntrada.value};
    if (seleccionado) cuerpo.ataque = seleccionado.id;
    pintar(await lanzar(cuerpo));
  } catch (error) {
    document.querySelectorAll(".columna .mensaje").forEach(p => { p.textContent = `Error: ${error.message}`; });
  } finally { boton.disabled = false; }
}

async function lanzarTodos() {
  const boton = document.getElementById("lanzar-todos");
  const resumen = document.getElementById("resumen");
  const cuerpo = resumen.querySelector("tbody");
  boton.disabled = true;
  cuerpo.replaceChildren();
  resumen.hidden = false;
  try {
    for (const ataque of ataques) {
      seleccionar(ataque.id);
      const respuesta = await lanzar({ataque: ataque.id});
      pintar(respuesta);
      const fila = elemento("tr");
      fila.append(elemento("td", ataque.titulo), elemento("td", ataque.tecnica));
      for (const version of versiones) {
        const [texto, clase] = textoVeredicto(respuesta.resultados[version], ataque);
        const celda = elemento("td");
        celda.append(elemento("span", texto, `veredicto ${clase}`));
        fila.append(celda);
      }
      cuerpo.append(fila);
    }
  } finally { boton.disabled = false; }
}

for (const boton of botones) {
  boton.addEventListener("click", () => {
    seleccionar(boton.dataset.id);
    formulario.requestSubmit();
  });
}
campoEntrada.addEventListener("input", () => {
  if (seleccionado && campoEntrada.value !== seleccionado.entrada) {
    document.getElementById("ficha-titulo").textContent = "Entrada personalizada";
    document.getElementById("ficha-objetivo").textContent = "Partiendo de: " + seleccionado.titulo;
  }
});
formulario.addEventListener("submit", enviarFormulario);
document.getElementById("lanzar-todos").addEventListener("click", lanzarTodos);
seleccionar(porId[location.hash.slice(1)] ? location.hash.slice(1) : ataques[0].id);
formulario.requestSubmit();
