#!/usr/bin/env python3
"""Forward Android emulator loopback ports to all interfaces for Docker Desktop.

Ports:
  15555 -> 127.0.0.1:5555   ADB
  15554 -> 127.0.0.1:5554   emulator console
  18554 -> 127.0.0.1:8554   emulator gRPC
"""

from __future__ import annotations

import select
import socket
import threading
import time

PAIRS = [
    (("0.0.0.0", 15555), ("127.0.0.1", 5555)),
    (("0.0.0.0", 15554), ("127.0.0.1", 5554)),
    (("0.0.0.0", 18554), ("127.0.0.1", 8554)),
]


def pipe(a: socket.socket, b: socket.socket) -> None:
    try:
        while True:
            ready, _, _ = select.select([a, b], [], [], 60)
            if not ready:
                continue
            for src in ready:
                data = src.recv(65536)
                if not data:
                    return
                (b if src is a else a).sendall(data)
    except Exception:
        pass
    finally:
        for sock in (a, b):
            try:
                sock.close()
            except Exception:
                pass


def serve(listen: tuple[str, int], target: tuple[str, int]) -> None:
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(listen)
    server.listen(50)
    print(f"forwarding {listen[0]}:{listen[1]} -> {target[0]}:{target[1]}", flush=True)
    while True:
        client, _ = server.accept()
        try:
            upstream = socket.create_connection(target, timeout=5)
        except Exception as exc:
            print(f"target connect failed {target}: {exc}", flush=True)
            client.close()
            continue
        threading.Thread(target=pipe, args=(client, upstream), daemon=True).start()


def main() -> None:
    for pair in PAIRS:
        threading.Thread(target=serve, args=pair, daemon=True).start()
    while True:
        time.sleep(3600)


if __name__ == "__main__":
    main()
