from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


def hub_device_info(entry) -> DeviceInfo:
    return DeviceInfo(identifiers={(DOMAIN, entry.entry_id)}, name=entry.title, manufacturer="Elektrobock", model="PH-CJ39 WiFi")


def room_device_info(entry, room) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, f"{entry.entry_id}_{room.address}")},
        name=room.name,
        manufacturer="Elektrobock",
        via_device=(DOMAIN, entry.entry_id),
    )


def head_device_info(entry, head) -> DeviceInfo:
    """Préfixe « head_ » : une tête et une pièce peuvent avoir la même adresse."""
    return DeviceInfo(
        identifiers={(DOMAIN, f"{entry.entry_id}_head_{head.address}")},
        name=head.name,
        manufacturer="Elektrobock",
        via_device=(DOMAIN, entry.entry_id),
    )


class HeadEntity(CoordinatorEntity):
    """Base des entités d'une tête de vanne HD (lecture seule)."""

    _attr_has_entity_name = True
    key = ""

    def __init__(self, coordinator, entry, address):
        super().__init__(coordinator)
        self._address = address
        self._attr_unique_id = f"{entry.entry_id}_head_{address}_{self.key}"
        self._attr_device_info = head_device_info(entry, coordinator.data["heads"][address])

    @property
    def _head(self):
        return self.coordinator.data["heads"][self._address]

    @property
    def available(self):
        return super().available and self._address in (self.coordinator.data or {}).get("heads", {})
