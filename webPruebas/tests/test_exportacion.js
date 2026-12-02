"use strict";
// Dobles de DOM y HTTP: estas pruebas no abren sockets ni consultan MySQL.
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {join} = require("node:path");
const vm = require("node:vm");
const fuente = nombre => readFileSync(join(__dirname, "..", "static", nombre), "utf8");

function entorno(inicial = null) {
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
      replaceChildren() {}, append() {}, remove() {}, click() {}, focus() {}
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
  porId("plantillas").textContent = JSON.stringify({
    vulnerables: {booleana: "SELECT 1"}, corregidas: {booleana: "SELECT %s"}
  });
  porId("version").value = "vulnerables";
  porId("resultado-inicial").textContent = JSON.stringify(inicial);
  const peticiones = [];
  const descargas = [];
  const contexto = vm.createContext({
    document: {getElementById: porId, querySelectorAll: () => [form],
      createElement: elemento, body: elemento()},
    window: {location: {pathname: "/consultas/vulnerables/booleana"}},
    sessionStorage: {getItem: () => null, setItem() {}},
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
