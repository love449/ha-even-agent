"""Even Agent: an OpenAI-style endpoint so Even AI can talk to Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .views import EvenChatView, EvenModelsView


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Even Agent from a config entry."""
    data = hass.data.setdefault(DOMAIN, {"sessions": {}, "views": False})
    data["entry_id"] = entry.entry_id
    if not data["views"]:
        # HTTP views can't be removed, so register them once per HA run.
        # They read the current entry on every request.
        hass.http.register_view(EvenModelsView())
        hass.http.register_view(EvenChatView())
        data["views"] = True
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload: the views stay registered but answer 503 without an entry."""
    data = hass.data.get(DOMAIN, {})
    data.pop("entry_id", None)
    data["sessions"] = {}
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
