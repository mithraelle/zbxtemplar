from __future__ import annotations

from enum import StrEnum
from typing import Self, TYPE_CHECKING

from zbxtemplar.dicts.Schema import FieldPolicy, SchemaField, SubsetBy
from zbxtemplar.zabbix.ZbxEntity import ZbxEntity, WithTags
from zbxtemplar.zabbix.Trigger import Trigger, TriggerPriority
from zbxtemplar.zabbix.Inventory import InventoryField

if TYPE_CHECKING:
    from zbxtemplar.zabbix.Template import ValueMap
    from zbxtemplar.zabbix.Host import HostInterface


class ItemType(StrEnum):
    """Item collection method (how Zabbix gathers the value)."""

    ZABBIX_PASSIVE = "ZABBIX_PASSIVE"
    TRAP = "TRAP"
    SIMPLE = "SIMPLE"
    INTERNAL = "INTERNAL"
    ZABBIX_ACTIVE = "ZABBIX_ACTIVE"
    EXTERNAL = "EXTERNAL"
    ODBC = "ODBC"
    IPMI = "IPMI"
    SSH = "SSH"
    TELNET = "TELNET"
    CALCULATED = "CALCULATED"
    JMX = "JMX"
    SNMP_TRAP = "SNMP_TRAP"
    DEPENDENT = "DEPENDENT"
    HTTP_AGENT = "HTTP_AGENT"
    SNMP_AGENT = "SNMP_AGENT"
    ITEM_TYPE_SCRIPT = "SCRIPT"
    ITEM_TYPE_BROWSER = "BROWSER"
    TELEMETRY_QUERY = "TELEMETRY_QUERY"  # Zabbix 8.0+


class ValueType(StrEnum):
    """Data type of the collected item value."""

    FLOAT = "FLOAT"
    CHAR = "CHAR"
    LOG = "LOG"
    UNSIGNED = "UNSIGNED"
    TEXT = "TEXT"
    BINARY = "BINARY"
    JSON = "JSON"  # Zabbix 8.0+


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
    ]

    def __init__(self, name: str, key: str, host: str = "",
                 type: ItemType = ItemType.ZABBIX_PASSIVE,
                 value_type: ValueType = ValueType.UNSIGNED,
                 history: str = "90d", trends: str = "365d"):
        """
        Args:
            name: Display name.
            key: Zabbix item key, e.g. ``system.cpu.util[,,avg1]``. Used with host as UUID seed.
            host: Owner template or host technical name. Set automatically by add_item().
            type: Collection method; defaults to ZABBIX_PASSIVE.
            value_type: Data type of collected value; defaults to UNSIGNED.
            history: History retention period, e.g. ``"90d"``.
            trends: Trend retention period, e.g. ``"365d"``.
        """
        super().__init__(name, uuid_seed=f"{host}/{key}")
        self.key = key
        self._host = host
        self.type = type
        self.value_type = value_type
        self.history = history
        self.trends = trends
        self.triggers: list[Trigger] = []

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

    def set_delay(self, delay: str) -> Self:
        """Set the update interval, e.g. ``"30s"``, ``"5m"`` or ``"{$POLL_INTERVAL}"``. Zabbix defaults to ``1m``."""
        self.delay = delay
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

    @classmethod
    def from_dict(cls, data: dict, host: str = ""):
        item = cls(
            name=data["name"],
            key=data["key"],
            host=host,
            type=ItemType(data.get("type", "ZABBIX_PASSIVE")),
            value_type=ValueType(data.get("value_type", "UNSIGNED")),
            history=data.get("history", "90d"),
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
                 type: ItemType = ItemType.ZABBIX_PASSIVE,
                 value_type: ValueType = ValueType.UNSIGNED,
                 history: str = "90d", trends: str = "365d") -> Item:
        """Create, register and return an Item owned by this entity. Raises on duplicate key."""
        if any(i.key == key for i in self.items):
            raise ValueError(
                f"Duplicate item key '{key}' on '{self.name}'"
            )
        item = Item(name, key, host=self.name, type=type,
                    value_type=value_type, history=history, trends=trends)
        self.items.append(item)
        return item
