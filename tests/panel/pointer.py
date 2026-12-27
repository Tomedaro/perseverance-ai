"""Virtual pointer for the headless panel check: "X Y" on stdin is a left click there, "X Y X2 Y2" a drag, and
"X Y move" only moves there. Each line is answered with "done".

It stays connected between clicks. wlrctl removes its pointer after every command, before Qt has
bound it, so its clicks are lost.
"""
import os
import socket
import struct
import sys
import time

WIDTH, HEIGHT = 1920, 1080
MANAGER = "zwlr_virtual_pointer_manager_v1"
DISPLAY, REGISTRY, SYNC, MANAGER_ID, POINTER = 1, 2, 3, 4, 5
MOTION_ABSOLUTE, BUTTON, FRAME = 1, 2, 4
LEFT = 0x110

display = socket.socket(socket.AF_UNIX)
display.connect(os.path.join(os.environ["XDG_RUNTIME_DIR"], os.environ["WAYLAND_DISPLAY"]))


def send(target: int, opcode: int, *args) -> None:
    body = b""
    for arg in args:
        if isinstance(arg, str):
            raw = arg.encode() + b"\0"
            body += struct.pack("=I", len(raw)) + raw + b"\0" * (-len(raw) % 4)
        else:
            body += struct.pack("=I", arg)
    display.sendall(struct.pack("=II", target, (8 + len(body)) << 16 | opcode) + body)


def receive(count: int) -> bytes:
    data = b""
    while len(data) < count:
        chunk = display.recv(count - len(data))
        if not chunk:
            sys.exit("pointer: the compositor closed the connection")
        data += chunk
    return data


def press(x: int, y: int, *to: int, click: bool = True) -> None:
    now = lambda: int(time.monotonic() * 1000) & 0xFFFFFFFF

    def go(x: int, y: int) -> None:
        send(POINTER, MOTION_ABSOLUTE, now(), x, y, WIDTH, HEIGHT)
        send(POINTER, FRAME)

    go(x, y)
    time.sleep(0.15)
    if not click:
        return
    for state in (1, 0):
        send(POINTER, BUTTON, now(), LEFT, state)
        send(POINTER, FRAME)
        time.sleep(0.05)
        if state and to:
            for step in range(1, 11):
                go(x + (to[0] - x) * step // 10, y + (to[1] - y) * step // 10)
                time.sleep(0.05)


send(DISPLAY, 1, REGISTRY)
send(DISPLAY, 0, SYNC)
manager = None
while True:
    source, header = struct.unpack("=II", receive(8))
    body = receive((header >> 16) - 8)
    if source == SYNC:
        break
    if source == REGISTRY and header & 0xFFFF == 0:
        name, length = struct.unpack_from("=II", body)
        if body[8:8 + length - 1].decode() == MANAGER:
            manager = name
if manager is None:
    sys.exit(f"pointer: the compositor has no {MANAGER}")
send(REGISTRY, 0, manager, MANAGER, 1, MANAGER_ID)
send(MANAGER_ID, 0, 0, POINTER)
for line in sys.stdin:
    words = line.split()
    press(*map(int, (w for w in words if w != "move")), click=words[-1] != "move")
    print("done", flush=True)
