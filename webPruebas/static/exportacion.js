"use strict";
// Serialización local de respuestas existentes: no realiza peticiones HTTP.
globalThis.ExportacionSQLi = (() => {
  const campos = ["fecha", "caso", "version", "entrada", "sql", "parametros",
    "mensaje", "columnas", "filas", "estado_http", "tiempo_ms", "error", "codigo"];
  const celda = valor => {
    const texto = valor === undefined ? "" : (
      valor !== null && typeof valor === "object" ? JSON.stringify(valor) : String(valor)
    );
    return `"${texto.replaceAll('"', '""')}"`;
  };
  return {
    aJSON: resultados => JSON.stringify(resultados, null, 2) + "\n",
    aCSV: resultados => [campos, ...resultados.map(r => campos.map(c => r[c]))]
      .map(fila => fila.map(celda).join(",")).join("\r\n") + "\r\n"
  };
})();
