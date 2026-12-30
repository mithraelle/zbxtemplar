from __future__ import annotations

import re
from collections.abc import Iterable
from enum import IntEnum, StrEnum
from typing import Self, TYPE_CHECKING

from zbxtemplar.dicts.Schema import FieldPolicy, SchemaField, SubsetBy
from zbxtemplar.zabbix.ZbxEntity import ZbxEntity, WithTags
from zbxtemplar.zabbix.Trigger import Trigger, TriggerPriority
from zbxtemplar.zabbix.Inventory import InventoryField
from zbxtemplar.zabbix.ItemSource import Dependent, ItemSource, ItemType

if TYPE_CHECKING:
    from zbxtemplar.zabbix.Template import ValueMap
    from zbxtemplar.zabbix.Host import HostInterface
    from zbxtemplar.zabbix.macro import Macro


_TIME = re.compile(r"([01]?\d|2[0-3]):[0-5]\d|24:00")


class ValueType(StrEnum):
    """Data type of the collected item value."""

    FLOAT = "FLOAT"
    CHAR = "CHAR"
    LOG = "LOG"
    UNSIGNED = "UNSIGNED"
    TEXT = "TEXT"
    BINARY = "BINARY"
    JSON = "JSON"  # Zabbix 8.0+


class Weekday(IntEnum):
    """Day of the week, numbered as in Zabbix."""

    MONDAY = 1
    TUESDAY = 2
    WEDNESDAY = 3
    THURSDAY = 4
    FRIDAY = 5
    SATURDAY = 6
    SUNDAY = 7


class TimePeriod:
    """Days of the week and hours. Can also be the value of a macro."""

    def __init__(self, day_from: Weekday | int, day_to: Weekday | int | None = None,
                 time_from: str = "00:00", time_to: str = "24:00"):
        """
        Args:
            day_from: First day, e.g. ``Weekday.MONDAY``.
            day_to: Last day; defaults to ``day_from`` only.
            time_from: Start time, e.g. ``"09:00"``.
            time_to: End time, e.g. ``"18:00"``.
        """
        for time in (time_from, time_to):
            if not _TIME.fullmatch(time):
                raise ValueError(f"Invalid time '{time}', expected HH:MM")
        self.day_from = day_from
        self.day_to = day_to
        self.time_from = time_from
        self.time_to = time_to

    def __str__(self):
        days = self.day_from if self.day_to is None else f"{self.day_from}-{self.day_to}"
        return f"{days},{self.time_from}-{self.time_to}"


