from __future__ import annotations

import logging
import time
from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, RADIO_INTERVAL_SECONDS, SCAN_INTERVAL_SECONDS
from .protocol import PocketHomeClient

_LOGGER = logging.getLogger(__name__)
PROGRAM_TTL = 3600  # les noms de programmes changent rarement


class PocketHomeCoordinator(DataUpdateCoordinator):
    """data = {"rooms": {adresse: Room}, "heads": {adresse: Head}, "modes": Modes, "programs": {numéro: nom}}"""

    def __init__(self, hass: HomeAssistant, client: PocketHomeClient, radio: bool = True) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=timedelta(seconds=SCAN_INTERVAL_SECONDS))
        self.client = client
        self.radio = radio  # option « relevé radio toutes les 10 min »
        self.rated_power: dict[int, float | None] = {}  # adresse -> W, saisi dans HA (entité RatedPower)
        self._radio_at = time.monotonic()  # dernier relevé radio (le premier a lieu 10 min après le démarrage, pour ne pas le retarder)
        self._programs: dict[int, tuple[str, float]] = {}  # numéro -> (nom, instant de lecture)

    async def _program_names(self, rooms) -> dict[int, str]:
        now = time.monotonic()
        # noms des programmes des pièces, plus un programme inconnu par cycle (liste du select)
        todo = {r.program for r in rooms} | set(sorted(set(range(1, 23)) - self._programs.keys())[:1])
        for n in todo:
            name, at = self._programs.get(n, (None, 0.0))
            if name is None or now - at > PROGRAM_TTL:
                try:
                    name = (await self.client.program(n)).name
                except (ConnectionError, ValueError):
                    continue  # on garde l'ancien nom
                self._programs[n] = (name, now)
        return {n: v[0] for n, v in self._programs.items()}

    async def _radio_rooms(self, rooms):
        """Toutes les RADIO_INTERVAL_SECONDS : relevé radio des thermostats joignables (le cache de la centrale est sinon périmé)."""
        now = time.monotonic()
        if not self.radio or now - self._radio_at < RADIO_INTERVAL_SECONDS:
            return rooms
        self._radio_at = now  # même en cas d'échec : pas de nouvel essai à la minute suivante
        try:
            fresh = {r.address: r for r in await self.client.refresh_rooms()}
        except (ConnectionError, ValueError) as err:
            _LOGGER.warning("relevé radio impossible : %s", err)
            return rooms
        return [fresh.get(r.address, r) for r in rooms]

    async def _async_update_data(self):
        try:
            rooms = await self.client.rooms()
            rooms = await self._radio_rooms(rooms)
            heads = await self.client.heads()
            modes = await self.client.modes()
            programs = await self._program_names(rooms + heads)
        except (ConnectionError, ValueError) as err:
            raise UpdateFailed(str(err)) from err
        return {"rooms": {r.address: r for r in rooms}, "heads": {h.address: h for h in heads}, "modes": modes, "programs": programs}

    async def async_refresh_thermostats(self) -> None:
        """Après un changement de mode : actualisation radio, pièce par pièce (les thermostats sinon n'apprennent le mode qu'à leur prochain contact)."""
        try:
            rooms = await self.client.refresh_rooms()
        except (ConnectionError, ValueError) as err:
            _LOGGER.warning("actualisation des thermostats impossible : %s", err)
            return
        data = dict(self.data)
        data["rooms"] = {**data["rooms"], **{r.address: r for r in rooms}}
        self.async_set_updated_data(data)
