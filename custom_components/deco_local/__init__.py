"""Deco Local router and mesh integration."""

import asyncio
from dataclasses import replace
from datetime import timedelta
import logging

from homeassistant.const import Platform
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import LoginError, Router, RouterError

DOMAIN = "deco_local"
PLATFORMS = [Platform.SWITCH, Platform.SENSOR, Platform.BINARY_SENSOR, Platform.DEVICE_TRACKER]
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

    async def _run(self, target=None):
        try:
            return await self.hass.async_add_executor_job(self.router.run, target, target is None)
        except LoginError:
            raise ConfigEntryAuthFailed("Deco login failed") from None
        except RouterError:
            raise UpdateFailed("Deco unavailable or change unconfirmed") from None

    async def _async_update_data(self):
        async with self.lock:
            return await self._run()

    async def set_guest(self, target):
        async with self.lock:
            try:
                state = await self._run(target)
            except (UpdateFailed, ConfigEntryAuthFailed) as err:
                self.async_set_update_error(err)
                raise HomeAssistantError("Deco could not confirm the change") from None
            self.async_set_updated_data(replace(self.data, guest=state))


async def async_setup_entry(hass, entry):
    from .mesh import register_devices

    coordinator = DecoCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    register_devices(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
