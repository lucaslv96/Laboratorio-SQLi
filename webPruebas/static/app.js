"use strict";
const plantillas = JSON.parse(document.getElementById("plantillas").textContent);
const selector = document.getElementById("version");
const etiqueta = version => version === "vulnerables" ? "Vulnerable" : "Corregida";
const formularios = [...document.querySelectorAll("form[data-caso]")];

function guardarVersion() {
  try { sessionStorage.setItem("sqli-laboratorio", JSON.stringify({version: selector.value})); }
  catch (_) { /* La página funciona aunque el navegador desactive el almacenamiento. */ }
}

function actualizarVersion() {
  const version = selector.value;
  const activa = document.getElementById("activa");
  activa.textContent = `Versión activa: ${etiqueta(version)}`;
  activa.classList.toggle("corregida", version === "corregidas");
  for (const form of formularios) {
    const tarjeta = form.closest("article");
    form.action = `/consultas/${version}/${form.dataset.caso}`;
    tarjeta.querySelector(".plantilla code").textContent = plantillas[version][form.dataset.caso];
    tarjeta.querySelector(".archivo").textContent = `consultas/${version}/${form.dataset.caso}.sql`;
    const esperado = tarjeta.querySelector(".resultado-esperado");
    esperado.textContent = `Resultado esperado · versión ${etiqueta(version)}: ${esperado.dataset[version]}`;
  }
  guardarVersion();
}

// Una URL convencional o un POST conserva la versión indicada por el servidor.
if (window.location.pathname === "/") {
  try {
    const anterior = JSON.parse(sessionStorage.getItem("sqli-laboratorio") || "null");
    if (anterior && Object.hasOwn(plantillas, anterior.version)) selector.value = anterior.version;
  } catch (_) { /* Ignorar un estado de sesión no válido. */ }
}
selector.addEventListener("change", actualizarVersion);
actualizarVersion();

async function comprobarBaseDatos() {
  const boton = document.getElementById("comprobar-bd");
  const estado = document.getElementById("estado-bd");
  boton.disabled = true;
  estado.textContent = "Comprobando…";
  try {
    const peticion = await fetch("/api/estado", {cache: "no-store"});
    const datos = await peticion.json();
    estado.textContent = datos.mensaje;
    if (datos.disponible) {
      estado.textContent += " " + Object.entries(datos.tablas)
        .map(([tabla, total]) => `${tabla}: ${total}`).join(" · ");
    }
  } catch (_) {
    estado.textContent = "No se pudo contactar con la aplicación.";
  } finally { boton.disabled = false; }
}

document.getElementById("comprobar-bd").addEventListener("click", comprobarBaseDatos);
comprobarBaseDatos();

const historial = [];
function guardarResultado(datos) {
  // Copia de la respuesta: cambiar entrada o selector no altera lo ya obtenido.
  historial.push(JSON.parse(JSON.stringify(datos)));
  document.getElementById("total-resultados").textContent = `${historial.length} resultados guardados.`;
  document.getElementById("exportar-json").disabled = false;
  document.getElementById("exportar-csv").disabled = false;
}

for (const formato of ["json", "csv"]) {
  document.getElementById(`exportar-${formato}`).addEventListener("click", () => {
    const contenido = formato === "json"
      ? ExportacionSQLi.aJSON(historial) : ExportacionSQLi.aCSV(historial);
    const blob = new Blob([contenido], {
      type: formato === "json" ? "application/json;charset=utf-8" : "text/csv;charset=utf-8"
    });
    const url = URL.createObjectURL(blob);
    const enlace = document.createElement("a");
    enlace.href = url;
    enlace.download = `resultados-sqli-${Date.now()}.${formato}`;
    document.body.append(enlace);
    enlace.click();
    enlace.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
}
const inicial = JSON.parse(document.getElementById("resultado-inicial").textContent);
if (inicial) guardarResultado(inicial);

for (const form of formularios) {
  const tarjeta = form.closest("article");
  tarjeta.querySelector(".usar-sugerencia").addEventListener("click", () => {
    form.elements.entrada.value = tarjeta.querySelector(".entrada-sugerida").textContent;
    form.elements.entrada.focus();
  });
  form.addEventListener("submit", async event => {
    event.preventDefault();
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
    tarjeta.querySelector(".aviso").textContent = "";
    tarjeta.querySelector(".ejecucion").hidden = true;
    tarjeta.querySelector(".medicion").textContent = "";
    try {
      const peticion = await fetch("/api/ejecutar", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({version, caso: form.dataset.caso, entrada})
      });
      const datos = await peticion.json();
      if (!peticion.ok && !datos.sql) {
        throw new Error(datos.mensaje || "No se pudo procesar la petición.");
      }
      guardarResultado({...datos, estado_http: peticion.status});
      tarjeta.querySelector(".medicion").textContent =
        `${datos.fecha} · ${etiqueta(datos.version)} · HTTP ${peticion.status} · ${datos.tiempo_ms} ms`;
      mensaje.textContent = datos.mensaje;
      respuesta.classList.toggle("error", Boolean(datos.error));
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
    } finally {
      boton.disabled = false;
    }
  });
}
