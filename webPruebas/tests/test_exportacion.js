"use strict";
// Dobles de DOM y HTTP: estas pruebas no abren sockets ni consultan MySQL.
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {join} = require("node:path");
const vm = require("node:vm");
const fuente = nombre => readFileSync(join(__dirname, "..", "static", nombre), "utf8");

function entorno(inicial = null, {versiones = ["vulnerables", "corregidas"], anterior = null} = {}) {
  const elementos = new Map();
  function elemento() {
    const hijos = new Map();
    return {
      textContent: "", value: "", dataset: {}, disabled: false, eventos: {},
      classList: {toggle() {}, remove() {}, add() {}},
      addEventListener(tipo, fn) { this.eventos[tipo] = fn; },
      querySelector(clave) {
        if (!hijos.has(clave)) hijos.set(clave, elemento());
        return hijos.get(clave);
      },
      replaceChildren() {}, append() {}, remove() {}, click() {}, focus() {},
      createTHead: elemento, createTBody: elemento, insertRow: elemento, insertCell: elemento
    };
  }
  const porId = id => {
    if (!elementos.has(id)) elementos.set(id, elemento());
    return elementos.get(id);
  };
  const form = elemento();
  const tarjeta = elemento();
  form.dataset.caso = "booleana";
  form.elements = {entrada: elemento()};
  form.closest = () => tarjeta;
  porId("plantillas").textContent = JSON.stringify(Object.fromEntries(
    versiones.map(v => [v, {booleana: v === "vulnerables" ? "SELECT 1" : "SELECT %s"}])
  ));
  porId("version").value = versiones[0];
  porId("resultado-inicial").textContent = JSON.stringify(inicial);
  const peticiones = [];
  const descargas = [];
  const contexto = vm.createContext({
    document: {getElementById: porId, querySelectorAll: () => [form],
      createElement: elemento, body: elemento()},
    window: {location: {pathname: anterior ? "/" : `/consultas/${versiones[0]}/booleana`}},
    sessionStorage: {getItem: () => JSON.stringify(anterior), setItem() {}},
    Blob, URL: {createObjectURL(blob) { descargas.push(blob); return "blob:prueba"; }, revokeObjectURL() {}},
    setTimeout: fn => fn(),
    fetch: async (url, opciones) => {
      peticiones.push({url, opciones});
      if (url === "/api/estado") return {json: async () => ({disponible: false, mensaje: "Sin comprobar"})};
      return contexto.respuesta;
    }
  });
  vm.runInContext(fuente("exportacion.js"), contexto);
  vm.runInContext(fuente("app.js"), contexto);
  return {contexto, porId, form, tarjeta, peticiones, descargas};
}

const resultado = {
  fecha: "2026-12-02T10:00:00+00:00", caso: "booleana", version: "vulnerables",
  entrada: "  á,\"dato\"\n ", sql: "SELECT 1", parametros: null,
  mensaje: "Registrado.", columnas: [], filas: [], estado_http: 200, tiempo_ms: 12.5
};

// Analizar el CSV real, incluidas las celdas que contienen comillas y CRLF.
function leerCSV(texto) {
  const filas = [];
  let fila = [], celda = "", entreComillas = false;
  for (let i = 0; i < texto.length; i++) {
    const c = texto[i];
    if (c === '"') {
      if (entreComillas && texto[i + 1] === '"') { celda += '"'; i++; }
      else entreComillas = !entreComillas;
    } else if (!entreComillas && (c === "," || c === "\r")) {
      fila.push(celda); celda = "";
      if (c === "\r") {
        assert.equal(texto[++i], "\n");
        filas.push(fila); fila = [];
      }
    } else celda += c;
  }
  assert.equal(entreComillas, false);
  assert.deepEqual(fila, []);
  return filas;
}

test("JSON conserva todos los valores y CSV escapa comas, comillas y saltos", () => {
  const {contexto} = entorno();
  const exportar = contexto.ExportacionSQLi;
  assert.deepEqual(JSON.parse(exportar.aJSON([resultado])), [resultado]);
  const csv = exportar.aCSV([resultado]);
  assert.ok(csv.startsWith('"fecha","caso","version","entrada","sql","parametros"'));
  assert.ok(csv.includes('"  á,""dato""\n "'));
  assert.ok(csv.endsWith('"null","Registrado.","[]","[]","200","12.5","",""\r\n'));
  const corregido = {...resultado, parametros: [resultado.entrada], filas: [["á", null]]};
  assert.deepEqual(JSON.parse(exportar.aJSON([corregido])), [corregido]);
  assert.ok(exportar.aCSV([corregido]).includes('"[[""á"",null]]"'));
});

