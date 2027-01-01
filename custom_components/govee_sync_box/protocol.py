"""H6604 encrypted BLE protocol; no Home Assistant dependencies."""
from dataclasses import dataclass
from functools import reduce
from operator import xor
from secrets import token_bytes

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

# Fixed vendor protocol constant, not a user credential.
VENDOR_KEY = b"MakingLifeSmarte"
WRITE_UUID = "00010203-0405-0607-0809-0a0b0c0d2b11"
NOTIFY_UUID = "00010203-0405-0607-0809-0a0b0c0d2b10"
POWER_QUERY = bytes.fromhex("aa 01")
INPUT_QUERY = bytes.fromhex("aa a9 03")
KEEPALIVE = bytes.fromhex("aa 00")
PORTS = (1, 2, 3, 4)


def checksum(data: bytes) -> int:
    return reduce(xor, data, 0)


def frame(payload: bytes) -> bytes:
    if not 1 <= len(payload) <= 19:
        raise ValueError("Invalid payload length")
    body = payload.ljust(19, b"\x00")
    return body + bytes([checksum(body)])


def _rc4(key: bytes, data: bytes) -> bytes:
    # Legacy vendor wire format. Never use RC4 for new security protocols.
    state = list(range(256))
    j = 0
    for i in range(256):
        j = (j + state[i] + key[i % len(key)]) % 256
        state[i], state[j] = state[j], state[i]
    i = j = 0
    out = bytearray()
    for value in data:
        i = (i + 1) % 256
        j = (j + state[i]) % 256
        state[i], state[j] = state[j], state[i]
        out.append(value ^ state[(state[i] + state[j]) % 256])
    return bytes(out)


class FrameCipher:
    def __init__(self, key: bytes):
        if len(key) != 16:
            raise ValueError("Invalid key length")
        self._key = key
        self._aes = Cipher(algorithms.AES(key), modes.ECB())

    def encode(self, payload: bytes) -> bytes:
        data = frame(payload)
        return self._aes.encryptor().update(data[:16]) + _rc4(self._key, data[16:])

    def decode(self, data: bytes) -> bytes:
        if len(data) != 20:
            raise ValueError("Invalid frame length")
        plain = self._aes.decryptor().update(data[:16]) + _rc4(self._key, data[16:])
        if checksum(plain):
            raise ValueError("Invalid frame checksum")
        return plain


def handshake_payload(stage: int) -> bytes:
    if stage not in (1, 2):
        raise ValueError("Invalid handshake stage")
    return bytes([0xE7, stage]) + token_bytes(17)


def power_command(on: bool) -> bytes:
    return bytes([0x33, 0x01, int(on)])


def input_command(port: int) -> bytes:
    if port not in PORTS:
        raise ValueError("Invalid HDMI port")
    return bytes([0x33, 0xA9, 0x03, 0x01, port])


def signal_present(mask: int, port: int) -> bool:
    if port not in PORTS:
        raise ValueError("Invalid HDMI port")
    return bool(mask & (0x80 >> (port - 1)))


@dataclass(frozen=True)
class Update:
    power: bool | None = None
    source: int | None = None
    mask: int | None = None


def parse_status(data: bytes) -> Update | None:
    """Only accept observed layouts, never confuse command ACKs with state."""
    if len(data) != 20 or checksum(data):
        return None
    if data[:2] == POWER_QUERY and not any(data[3:19]):
        if data[2] in (0, 1):
            return Update(power=bool(data[2]))
    if data[:3] == b"\xee\x30\x01" and not any(data[4:19]):
        if data[3] in (0, 0x0F):
            return Update(power=bool(data[3]))
    if data[:3] in (INPUT_QUERY, b"\xee\x30\x03"):
        if data[3] == 2 and data[4] in PORTS and not any(data[6:19]):
            # Low nibble not interpreted; upper nibble is the four-port mask.
            return Update(source=data[4], mask=data[5] & 0xF0)
    return None
