-- Ejecutar como administrador, con la imagen MySQL construida por este proyecto.
-- No amplía los permisos de la cuenta de la aplicación.
CREATE FUNCTION IF NOT EXISTS lab_emitir RETURNS INTEGER SONAME 'sqli_oob.so';
