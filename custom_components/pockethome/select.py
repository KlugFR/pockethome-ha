from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .entity import HeadEntity, hub_device_info, room_device_info


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data["pockethome"][entry.entry_id]
    entities = [ProgramSelect(coordinator, entry, a) for a in coordinator.data["rooms"]]
    entities += [HeadProgramSelect(coordinator, entry, a) for a in coordinator.data["heads"]]
    if coordinator.data["heads"]:
        entities.append(AllHeadsProgramSelect(coordinator, entry))
    async_add_entities(entities)


class ProgramSelect(CoordinatorEntity, SelectEntity):
    """Programme appliqué à la pièce (écrit dans la centrale, pas de planning côté HA)."""

    _attr_has_entity_name = True
    _attr_translation_key = "program"

    def __init__(self, coordinator, entry, address):
        super().__init__(coordinator)
        self._address = address
        self._attr_unique_id = f"{entry.entry_id}_{address}_program_select"
        self._attr_device_info = room_device_info(entry, coordinator.data["rooms"][address])

    def _label(self, n: int) -> str:
        name = self.coordinator.data["programs"].get(n)
        return f"{n} · {name}" if name else str(n)

    @property
    def available(self):
        room = (self.coordinator.data or {}).get("rooms", {}).get(self._address)
        return super().available and room is not None and not room.unreachable

    @property
    def options(self):
        return [self._label(n) for n in range(1, 23)]

    @property
    def current_option(self):
        return self._label(self.coordinator.data["rooms"][self._address].program)

    async def async_select_option(self, option: str):
        number = int(option.split(" ")[0])
        try:
            room = await self.coordinator.client.set_room(self._address, program=number)
        except (ConnectionError, ValueError) as err:
            raise HomeAssistantError(str(err)) from err
        self.coordinator.data["rooms"][self._address] = room
        self.coordinator.async_set_updated_data(self.coordinator.data)


class HeadProgramSelect(HeadEntity, SelectEntity):
    """Programme appliqué à la tête de vanne HD (écrit dans la centrale, pas de planning côté HA)."""

    _attr_translation_key = "program"
    key = "program_select"

    def _label(self, n: int) -> str:
        name = self.coordinator.data["programs"].get(n)
        return f"{n} · {name}" if name else str(n)

    @property
    def options(self):
        return [self._label(n) for n in range(1, 23)]

    @property
    def current_option(self):
        return self._label(self._head.program)

    async def async_select_option(self, option: str):
        number = int(option.split(" ")[0])
        try:
            head = await self.coordinator.client.set_head(self._address, program=number)
        except (ConnectionError, ValueError) as err:
            raise HomeAssistantError(str(err)) from err
        self.coordinator.data["heads"][self._address] = head
        self.coordinator.async_set_updated_data(self.coordinator.data)


class AllHeadsProgramSelect(CoordinatorEntity, SelectEntity):
    """Programme écrit dans toutes les têtes HD d'un coup (pratique pour basculer un jeu de programmes).

    Les têtes sont écrites l'une après l'autre, chacune relue pour vérification : comptez environ
    1 min pour ~5 têtes. Si la radio de la centrale sature, une écriture peut aboutir sans que
    l'accusé de réception revienne à temps (l'action signale alors une erreur alors que le programme
    a bien changé) ; il suffit de revérifier l'état des têtes.
    """

    _attr_has_entity_name = True
    _attr_translation_key = "all_heads_program"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_all_heads_program_select"
        self._attr_device_info = hub_device_info(entry)

    def _label(self, n: int) -> str:
        name = self.coordinator.data["programs"].get(n)
        return f"{n} · {name}" if name else str(n)

    @property
    def options(self):
        return [self._label(n) for n in range(1, 23)]

    @property
    def current_option(self):
        # une seule valeur si toutes les têtes partagent le même programme, sinon « inconnu »
        programs = {h.program for h in (self.coordinator.data or {}).get("heads", {}).values()}
        return self._label(next(iter(programs))) if len(programs) == 1 else None

    async def async_select_option(self, option: str):
        number = int(option.split(" ")[0])
        errors = []
        for address in list(self.coordinator.data["heads"]):
            try:
                self.coordinator.data["heads"][address] = await self.coordinator.client.set_head(address, program=number)
            except (ConnectionError, ValueError) as err:
                errors.append(f"{address}: {err}")
        self.coordinator.async_set_updated_data(self.coordinator.data)
        if errors:
            raise HomeAssistantError("; ".join(errors))
