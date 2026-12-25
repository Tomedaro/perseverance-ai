"""Virtual pointer for the headless panel check: each "X Y" line on stdin is a left click there.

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


def click(x: int, y: int) -> None:
    now = lambda: int(time.monotonic() * 1000) & 0xFFFFFFFF
    send(POINTER, MOTION_ABSOLUTE, now(), x, y, WIDTH, HEIGHT)
    send(POINTER, FRAME)
    time.sleep(0.3)
    for state in (1, 0):
        send(POINTER, BUTTON, now(), LEFT, state)
        send(POINTER, FRAME)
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
    click(*map(int, line.split()))