class Item(ZbxEntity, WithTags):
    """Zabbix monitoring item. UUID is derived from key, not name.

    The host is set automatically when the item is registered via
    ``Template.add_item()`` or ``Host.add_item()``.
    """

    # Drives Comparator only; see Template._SCHEMA for the IGNORE convention.
    _SCHEMA = [
        SchemaField("name", type=str),
        SchemaField("key", type=str),
        SchemaField("uuid", type=str),
        SchemaField("type", type=ItemType),
        SchemaField("value_type", type=ValueType),
        SchemaField("history", type=str),
        SchemaField("trends", type=str),
        SchemaField("inventory_link", type=str),
        SchemaField("delay", type=str, api_default="1m"),
        SchemaField("units", type=str, api_default=""),
        SchemaField("description", type=str, api_default=""),
        SchemaField("status", type=str, api_default="ENABLED"),
        SchemaField("tags"),
        SchemaField("triggers", policy=SubsetBy("name")),
        SchemaField("interface_ref", policy=FieldPolicy.IGNORE),
        SchemaField("request_method", type=str, api_default="GET"),
        SchemaField("posts", type=str, api_default=""),
        SchemaField("post_type", type=str, api_default="RAW"),
        SchemaField("username", type=str, api_default=""),
        SchemaField("password", type=str, api_default=""),
        SchemaField("status_codes", type=str, api_default="200"),
        SchemaField("follow_redirects", type=str, api_default="YES"),
        SchemaField("retrieve_mode", type=str, api_default="BODY"),
        SchemaField("output_format", type=str, api_default="RAW"),
        SchemaField("http_proxy", type=str, api_default=""),
        SchemaField("verify_peer", type=str, api_default="NO"),
        SchemaField("verify_host", type=str, api_default="NO"),
        SchemaField("ssl_cert_file", type=str, api_default=""),
        SchemaField("ssl_key_file", type=str, api_default=""),
        SchemaField("ssl_key_password", type=str, api_default=""),
    ]

    def __init__(self, name: str, key: str, host: str = "",
                 type: ItemType | ItemSource = ItemType.ZABBIX_PASSIVE,
                 value_type: ValueType = ValueType.UNSIGNED,
                 history: str | Macro = "31d", trends: str | Macro = "365d"):
        """
        Args:
            name: Display name.
            key: Zabbix item key, e.g. ``system.cpu.util[,,avg1]``. Used with host as UUID seed.
            host: Owner template or host technical name. Set automatically by add_item().
            type: Collection method: an ItemType, or an object with its settings, e.g. ``SnmpAgent(oid)``.
            value_type: Data type of collected value; defaults to UNSIGNED.
            history: History retention period, e.g. ``"90d"``.
            trends: Trend retention period, e.g. ``"365d"``.
        """
        super().__init__(name, uuid_seed=f"{host}/{key}")
        self.key = key
        self._host = host
        self.type = type
        self.value_type = value_type
        self.history = str(history)
        self.trends = str(trends)
        self.triggers: list[Trigger] = []
        self._intervals: list[str] = []
        if isinstance(type, ItemSource):
            self.type = type.type
            for field, value in type.to_dict(host).items():
                setattr(self, field, value)

    def link_interface(self, interface: HostInterface) -> Self:
        """Bind item to a specific host interface. Required for SNMP/IPMI items."""
        self.interface_ref = interface.interface_ref
        return self

    def link_value_map(self, value_map: ValueMap) -> Self:
        """Attach a value map to this item for display value translation."""
        self.valuemap = {"name": value_map.name}
        return self

    def set_inventory_link(self, field: InventoryField) -> Self:
        """Use this item value to populate a host inventory field in automatic mode. Pass an `InventoryField` member from a versioned catalog."""
        self.inventory_link = str(field).upper()
        return self

    def set_delay(self, delay: str | Macro) -> Self:
        """Set the update interval, e.g. ``"30s"``, ``"5m"`` or ``"{$POLL_INTERVAL}"``. Zabbix defaults to ``1m``."""
        self.delay = str(delay)
        return self

    def add_flexible_interval(self, interval: str | Macro, period: TimePeriod | Macro) -> Self:
        """Use a different update interval during a time period. Can be called several times.

        Args:
            interval: Update interval for this period, e.g. ``"10s"``; ``"0"`` stops polling.
            period: Days and hours when it applies, or a macro that holds them.
        """
        self._intervals.append(f"{interval}/{period}")
        return self

    def add_scheduling_interval(self, *, month_days: int | Iterable[int] | None = None,
                                weekdays: Weekday | int | Iterable[int] | None = None,
                                hours: int | Iterable[int] | None = None,
                                minutes: int | Iterable[int] | None = None,
                                seconds: int | Iterable[int] | None = None) -> Self:
        """Also check at exact times, in addition to the update interval. Can be called several times.

        Each argument is one number or several, e.g. ``hours=9``, ``hours=[9, 23]`` or
        ``minutes=range(0, 60, 5)``.

        Args:
            month_days: Days of the month, 1 to 31.
            weekdays: Days of the week, e.g. ``Weekday.MONDAY``.
            hours: Hours, 0 to 23.
            minutes: Minutes, 0 to 59.
            seconds: Seconds, 0 to 59.
        """
        schedule = ""
        for prefix, name, values, allowed in (
            ("md", "month_days", month_days, range(1, 32)),
            ("wd", "weekdays", weekdays, range(1, 8)),
            ("h", "hours", hours, range(24)),
            ("m", "minutes", minutes, range(60)),
            ("s", "seconds", seconds, range(60)),
        ):
            if values is None:
                continue
            values = [values] if isinstance(values, int) else list(values)
            if not values or any(v not in allowed for v in values):
                raise ValueError(f"Item '{self.key}': invalid {name} {values}, "
                                 f"expected {allowed[0]} to {allowed[-1]}")
            schedule += prefix + ",".join(map(str, values))
        if not schedule:
            raise ValueError(f"Item '{self.key}': scheduling interval is empty")
        self._intervals.append(schedule)
        return self

    def set_units(self, units: str) -> Self:
        """Set the display units, e.g. ``"%"``, ``"B"`` or ``"bps"``."""
        self.units = units
        return self

    def set_description(self, description: str) -> Self:
        """Set the item description shown in the Zabbix UI."""
        self.description = description
        return self

    def set_state(self, enabled: bool = True) -> Self:
        """Enable or disable the item."""
        self.status = "ENABLED" if enabled else "DISABLED"
        return self

    def to_dict(self, skip_uuid=False):
        result = super().to_dict(skip_uuid)
        if self._intervals:
            result["delay"] = ";".join([result.get("delay", "1m"), *self._intervals])
        return result

    @classmethod
    def from_dict(cls, data: dict, host: str = ""):
        item = cls(
            name=data["name"],
            key=data["key"],
            host=host,
            type=ItemType(data.get("type", "ZABBIX_PASSIVE")),
            value_type=ValueType(data.get("value_type", "UNSIGNED")),
            history=data.get("history", "31d"),
            trends=data.get("trends", "365d"),
        )
        for t in data.get("tags", []):
            item.add_tag(t["tag"], t.get("value", ""))
        for tr in data.get("triggers", []):
            item.triggers.append(Trigger.from_dict(tr, host=host))
        if "inventory_link" in data:
            item.inventory_link = str(data["inventory_link"])
        item._load_rest(data)
        return item


class WithItems:
    def __init__(self):
        super().__init__()
        self.items: list[Item] = []

    def add_item(self, name: str, key: str,
                 type: ItemType | ItemSource = ItemType.ZABBIX_PASSIVE,
                 value_type: ValueType = ValueType.UNSIGNED,
                 history: str | Macro = "31d", trends: str | Macro = "365d") -> Item:
        """Create, register and return an Item owned by this entity. Raises on duplicate key."""
        if any(i.key == key for i in self.items):
            raise ValueError(
                f"Duplicate item key '{key}' on '{self.name}'"
            )
        if isinstance(type, Dependent) and not any(i is type.master for i in self.items):
            raise ValueError(
                f"Item '{key}' depends on item '{type.master.key}' not owned by '{self.name}'"
            )
        item = Item(name, key, host=self.name, type=type,
                    value_type=value_type, history=history, trends=trends)
        self.items.append(item)
        return item
