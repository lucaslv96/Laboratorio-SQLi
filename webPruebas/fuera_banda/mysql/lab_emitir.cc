// Función didáctica: un único destino loopback, sin shell, archivos ni DNS.
#include "udf_registration_types.h"
#include <arpa/inet.h>
#include <cerrno>
#include <cstdio>
#include <cstring>
#include <poll.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

static long long ahora_ms() {
    timespec tiempo{};
    clock_gettime(CLOCK_MONOTONIC, &tiempo);
    return static_cast<long long>(tiempo.tv_sec) * 1000 + tiempo.tv_nsec / 1000000;
}

static bool esperar(int fd, short evento, long long limite) {
    for (;;) {
        const long long restante = limite - ahora_ms();
        if (restante <= 0) return false;
        pollfd descriptor{fd, evento, 0};
        const int resultado = poll(&descriptor, 1, static_cast<int>(restante));
        if (resultado > 0) return (descriptor.revents & evento) != 0;
        if (resultado == 0 || errno != EINTR) return false;
    }
}

static bool enviar(const char *peticion, size_t longitud) {
    const int fd = socket(AF_INET, SOCK_STREAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0);
    if (fd < 0) return false;
    const long long limite = ahora_ms() + 1000;
    sockaddr_in destino{};
    destino.sin_family = AF_INET;
    destino.sin_port = htons(8081);
    destino.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    bool correcto = false;
    do {
        if (connect(fd, reinterpret_cast<sockaddr *>(&destino), sizeof(destino)) < 0) {
            if (errno != EINPROGRESS || !esperar(fd, POLLOUT, limite)) break;
            int error_socket = 0;
            socklen_t tamano = sizeof(error_socket);
            if (getsockopt(fd, SOL_SOCKET, SO_ERROR, &error_socket, &tamano) < 0 || error_socket) break;
        }
        size_t enviado = 0;
        while (enviado < longitud && esperar(fd, POLLOUT, limite)) {
            const ssize_t n = send(fd, peticion + enviado, longitud - enviado, MSG_NOSIGNAL);
            if (n > 0) enviado += static_cast<size_t>(n);
            else if (n == 0 || (errno != EAGAIN && errno != EWOULDBLOCK && errno != EINTR)) break;
        }
        if (enviado != longitud) break;
        char estado[80]{};
        size_t recibido = 0;
        while (recibido < sizeof(estado) - 1 && esperar(fd, POLLIN, limite)) {
            const ssize_t n = recv(fd, estado + recibido, 1, 0);
            if (n > 0) {
                if (estado[recibido++] == '\n') break;
            } else if (n == 0 || (errno != EAGAIN && errno != EWOULDBLOCK && errno != EINTR)) break;
        }
        correcto = recibido > 0 && estado[recibido - 1] == '\n'
            && (std::strncmp(estado, "HTTP/1.0 204 ", 13) == 0
                || std::strncmp(estado, "HTTP/1.1 204 ", 13) == 0);
    } while (false);
    close(fd);
    return correcto;
}

extern "C" bool lab_emitir_init(UDF_INIT *init, UDF_ARGS *args, char *mensaje) {
    if (args->arg_count != 1) {
        std::strcpy(mensaje, "lab_emitir requiere un dato de hasta 256 bytes");
        return true;
    }
    args->arg_type[0] = STRING_RESULT;
    init->maybe_null = false;
    init->const_item = false;
    init->decimals = 0;
    init->max_length = 1;
    return false;
}

extern "C" long long lab_emitir(UDF_INIT *, UDF_ARGS *args,
                                unsigned char *es_nulo, unsigned char *error) {
    *es_nulo = 0;
    *error = 0;
    if (!args->args[0] || args->lengths[0] == 0 || args->lengths[0] > 256) return 0;
    constexpr char digitos[] = "0123456789abcdef";
    char hexadecimal[513]{};
    for (unsigned long i = 0; i < args->lengths[0]; ++i) {
        const unsigned char byte = static_cast<unsigned char>(args->args[0][i]);
        hexadecimal[2 * i] = digitos[byte >> 4];
        hexadecimal[2 * i + 1] = digitos[byte & 15];
    }
    char cuerpo[550];
    const int longitud = std::snprintf(cuerpo, sizeof(cuerpo), "{\"dato_hex\":\"%s\"}", hexadecimal);
    char peticion[900];
    const int total = std::snprintf(peticion, sizeof(peticion),
        "POST /recibir HTTP/1.0\r\nHost: 127.0.0.1:8081\r\n"
        "Content-Type: application/json\r\nContent-Length: %d\r\nConnection: close\r\n\r\n%s",
        longitud, cuerpo);
    if (total < 0 || static_cast<size_t>(total) >= sizeof(peticion)) return 0;
    return enviar(peticion, static_cast<size_t>(total)) ? 1 : 0;
}
