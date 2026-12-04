"""Sensor platform for Baby Link."""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import BabyLinkCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensor platform."""
    coordinator: BabyLinkCoordinator = hass.data[DOMAIN][entry.entry_id]

    sensors = [
        BabyTodayFeedsSensor(coordinator, entry),
        BabyTodayDiapersSensor(coordinator, entry),
        BabyTodaySleepHoursSensor(coordinator, entry),
        BabyLastFeedSensor(coordinator, entry),
        BabyLastDiaperSensor(coordinator, entry),
        BabySleepStateSensor(coordinator, entry),
        *(
            BabyTimestampSensor(coordinator, entry, key, icon, getter)
            for key, icon, getter in TIMESTAMP_SENSORS
        ),
    ]
    async_add_entities(sensors)


class BabyBaseSensor(CoordinatorEntity[BabyLinkCoordinator], SensorEntity):
    """Base class for Baby Link sensors."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: BabyLinkCoordinator, entry: ConfigEntry, key: str
    ) -> None:
        """Initialize base sensor."""
        super().__init__(coordinator)
        
        baby_id = entry.data["baby_id"]
        baby_name = (
            coordinator.data.get("name", "Baby") if coordinator.data else "Baby"
        )

        self._attr_unique_id = f"{baby_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, baby_id)},
            name=baby_name,
            manufacturer="Baby Link",
            model="Baby Link",
        )

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        return super().available and self.coordinator.data is not None


class BabyTodayFeedsSensor(BabyBaseSensor):
    """Sensor for total feeds today."""

    _attr_icon = "mdi:baby-bottle"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(self, coordinator: BabyLinkCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "today_feeds")
        self._attr_name = "Today Feeds"

    @property
    def native_value(self) -> int | None:
        if not self.coordinator.data:
            return None
        summary = self.coordinator.data.get("today_summary", {})
        return summary.get("total_feeds", 0)


class BabyTodayDiapersSensor(BabyBaseSensor):
    """Sensor for total diapers today."""

    _attr_icon = "mdi:human-baby-changing-table"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(self, coordinator: BabyLinkCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "today_diapers")
        self._attr_name = "Today Diapers"

    @property
    def native_value(self) -> int | None:
        if not self.coordinator.data:
            return None
        summary = self.coordinator.data.get("today_summary", {})
        return summary.get("total_diapers", 0)


class BabyTodaySleepHoursSensor(BabyBaseSensor):
    """Sensor for sleep hours today."""

    _attr_icon = "mdi:clock-time-four-outline"
    _attr_native_unit_of_measurement = "h"
    _attr_state_class = SensorStateClass.TOTAL

    def __init__(self, coordinator: BabyLinkCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "today_sleep_hours")
        self._attr_name = "Today Sleep Hours"

    @property
    def native_value(self) -> float | None:
        if not self.coordinator.data:
            return None
        summary = self.coordinator.data.get("today_summary", {})
        mins = summary.get("total_sleep_mins", 0)
        return round(mins / 60, 1)


class BabyLastFeedSensor(BabyBaseSensor):
    """Sensor timestamp for last feed."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:clock-outline"

    def __init__(self, coordinator: BabyLinkCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "last_feed_time")
        self._attr_name = "Last Feed Time"

    @property
    def native_value(self) -> datetime | None:
        if not self.coordinator.data:
            return None
        events = self.coordinator.data.get("last_events", {})
        time_str = events.get("last_feed", {}).get("time")
        if not time_str:
            return None
        return datetime.fromisoformat(time_str.replace("Z", "+00:00"))

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if not self.coordinator.data:
            return None
        feed = self.coordinator.data.get("last_events", {}).get("last_feed", {})
        return {
            "type": feed.get("type", "unknown"),
            "amount_ml": feed.get("amount_ml", 0),
        }


class BabyLastDiaperSensor(BabyBaseSensor):
    """Sensor timestamp for last diaper."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:clock-outline"

    def __init__(self, coordinator: BabyLinkCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "last_diaper_time")
        self._attr_name = "Last Diaper Time"

    @property
    def native_value(self) -> datetime | None:
        if not self.coordinator.data:
            return None
        events = self.coordinator.data.get("last_events", {})
        time_str = events.get("last_diaper", {}).get("time")
        if not time_str:
            return None
        return datetime.fromisoformat(time_str.replace("Z", "+00:00"))

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if not self.coordinator.data:
            return None
        diaper = self.coordinator.data.get("last_events", {}).get("last_diaper", {})
        return {
            "condition": diaper.get("condition", "unknown"),
        }

SLEEP_STATES = ["awake", "nap", "night", "night_waking"]


def _parse_ts(value: Any) -> datetime | None:
    """Parse an ISO timestamp from the API ("Z" or offset); None if missing or invalid."""
    if not isinstance(value, str) or not value:
        return None
    return dt_util.parse_datetime(value.replace("Z", "+00:00"))


def _current(data: dict[str, Any]) -> dict[str, Any]:
    return data.get("current_state") or {}


def _predictions(data: dict[str, Any]) -> dict[str, Any]:
    return data.get("predictions") or {}


# (translation key / unique id suffix, icon, value from the API summary)
TIMESTAMP_SENSORS: list[tuple[str, str, Callable[[dict[str, Any]], Any]]] = [
    ("last_fell_asleep", "mdi:sleep", lambda d: _current(d).get("last_fell_asleep")),
    ("last_woke_up", "mdi:weather-sunny", lambda d: _current(d).get("last_woke_up")),
    ("next_bedtime", "mdi:bed-clock", lambda d: _predictions(d).get("next_bedtime")),
    ("next_nap", "mdi:sleep", lambda d: _predictions(d).get("next_nap")),
    ("next_wake", "mdi:alarm", lambda d: _predictions(d).get("next_wake")),
]


class BabySleepStateSensor(BabyBaseSensor):
    """Awake, nap, night or night waking.

    Unlike the Sleeping binary sensor, this tells a daytime nap from the night.
    """

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = SLEEP_STATES
    _attr_icon = "mdi:sleep"
    _attr_translation_key = "sleep_state"

    def __init__(self, coordinator: BabyLinkCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "sleep_state")

    @property
    def native_value(self) -> str | None:
        if not self.coordinator.data:
            return None
        current = _current(self.coordinator.data)
        state = current.get("state")
        if state in SLEEP_STATES:
            return state
        # Older API without "state": derive it from the legacy fields
        if not current.get("is_sleeping"):
            return "awake"
        return "nap" if current.get("current_sleep_type") == "Siesta" else "night"


class BabyTimestampSensor(BabyBaseSensor):
    """A point in time from the summary: last sleep times or a prediction."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(
        self,
        coordinator: BabyLinkCoordinator,
        entry: ConfigEntry,
        key: str,
        icon: str,
        getter: Callable[[dict[str, Any]], Any],
    ) -> None:
        super().__init__(coordinator, entry, key)
        self._attr_translation_key = key
        self._attr_icon = icon
        self._getter = getter

    @property
    def native_value(self) -> datetime | None:
        if not self.coordinator.data:
            return None
        return _parse_ts(self._getter(self.coordinator.data))
