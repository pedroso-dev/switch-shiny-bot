import pytest

from src.adapters.controller.pico_serial_controller import PicoSerialControllerAdapter
from src.core.models import Button


class _FakeSerialPort:
    def __init__(self, port: str, baudrate: int, timeout: float = 1.0) -> None:
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.is_open = True
        self.written: list[bytes] = []
        self._responses: list[bytes] = []

    def reset_input_buffer(self) -> None:
        self._responses.clear()

    def write(self, data: bytes) -> None:
        self.written.append(data)
        cmd = data.decode("ascii").strip()
        if not cmd:
            return
        if cmd == "PING":
            self._responses.append(b"PONG\n")
        else:
            self._responses.append(b"OK\n")

    def readline(self) -> bytes:
        if not self._responses:
            return b""
        return self._responses.pop(0)

    def close(self) -> None:
        self.is_open = False


def test_pico_serial_controller_handshake_and_commands() -> None:
    created_ports: list[_FakeSerialPort] = []

    def factory(port: str, baudrate: int, timeout: float = 1.0) -> _FakeSerialPort:
        fake = _FakeSerialPort(port, baudrate, timeout)
        created_ports.append(fake)
        return fake

    adapter = PicoSerialControllerAdapter(port="COM5", baud_rate=115200, serial_factory=factory)

    with adapter:
        adapter.press(Button.A, duration_ms=50, wait_after_ms=0)
        adapter.hold(Button.PLUS)
        adapter.release(Button.PLUS)

    assert len(created_ports) == 1
    fake_port = created_ports[0]
    assert fake_port.port == "COM5"
    assert fake_port.is_open is False
    assert fake_port.written == [
        b"\n",
        b"PING\n",
        b"RELEASE_ALL\n",
        b"PRESS A 50\n",
        b"HOLD PLUS\n",
        b"RELEASE PLUS\n",
        b"RELEASE_ALL\n",
    ]


def test_pico_serial_controller_raises_on_failed_handshake() -> None:
    class _BrokenSerialPort(_FakeSerialPort):
        def readline(self) -> bytes:
            return b""

    adapter = PicoSerialControllerAdapter(
        port="COM5",
        serial_factory=lambda port, baudrate, timeout=1.0: _BrokenSerialPort(port, baudrate, timeout),
    )

    with pytest.raises(RuntimeError, match="Failed handshake"):
        adapter.connect()


def test_pico_serial_controller_recovers_from_initial_serial_noise() -> None:
    class _NoisyStartupSerialPort(_FakeSerialPort):
        def __init__(self, port: str, baudrate: int, timeout: float = 1.0) -> None:
            super().__init__(port, baudrate, timeout)
            self._injected_noise = False

        def write(self, data: bytes) -> None:
            if data == b"PING\n" and not self._injected_noise:
                self._injected_noise = True
                self._responses.append(b"ERR_CMD\n")
            super().write(data)

    adapter = PicoSerialControllerAdapter(
        port="COM5",
        serial_factory=lambda port, baudrate, timeout=1.0: _NoisyStartupSerialPort(port, baudrate, timeout),
    )

    with adapter:
        adapter.press(Button.A, duration_ms=50, wait_after_ms=0)