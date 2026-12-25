"""Deco Local router and mesh integration."""

import asyncio
from dataclasses import replace
from datetime import timedelta
import logging

from homeassistant.const import Platform
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .traffic import Usage
from .policy import PolicyError
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import Applying, Change, LastBand, LoginError, Router, RouterError

DOMAIN = "deco_local"
PLATFORMS = [Platform.SWITCH, Platform.SENSOR, Platform.BINARY_SENSOR, Platform.DEVICE_TRACKER, Platform.BUTTON]
DEFAULT_INTERVAL = 120


class DecoCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(
            hass, logging.getLogger(__name__), name=DOMAIN, config_entry=entry,
            update_interval=timedelta(seconds=entry.options.get("scan_interval", DEFAULT_INTERVAL)),
            always_update=False,
        )
        self.router = Router(**entry.data)
        self.lock = asyncio.Lock()
        self.store = Store(hass, 1, f"{DOMAIN}.usage.{entry.entry_id}")
        self.threshold = entry.options.get("saturation_threshold", 85)
        self.usage = None

    async def _run(self, target=None):
        try:
            # Applying is raised before a connection is opened. Waiting here checks
            # the library's local lock, without probing the Deco or resending a write.
            for attempt in range(77):
                try:
                    result = await self.hass.async_add_executor_job(
                        self.router.run, target, target is None
                    )
                    if hasattr(result, "metrics") and self.usage is not None:
                        self.usage.sample(result.metrics, dt_util.now())
                        self.store.async_delay_save(lambda: dict(self.usage.saved), 15)
                    return result
                except Applying:
                    if target == "reboot" or attempt == 76:
                        raise
                    await asyncio.sleep(2)
        except PolicyError as err:
            raise HomeAssistantError(str(err)) from None
        except LastBand:
            raise HomeAssistantError("Keep at least one main Wi-Fi band enabled") from None
        except LoginError:
            raise ConfigEntryAuthFailed("Deco login failed") from None
        except RouterError:
            raise UpdateFailed("Deco unavailable or change unconfirmed") from None

    async def _async_update_data(self):
        async with self.lock:
            try:
                return await self._run()
            except UpdateFailed:
                await asyncio.sleep(5)
                return await self._run()

    async def set_policy(self, change):
        async with self.lock:
            try:
                try:
                    current = await self._run(change)
                except UpdateFailed:
                    # An interrupted reply never authorizes a duplicate command.
                    current = await self._run()
                if current.clients.get(change.mac, {}).get(change.kind) != change.enabled:
                    await asyncio.sleep(3)
                    current = await self._run()
            except (UpdateFailed, ConfigEntryAuthFailed) as err:
                self.async_set_update_error(err)
                raise HomeAssistantError("Client change could not be verified") from None
            self.async_set_updated_data(current)
            if current.clients.get(change.mac, {}).get(change.kind) != change.enabled:
                raise HomeAssistantError("Deco has not confirmed the client setting")

    async def restart_main(self):
        async with self.lock:
            try:
                await self._run("reboot")
            except (UpdateFailed, ConfigEntryAuthFailed):
                raise HomeAssistantError("Restart not confirmed. Check the Deco before retrying") from None

    async def set_guest(self, target):
        await self.set_band(Change("guest", target))

    async def set_band(self, target):
        async with self.lock:
            try:
                state = await self._run(target)
            except UpdateFailed:
                # A lost ACK can still mean success. Recover with reads only.
                try:
                    await asyncio.sleep(3)
                    current = await self._run()
                except (UpdateFailed, ConfigEntryAuthFailed) as err:
                    self.async_set_update_error(err)
                    raise HomeAssistantError("Deco could not confirm the change") from None
                self.async_set_updated_data(current)
                actual = getattr(current, target.network)
                if actual is None or actual != target.desired(actual):
                    raise HomeAssistantError("Deco could not confirm the change") from None
                return
            except ConfigEntryAuthFailed as err:
                self.async_set_update_error(err)
                raise HomeAssistantError("Deco login failed") from None
            self.async_set_updated_data(replace(self.data, **{target.network: state}))


async def async_setup_entry(hass, entry):
    from .mesh import register_devices

    coordinator = DecoCoordinator(hass, entry)
    coordinator.usage = Usage(await coordinator.store.async_load(),
                              entry.options.get("scan_interval", DEFAULT_INTERVAL),
                              coordinator.threshold)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    register_devices(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
