"""Support for Plex webhooks."""

import logging
from pathlib import Path
from typing import Any

import aiofiles
import aiohttp

from homeassistant.components import webhook
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_WEBHOOK_ID
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_entry_flow
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, EVENT_RECEIVED, THUMBNAIL_DIRECTORY

_LOGGER = logging.getLogger(__name__)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Initialize the Plex Webhooks component."""
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Configure based on config entry."""
    webhook.async_register(
        hass,
        DOMAIN,
        "Plex",
        entry.data[CONF_WEBHOOK_ID],
        handle_webhook,
    )
    if not Path(THUMBNAIL_DIRECTORY).is_dir():
        _LOGGER.debug("Creating directory: %s", THUMBNAIL_DIRECTORY)
        Path(THUMBNAIL_DIRECTORY).mkdir()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    webhook.async_unregister(hass, entry.data[CONF_WEBHOOK_ID])
    return True


async_remove_entry = config_entry_flow.webhook_async_remove_entry


async def handle_webhook(
    hass: HomeAssistant,
    webhook_id: str,
    request: aiohttp.web.Request,
) -> None:
    """Handle incoming webhook with Plex inbound messages."""
    _LOGGER.debug("Received message - webhook_id: %s", webhook_id)

    if not request.content_type.startswith("multipart/"):
        _LOGGER.warning("Unexpected webhook content type: %s", request.content_type)
        return

    data: dict[str, Any] = {}
    try:
        reader = await request.multipart()
        while (part := await reader.next()) is not None:
            if not isinstance(part, aiohttp.BodyPartReader):
                continue
            if part.headers[aiohttp.hdrs.CONTENT_TYPE] == "application/json":
                data = await part.json() or {}
                continue
            async with aiofiles.open(
                file=f"{THUMBNAIL_DIRECTORY}/{webhook_id}.png",
                mode="wb",
            ) as file:
                await file.write(await part.read(decode=False))
    except ValueError as err:
        _LOGGER.warning("Issue decoding webhook: %s", err)
        return

    data["webhook_id"] = webhook_id
    hass.bus.async_fire(EVENT_RECEIVED, data)
    return
