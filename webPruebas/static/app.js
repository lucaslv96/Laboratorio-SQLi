"use strict";
const plantillas = JSON.parse(document.getElementById("plantillas").textContent);
const selector = document.getElementById("version");
const etiqueta = version => version === "vulnerables" ? "Vulnerable" : "Corregida";
const formularios = [...document.querySelectorAll("form[data-caso]")];

function guardar() {
  const entradas = Object.fromEntries(formularios.map(f => [f.dataset.caso, f.elements.entrada.value]));
  try { sessionStorage.setItem("sqli-laboratorio", JSON.stringify({version: selector.value, entradas})); }
  catch (_) { /* La página funciona aunque el navegador desactive el almacenamiento. */ }
}

function actualizarVersion() {
  const version = selector.value;
  const activa = document.getElementById("activa");
  activa.textContent = `Versión activa: ${etiqueta(version)}`;
  activa.classList.toggle("corregida", version === "corregidas");
  for (const form of formularios) {
    const tarjeta = form.closest("article");
    tarjeta.querySelector("details:not(.ejecucion) code").textContent = plantillas[version][form.dataset.caso];
    tarjeta.querySelector(".archivo").textContent = `consultas/${version}/${form.dataset.caso}.sql`;
    // Los resultados anteriores conservan la versión en que se ejecutaron.
  }
  guardar();
}

try {
  const anterior = JSON.parse(sessionStorage.getItem("sqli-laboratorio") || "null");
  if (anterior && Object.hasOwn(plantillas, anterior.version)) {
    selector.value = anterior.version;
    for (const form of formularios) {
      if (typeof anterior.entradas?.[form.dataset.caso] === "string") {
        form.elements.entrada.value = anterior.entradas[form.dataset.caso];
      }
    }
  }
} catch (_) { /* Ignorar un estado de sesión no válido. */ }
selector.addEventListener("change", actualizarVersion);
actualizarVersion();

document.getElementById("comprobar-bd").addEventListener("click", async event => {
  const boton = event.currentTarget;
  const estado = document.getElementById("estado-bd");
  boton.disabled = true;
  estado.textContent = "Comprobando…";
  try {
    const peticion = await fetch("/api/estado");
    const datos = await peticion.json();
    estado.textContent = datos.mensaje;
    if (datos.disponible) {
      estado.textContent += " " + Object.entries(datos.tablas)
        .map(([tabla, total]) => `${tabla}: ${total}`).join(" · ");
    }
  } catch (_) {
    estado.textContent = "No se pudo contactar con la aplicación.";
  } finally { boton.disabled = false; }
});

for (const form of formularios) {
  form.addEventListener("input", guardar);
  form.addEventListener("submit", async event => {
    event.preventDefault();
    guardar();
    const tarjeta = form.closest("article");
    const respuesta = tarjeta.querySelector(".respuesta");
    const mensaje = tarjeta.querySelector(".mensaje");
    const resultados = tarjeta.querySelector(".resultados");
    const version = selector.value;
    const entrada = form.elements.entrada.value;
    const boton = form.querySelector("button");
    boton.disabled = true;
    mensaje.textContent = "Ejecutando…";
    resultados.replaceChildren();
    respuesta.classList.remove("error");
    tarjeta.querySelector(".tiempo").textContent = "Tiempo de ejecución: —";
    tarjeta.querySelector(".aviso").textContent = "";
    tarjeta.querySelector(".origen-resultado").textContent = "";
    tarjeta.querySelector(".ejecucion").hidden = true;
    try {
      const peticion = await fetch("/api/ejecutar", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({version, caso: form.dataset.caso, entrada})
      });
      const datos = await peticion.json();
      if (!peticion.ok && !datos.sql) {
        throw new Error(datos.mensaje || "No se pudo procesar la petición.");
      }
      mensaje.textContent = datos.mensaje;
      respuesta.classList.toggle("error", Boolean(datos.error));
      tarjeta.querySelector(".tiempo").textContent = `Tiempo de ejecución: ${datos.tiempo_ms.toFixed(2)} ms`;
      tarjeta.querySelector(".origen-resultado").textContent = `Resultado de la versión ${etiqueta(datos.version)} · entrada: ${entrada}`;
      tarjeta.querySelector(".aviso").textContent = datos.aviso || "";
      tarjeta.querySelector(".sql-ejecutado").textContent = datos.sql;
      tarjeta.querySelector(".parametros").textContent = datos.parametros === null
        ? "Sin parámetros: la entrada se ha incorporado al SQL."
        : `Parámetros separados: ${JSON.stringify(datos.parametros)}`;
      tarjeta.querySelector(".ejecucion").hidden = false;
      if (datos.filas.length) {
        const tabla = document.createElement("table");
        const filaCabecera = tabla.createTHead().insertRow();
        for (const nombre of datos.columnas) {
          const celda = document.createElement("th");
          celda.scope = "col";
          celda.textContent = nombre;
          filaCabecera.append(celda);
        }
        const cuerpo = tabla.createTBody();
        for (const fila of datos.filas) {
          const tr = cuerpo.insertRow();
          for (const valor of fila) tr.insertCell().textContent = valor ?? "NULL";
        }
        resultados.append(tabla);
      }
    } catch (error) {
      mensaje.textContent = error.message;
      respuesta.classList.add("error");
    } finally { boton.disabled = false; }
  });
}
