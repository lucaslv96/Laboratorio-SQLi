FROM mysql:8.4 AS compilacion
USER root
RUN microdnf install -y gcc-c++ glibc-devel && microdnf clean all
# Cabecera oficial de la interfaz UDF de MySQL 8.4, en una revisión fijada.
RUN curl -fL --retry 3 https://raw.githubusercontent.com/mysql/mysql-server/mysql-8.4.0/include/mysql/udf_registration_types.h -o /tmp/udf_registration_types.h
COPY lab_emitir.cc /tmp/lab_emitir.cc
RUN g++ -std=c++17 -O2 -Wall -Wextra -Werror -fPIC -shared -fno-exceptions -fno-rtti -I/tmp /tmp/lab_emitir.cc -o /tmp/sqli_oob.so

FROM mysql:8.4
COPY --from=compilacion /tmp/sqli_oob.so /usr/lib64/mysql/plugin/sqli_oob.so
