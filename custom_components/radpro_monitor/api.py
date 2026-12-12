"""Minimal client for the Rad Pro USB serial protocol.

Protocol: https://github.com/Gissio/radpro/blob/main/docs/comm.md
All methods are blocking and must run in an executor thread.
"""

from __future__ import annotations

from dataclasses import dataclass
import termios
import threading
import time

import serial

from .const import BAUDRATE, TIMEOUT

# Errors of a port that went away (unplugged, USB reset). termios.error is not
# an OSError, so it must be listed explicitly.
PORT_ERRORS = (serial.SerialException, OSError, termios.error, ValueError)


class RadProError(Exception):
    """Communication with the device failed."""


class RadProCommandError(RadProError):
    """The device answered ERROR (command unknown or unsupported)."""


@dataclass
class RadProIdentity:
    """Static device information from GET deviceId."""

    hardware: str
    software: str
    device_id: str

    @property
    def short_id(self) -> str:
        """Last 4 characters of the unique device id, e.g. '0020'."""
        return self.device_id[-4:]

    @property
    def model(self) -> str:
        """Hardware name without the MCU, e.g. 'FNIRSI GC-01'."""
        return self.hardware.split(" (")[0]

    @property
    def name(self) -> str:
        """Default device name, always with the id suffix: 'FNIRSI GC-01 0020'."""
        return f"{self.model} {self.short_id}"

    @property
    def firmware(self) -> str:
        """Firmware version without the language suffix, e.g. 'Rad Pro 3.2'."""
        return self.software.split("/")[0]


class RadProClient:
    """Serial connection to one Rad Pro device."""

    def __init__(self, port: str) -> None:
        self.port = port
        self._serial: serial.Serial | None = None
        self._lock = threading.Lock()

    # -- connection -------------------------------------------------------

    def _open(self) -> serial.Serial:
        if self._serial is None or not self._serial.is_open:
            try:
                ser = serial.Serial(
                    self.port, BAUDRATE, timeout=TIMEOUT, write_timeout=TIMEOUT
                )
            except PORT_ERRORS as err:
                raise RadProError(f"Cannot open {self.port}: {err}") from err
            # A previous client may have left a response pending (see protocol doc).
            try:
                time.sleep(0.1)
                ser.reset_input_buffer()
            except PORT_ERRORS as err:
                ser.close()
                raise RadProError(f"Cannot open {self.port}: {err}") from err
            self._serial = ser
        return self._serial

    def close(self) -> None:
        """Close the port (safe to call more than once)."""
        with self._lock:
            self._close()

    def _close(self) -> None:
        if self._serial is not None:
            try:
                self._serial.close()
            except PORT_ERRORS:
                pass
            self._serial = None

    # -- requests ---------------------------------------------------------

    def request(self, command: str) -> str:
        """Send one command and return the payload after 'OK'."""
        with self._lock:
            return self._request(command)

    def _request(self, command: str) -> str:
        """request() without taking the lock."""
        ser = self._open()
        try:
            ser.reset_input_buffer()
            ser.write(f"{command}\r\n".encode("ascii"))
            line = ser.readline().decode("ascii", errors="replace").strip()
        except PORT_ERRORS as err:
            # Port is gone: close it so the next request reopens the
            # /dev/serial/by-id path, which then points at the new tty.
            self._close()
            raise RadProError(f"{command}: {err}") from err
        if line == "OK" or line.startswith("OK "):
            return line[3:]
        if line == "ERROR":
            raise RadProCommandError(command)
        # Timeout or garbage: drop the connection so the next call starts clean.
        self._close()
        raise RadProError(f"{command}: unexpected response {line!r}")

    def request_long(self, command: str, timeout: float) -> str:
        """Like request(), for slow answers such as the data log."""
        # One lock for the whole exchange, so no other request can run with
        # the long timeout or reset it in the middle of the download.
        with self._lock:
            ser = self._open()
            try:
                ser.timeout = timeout
            except PORT_ERRORS as err:
                self._close()
                raise RadProError(f"{command}: {err}") from err
            try:
                return self._request(command)
            finally:
                if self._serial is not None:
                    try:
                        self._serial.timeout = TIMEOUT
                    except PORT_ERRORS:
                        self._close()

    def request_float(self, command: str) -> float:
        """Send a command that returns a number."""
        value = self.request(command)
        try:
            return float(value)
        except ValueError as err:
            raise RadProError(f"{command}: not a number {value!r}") from err

    def identify(self) -> RadProIdentity:
        """Return hardware, software and unique id of the device."""
        parts = self.request("GET deviceId").split(";")
        if len(parts) != 3:
            raise RadProError(f"GET deviceId: unexpected format {parts!r}")
        return RadProIdentity(*(p.strip() for p in parts))

    def probe(self, command: str) -> bool:
        """Return True if the device supports a GET command."""
        try:
            self.request(command)
        except RadProCommandError:
            return False
        return True