test("exportar no repite peticiones; conserva la ejecución tras cambiar de versión y entrada", async () => {
  const {contexto, porId, form, tarjeta, peticiones, descargas} = entorno();
  const datos = structuredClone(resultado);
  contexto.respuesta = {ok: true, status: 200, json: async () => datos};
  form.elements.entrada.value = datos.entrada;
  await form.eventos.submit({preventDefault() {}});
  assert.equal(peticiones.length, 2); // Estado y envío manual; nada más.
  assert.equal(JSON.parse(peticiones[1].opciones.body).entrada, resultado.entrada);
  assert.ok(tarjeta.querySelector(".medicion").textContent.includes("12.5 ms"));
  porId("version").value = "corregidas";
  porId("version").eventos.change();
  form.elements.entrada.value = "otro valor";
  datos.entrada = "mutación posterior";
  assert.equal(form.action, "/consultas/corregidas/booleana");
  porId("exportar-json").eventos.click();
  porId("exportar-csv").eventos.click();
  assert.equal(peticiones.length, 2);
  assert.deepEqual(JSON.parse(await descargas[0].text()), [resultado]);
  assert.ok((await descargas[1].text()).includes('"  á,""dato""\n "'));
});

test("respuesta de POST HTML se puede exportar sin repetir su consulta", async () => {
  const {porId, peticiones, descargas} = entorno(resultado);
  porId("exportar-json").eventos.click();
  assert.deepEqual(JSON.parse(await descargas[0].text()), [resultado]);
  assert.deepEqual(peticiones.map(p => p.url), ["/api/estado"]);
});

test("guarda una respuesta HTTP 503; un fallo de transporte no inventa un resultado", async () => {
  const {contexto, porId, form, peticiones, descargas} = entorno();
  const fallo = {...resultado, estado_http: 503, error: true, mensaje: "Base de datos no disponible."};
  contexto.respuesta = {ok: false, status: 503, json: async () => fallo};
  await form.eventos.submit({preventDefault() {}});
  contexto.respuesta = {json: async () => { throw new Error("Sin respuesta"); }};
  await form.eventos.submit({preventDefault() {}});
  porId("exportar-json").eventos.click();
  assert.deepEqual(JSON.parse(await descargas[0].text()), [fallo]);
  assert.equal(peticiones.length, 3);
});

test("CSV permite recuperar exactamente todas las celdas, filas, tipos JSON y errores", () => {
  const {contexto} = entorno();
  const registros = [resultado, {...resultado, version: "corregidas",
    entrada: " =texto con ñ, comillas \" y CRLF\r\n ",
    sql: "SELECT nombre, precio WHERE categoria = %s;",
    parametros: ["  O'Reilly %s \\ _\r\n"], columnas: ["nombre", "precio", "extra"],
    filas: [["á,\"\r\n", "29.90", null], ["", "0.00", "NULL"]]},
  {...resultado, estado_http: 503, error: true, codigo: "base_no_disponible"}];
  const [campos, ...filas] = leerCSV(contexto.ExportacionSQLi.aCSV(registros));
  assert.equal(filas.length, registros.length);
  filas.forEach((fila, i) => {
    assert.equal(fila.length, campos.length);
    campos.forEach((campo, j) => {
      const original = registros[i][campo];
      if (["parametros", "columnas", "filas"].includes(campo)) {
        assert.deepEqual(JSON.parse(fila[j]), original);
      } else {
        assert.equal(fila[j], original === undefined ? "" : String(original));
      }
    });
  });
  assert.deepEqual(JSON.parse(contexto.ExportacionSQLi.aJSON(registros)), registros);
});

test("historial con varias respuestas conserva su orden y sus valores tras cada descarga", async () => {
  const {contexto, porId, form, peticiones, descargas} = entorno();
  const segundo = {...resultado, version: "corregidas", entrada: "  O'Reilly \n ",
    parametros: ["  O'Reilly \n "], columnas: ["nombre", "precio"],
    filas: [["á,\"\n", "29.90"], [null, "0.00"]], tiempo_ms: 0.01};
  for (const registro of [resultado, segundo]) {
    porId("version").value = registro.version;
    porId("version").eventos.change();
    form.elements.entrada.value = registro.entrada;
    contexto.respuesta = {ok: true, status: 200, json: async () => structuredClone(registro)};
    await form.eventos.submit({preventDefault() {}});
  }
  for (const formato of ["json", "csv", "json"]) porId(`exportar-${formato}`).eventos.click();
  assert.deepEqual(peticiones.map(p => p.url), ["/api/estado", "/api/ejecutar", "/api/ejecutar"]);
  assert.deepEqual(JSON.parse(await descargas[0].text()), [resultado, segundo]);
  assert.equal(await descargas[0].text(), await descargas[2].text());
  assert.equal((await descargas[1].text()), contexto.ExportacionSQLi.aCSV([resultado, segundo]));
});

test("la sesión anterior no reactiva una versión ausente de las plantillas", () => {
  for (const version of ["vulnerables", "corregidas"]) {
    const otra = version === "vulnerables" ? "corregidas" : "vulnerables";
    const {porId, form} = entorno(null, {versiones: [version], anterior: {version: otra}});
    assert.equal(porId("version").value, version);
    assert.equal(form.action, `/consultas/${version}/booleana`);
  }
});
