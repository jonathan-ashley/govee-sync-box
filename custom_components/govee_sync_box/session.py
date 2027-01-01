"""Serialised encrypted request/response session over a connected BLE client."""
import asyncio
from collections.abc import Callable
from .protocol import (
    FrameCipher, VENDOR_KEY, WRITE_UUID, NOTIFY_UUID, handshake_payload,
    parse_status, POWER_QUERY, INPUT_QUERY, KEEPALIVE, power_command, input_command,
    Update,
)


class SessionError(Exception):
    pass


class Session:
    def __init__(self, client, on_update: Callable[[Update], None]):
        self.client = client
        self.on_update = on_update
        self._cipher = FrameCipher(VENDOR_KEY)
        self._session_cipher = None
        self._waiting = None
        self._match = None
        self._lock = asyncio.Lock()

    def _notification(self, _sender, raw):
        try:
            plain = self._cipher.decode(bytes(raw))
        except ValueError:
            return
        if self._waiting and not self._waiting.done() and self._match(plain):
            # Switch cipher immediately, before the next notification.
            if plain[:2] == b"\xe7\x01":
                self._session_cipher = FrameCipher(plain[2:18])
            elif plain[:2] == b"\xe7\x02" and self._session_cipher is not None:
                self._cipher = self._session_cipher
            self._waiting.set_result(plain)
        if self._session_cipher is not None and self._cipher is self._session_cipher:
            if (update := parse_status(plain)) is not None:
                self.on_update(update)

    def disconnected(self):
        if self._waiting and not self._waiting.done():
            self._waiting.set_exception(SessionError("BLE disconnected"))

    async def _request(self, payload, match, timeout=5):
        async with self._lock:
            loop = asyncio.get_running_loop()
            future = loop.create_future()
            self._waiting, self._match = future, match
            try:
                await asyncio.wait_for(self.client.write_gatt_char(
                    WRITE_UUID, self._cipher.encode(payload), response=False), timeout)
                return await asyncio.wait_for(future, timeout)
            finally:
                if not future.done():
                    future.cancel()
                elif not future.cancelled():
                    # Retrieve exceptions even if the write itself failed.
                    future.exception()
                self._waiting = self._match = None

    async def establish(self):
        await asyncio.wait_for(self.client.start_notify(NOTIFY_UUID, self._notification), 10)
        for stage in (1, 2):
            prefix = bytes([0xE7, stage])
            await self._request(handshake_payload(stage), lambda p: p.startswith(prefix))
        if self._session_cipher is None or self._cipher is not self._session_cipher:
            raise SessionError("Handshake failed")

    async def read_power(self):
        response = await self._request(POWER_QUERY, lambda p: p.startswith(POWER_QUERY)
                                       and parse_status(p) is not None)
        return parse_status(response).power

    async def read_input(self):
        response = await self._request(INPUT_QUERY, lambda p: p.startswith(INPUT_QUERY)
                                       and parse_status(p) is not None)
        return parse_status(response)

    async def heartbeat(self):
        await self._request(KEEPALIVE, lambda p: p.startswith(KEEPALIVE))

    async def set_power(self, on):
        ack = await self._request(power_command(on), lambda p: p[:2] == b"\x33\x01")
        if ack[2] != 0:
            raise SessionError("Power command rejected")
        if await self.read_power() != on:
            raise SessionError("Power change not confirmed")

    async def set_source(self, port):
        ack = await self._request(input_command(port), lambda p: p[:2] == b"\x33\xa9")
        if ack[2] != 0:
            raise SessionError("HDMI command rejected")
        # Hardware switching is asynchronous (~1.5 s in captures).
        # An explicit read confirms even a selection that emits no push.
        await asyncio.sleep(2)
        if (await self.read_input()).source != port:
            raise SessionError("HDMI change not confirmed")
