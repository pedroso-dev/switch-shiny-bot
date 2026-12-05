import time
import board
import busio
import digitalio
import supervisor
import usb_hid

led = digitalio.DigitalInOut(board.LED)
led.direction = digitalio.Direction.OUTPUT

uart = busio.UART(tx=board.GP0, rx=board.GP1, baudrate=115200, timeout=0.05)

gamepad = None
for dev in usb_hid.devices:
    if dev.usage_page == 0x01 and dev.usage == 0x05:
        gamepad = dev
        break

if gamepad is None:
    raise RuntimeError("Switch HID gamepad device not found. Check boot.py.")

BUTTON_BITS = {
    "Y": 1 << 0,
    "B": 1 << 1,
    "A": 1 << 2,
    "X": 1 << 3,
    "L": 1 << 4,
    "R": 1 << 5,
    "ZL": 1 << 6,
    "ZR": 1 << 7,
    "MINUS": 1 << 8,
    "PLUS": 1 << 9,
    "HOME": 1 << 12,
    "CAPTURE": 1 << 13,
}

DPAD_HAT = {
    "UP": 0x00,
    "RIGHT": 0x02,
    "DOWN": 0x04,
    "LEFT": 0x06,
}

held_buttons = 0
held_dpad = set()
report = bytearray(8)


def send_report() -> bool:
    if not supervisor.runtime.usb_connected:
        return False

    report[0] = held_buttons & 0xFF
    report[1] = (held_buttons >> 8) & 0xFF

    hat = 0x08
    if "UP" in held_dpad and "RIGHT" in held_dpad:
        hat = 0x01
    elif "DOWN" in held_dpad and "RIGHT" in held_dpad:
        hat = 0x03
    elif "DOWN" in held_dpad and "LEFT" in held_dpad:
        hat = 0x05
    elif "UP" in held_dpad and "LEFT" in held_dpad:
        hat = 0x07
    else:
        for direction, code in DPAD_HAT.items():
            if direction in held_dpad:
                hat = code
                break

    report[2] = hat
    report[3] = 0x80
    report[4] = 0x80
    report[5] = 0x80
    report[6] = 0x80
    report[7] = 0x00

    try:
        gamepad.send_report(report)
        return True
    except OSError:
        return False


def set_button(name: str, pressed: bool) -> bool:
    global held_buttons
    if name in BUTTON_BITS:
        bit = BUTTON_BITS[name]
        if pressed:
            held_buttons |= bit
        else:
            held_buttons &= ~bit
        return True
    if name in DPAD_HAT:
        if pressed:
            held_dpad.add(name)
        else:
            held_dpad.discard(name)
        return True
    return False


def release_all() -> bool:
    global held_buttons
    held_buttons = 0
    held_dpad.clear()
    return send_report()


buffer = b""

while True:
    data = uart.read(64)
    if not data:
        continue

    buffer += data
    while b"\n" in buffer:
        line, buffer = buffer.split(b"\n", 1)
        cmd = line.decode("utf-8", "ignore").strip().upper()
        if not cmd:
            continue

        led.value = True
        parts = cmd.split()
        action = parts[0]

        if action == "PING":
            uart.write(b"PONG\n")
        elif action == "STATUS":
            uart.write(b"USB=1\n" if supervisor.runtime.usb_connected else b"USB=0\n")
        elif action == "RELEASE_ALL":
            uart.write(b"OK\n" if release_all() else b"ERR_NO_USB\n")
        elif action == "HOLD" and len(parts) == 2:
            if set_button(parts[1], True):
                uart.write(b"OK\n" if send_report() else b"ERR_NO_USB\n")
            else:
                uart.write(b"ERR_BTN\n")
        elif action == "RELEASE" and len(parts) == 2:
            if set_button(parts[1], False):
                uart.write(b"OK\n" if send_report() else b"ERR_NO_USB\n")
            else:
                uart.write(b"ERR_BTN\n")
        elif action == "PRESS" and len(parts) >= 2:
            btn = parts[1]
            duration_ms = int(parts[2]) if len(parts) >= 3 else 80
            if set_button(btn, True):
                if send_report():
                    time.sleep(duration_ms / 1000.0)
                    set_button(btn, False)
                    send_report()
                    uart.write(b"OK\n")
                else:
                    set_button(btn, False)
                    uart.write(b"ERR_NO_USB\n")
            else:
                uart.write(b"ERR_BTN\n")
        else:
            uart.write(b"ERR_CMD\n")

        led.value = False