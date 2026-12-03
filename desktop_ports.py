"""Bind the desktop service to loopback without confusing reserved ports with listeners."""
import errno
import socket


def _new_socket():
    sock = socket.socket()
    exclusive = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
    if exclusive is not None:
        sock.setsockopt(socket.SOL_SOCKET, exclusive, 1)
    return sock


def bind_service(requested_port, *, explicit, existing_app):
    """Return (socket, actual_port, owns_listener).

    The default port may be reserved by Windows even if no process listens on
    it. In that case the OS picks an available port before workbench imports
    its port-dependent configuration. An explicitly requested port stays exact.
    """
    if type(requested_port) is not int or not 1 <= requested_port <= 65535:
        raise ValueError("本地端口必须在 1 至 65535 之间")
    sock = _new_socket()
    try:
        sock.bind(("127.0.0.1", requested_port))
        return sock, requested_port, True
    except OSError as error:
        code = getattr(error, "winerror", None) or error.errno
        occupied = code in {errno.EADDRINUSE, 10048}
        if occupied and existing_app(f"http://127.0.0.1:{requested_port}"):
            return sock, requested_port, False
        sock.close()
        if explicit:
            if code in {errno.EACCES, 10013}:
                raise RuntimeError(
                    f"本地端口 {requested_port} 无法绑定：可能被系统保留或访问被拒，请改用其他端口。"
                ) from error
            raise RuntimeError(f"本地端口 {requested_port} 已被占用，请改用其他端口。") from error
    fallback = _new_socket()
    try:
        fallback.bind(("127.0.0.1", 0))
        return fallback, fallback.getsockname()[1], True
    except OSError as error:
        fallback.close()
        raise RuntimeError("无法绑定本地回环端口，请检查系统网络设置。") from error
