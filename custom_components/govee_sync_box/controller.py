"""One persistent BLE session per device, event-driven state and switching."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import suppress
from dataclasses import replace
import logging

from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .const import DEFAULT_NAMES
from .policy import Policy, parse_ports
from .protocol import PORTS, Update, signal_present
from .session import Session, SessionError

_LOGGER = logging.getLogger(__name__)
# The official client sends a heartbeat every three seconds. Until hardware tests
# establish a longer safe interval, retain this known session-maintenance cadence.
HEARTBEAT_SECONDS = 3
ERRORS = (BleakError, SessionError, TimeoutError, OSError)


class Controller:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry):
        self.hass = hass
        self.entry = entry
        self.address = entry.data["address"]
        options = entry.options
        self.names = {p: options.get(f"name_{p}", DEFAULT_NAMES[p]) for p in PORTS}
        self.policy = Policy(
            enabled=options.get("auto", False),
            mode=options.get("mode", "recent"),
            activation=parse_ports(options.get("activation", "1,2,3,4")),
            returns=parse_ports(options.get("returns", "1,2,3,4")),
            priority=parse_ports(options.get("priority", "1,2,3,4"), all_ports=True),
            fallback=options.get("fallback", 1),
            gain_delay=options.get("gain_delay", 3),
            loss_delay=options.get("loss_delay", 8),
        )
        self.power: bool | None = None
        self.source: int | None = None
        self.mask: int | None = None
        self.available = False
        self._stable: int | None = None
        self._recency: dict[int, float] = {}
        self._timers: dict[int, asyncio.TimerHandle] = {}
        self._listeners: set[Callable[[], None]] = set()
        self._session: Session | None = None
        self._lost = asyncio.Event()
        self._run_task = None
        self._auto_task = None
        self._pending_auto: tuple[int, int] | None = None
        self._command_lock = asyncio.Lock()
        self._epoch = 0
        self._busy = False
        self._stopped = False

    @callback
    def listen(self, listener):
        self._listeners.add(listener)
        return lambda: self._listeners.discard(listener)

    @callback
    def _publish(self):
        for listener in tuple(self._listeners):
            listener()

    @callback
    def start(self):
        self._run_task = self.entry.async_create_background_task(
            self.hass, self._run(), "Govee Sync Box BLE connection")

    async def stop(self):
        self._stopped = True
        self._invalidate()
        tasks = [t for t in (self._auto_task, self._run_task) if t is not None]
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    @callback
    def _cancel_timers(self):
        for timer in self._timers.values():
            timer.cancel()
        self._timers.clear()
        self._epoch += 1
        self._pending_auto = None

    @callback
    def _invalidate(self):
        self.available = False
        self.power = self.source = self.mask = self._stable = None
        self._recency.clear()
        self._cancel_timers()
        self._publish()

    @callback
    def _report(self, update: Update):
        before = (self.power, self.source, self.mask)
        if update.power is not None:
            self.power = update.power
        if update.source is not None:
            self.source = update.source
        if update.mask is not None:
            self.mask = update.mask
        if not self.available:
            return
        if before[1] != self.source:
            # External source changes establish a new baseline. Never
            # override a manual selection because of an older queued transition.
            self._cancel_timers()
            self._stable = self.mask
        elif self.policy.enabled and not self._busy and self.mask != before[2]:
            self._schedule_debounce()
        if before != (self.power, self.source, self.mask):
            self._publish()

    @callback
    def _schedule_debounce(self):
        if self.mask is None or self._stable is None:
            return
        loop = asyncio.get_running_loop()
        for port in PORTS:
            raw = signal_present(self.mask, port)
            stable = signal_present(self._stable, port)
            if raw == stable:
                if timer := self._timers.pop(port, None):
                    timer.cancel()
            elif port not in self._timers:
                delay = self.policy.gain_delay if raw else self.policy.loss_delay
                self._timers[port] = loop.call_later(delay, self._settle, port, raw)

    @callback
    def _settle(self, port, active):
        self._timers.pop(port, None)
        if not (self.available and self.policy.enabled and not self._busy):
            return
        if self.mask is None or self._stable is None or self.source is None:
            return
        if signal_present(self.mask, port) != active:
            return
        old = self._stable
        bit = 0x80 >> (port - 1)
        self._stable = old | bit if active else old & ~bit
        if active:
            self._recency[port] = asyncio.get_running_loop().time()
        target = self.policy.choose(old, self._stable, self.source, self._recency)
        self._queue_auto(target)

    @callback
    def _queue_auto(self, target):
        if target is None:
            return
        self._pending_auto = (target, self._epoch)
        if self._auto_task and not self._auto_task.done():
            return
        self._auto_task = self.entry.async_create_background_task(
            self.hass, self._auto_select(), "Govee automatic HDMI selection")

    async def _auto_select(self):
        # Yield once so a burst of debounced transitions can be coalesced.
        await asyncio.sleep(0)
        async with self._command_lock:
            pending = self._pending_auto
            self._pending_auto = None
            if pending is None:
                return
            target, epoch = pending
            if not (self.available and self.policy.enabled
                    and self._epoch == epoch and self.source != target):
                return
            if self.mask is None or (target != self.policy.fallback
                                     and not signal_present(self.mask, target)):
                return
            try:
                await self._do_command("source", target)
            except HomeAssistantError:
                _LOGGER.debug("Automatic HDMI selection could not be confirmed")

    async def set_source(self, port):
        self._cancel_timers()
        async with self._command_lock:
            await self._do_command("source", port)

    async def set_power(self, on):
        # Lighting power is independent of HDMI routing and debounce.
        async with self._command_lock:
            await self._do_command("power", on)

    async def _do_command(self, kind, value):
        if not self.available or self._session is None:
            raise HomeAssistantError("Govee Sync Box is not connected")
        session = self._session
        if kind == "source":
            self._busy = True
            self._cancel_timers()
        try:
            if kind == "source":
                if value != self.source:
                    await session.set_source(value)
            elif value != self.power:
                await session.set_power(value)
        except ERRORS as err:
            self._invalidate()
            self._lost.set()
            # A timed-out request cannot safely share a subsequent response.
            raise HomeAssistantError("Govee Sync Box command not confirmed") from err
        finally:
            if kind == "source":
                self._busy = False
                self._stable = self.mask
                self._cancel_timers()

    @callback
    def set_auto(self, enabled: bool):
        self.policy = replace(self.policy, enabled=enabled)
        self._cancel_timers()
        self._stable = self.mask
        self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, "auto": enabled})
        self._publish()

    @callback
    def _reconcile(self):
        # The power flag is lighting power, not HDMI routing availability.
        # Never treat already-active sources as new activations on reconnect.
        if self.available and self.mask is not None and self.source is not None:
            target = self.policy.choose(self.mask, self.mask, self.source,
                                        self._recency, reconcile=True)
            self._queue_auto(target)

    async def _run(self):
        backoff = 2
        while not self._stopped:
            client = None
            session = None
            lost = asyncio.Event()
            self._lost = lost

            # A late callback from an old client must not invalidate a new session.
            session_holder = []
            def disconnected(_client, event=lost, holder=session_holder):
                if holder:
                    holder[0].disconnected()
                event.set()
                if self._lost is event:
                    self._invalidate()

            try:
                device = bluetooth.async_ble_device_from_address(
                    self.hass, self.address, connectable=True)
                if device is None:
                    raise SessionError("No connectable Bluetooth adapter sees device")
                client = await establish_connection(
                    BleakClientWithServiceCache, device, "Govee Sync Box",
                    disconnected_callback=disconnected, max_attempts=2)
                session = Session(client, lambda update, event=lost: self._report(update)
                                  if self._lost is event and not event.is_set() else None)
                session_holder.append(session)
                self._session = session
                await session.establish()
                await session.read_power()
                await session.read_input()
                if lost.is_set():
                    raise SessionError("Disconnected during setup")
                self._stable = self.mask
                self.available = True
                backoff = 2
                self._publish()
                self._reconcile()
                while not lost.is_set():
                    try:
                        await asyncio.wait_for(lost.wait(), HEARTBEAT_SECONDS)
                    except TimeoutError:
                        if not lost.is_set():
                            await session.heartbeat()
            except ERRORS:
                _LOGGER.debug("Govee Sync Box Bluetooth session unavailable")
            finally:
                self._invalidate()
                self._session = None
                if client is not None:
                    with suppress(BleakError, TimeoutError, OSError):
                        await asyncio.wait_for(client.disconnect(), 10)
            if not self._stopped:
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 60)
