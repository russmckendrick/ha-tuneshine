"""Exercise device polling through the HA coordinator."""

from datetime import timedelta
from unittest.mock import AsyncMock

import pytest
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.tuneshine.api import TuneshineError
from custom_components.tuneshine.coordinator import TuneshineCoordinator

from .conftest import IDLE_STATE, playing_state


async def test_poll_backoff_and_recovery(hass, config_entry):
    client = AsyncMock()
    client.get_state.side_effect = [
        IDLE_STATE,
        *[TuneshineError("offline") for _ in range(4)],
        playing_state(),
        TuneshineError("offline"),
    ]
    coordinator = TuneshineCoordinator(hass, config_entry, client)
    for count, seconds in enumerate((15, 30, 60, 120, 120, 15, 30), start=1):
        await coordinator.async_refresh()
        assert client.get_state.await_count == count
        assert coordinator.update_interval == timedelta(seconds=seconds)
        assert coordinator.last_update_success == (count not in (4, 5))
        assert coordinator.is_playing == (count >= 6)


async def test_no_cache_on_startup(hass, config_entry):
    client = AsyncMock()
    client.get_state.side_effect = TuneshineError("offline")
    coordinator = TuneshineCoordinator(hass, config_entry, client)
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()
    assert coordinator.data is None
