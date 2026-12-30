from __future__ import annotations

from enum import StrEnum
from typing import Self

from zbxtemplar.zabbix.ZbxEntity import ZbxEntity, YesNo, WithTags, WithGroups
from zbxtemplar.zabbix.macro import Macro, WithMacros
from zbxtemplar.zabbix.Trigger import WithTriggers
from zbxtemplar.zabbix.Graph import WithGraphs
from zbxtemplar.zabbix.Item import Item, WithItems
from zbxtemplar.zabbix.Inventory import InventoryMode, WithInventory
from zbxtemplar.zabbix.Template import Template, ValueMap, WithTemplates, WithValueMaps


class HostGroup(ZbxEntity):
    """Zabbix host group. Created automatically by the executor if missing."""

    def __init__(self, name: str):
        super().__init__(name)

    @classmethod
    def from_dict(cls, data: dict):
        return cls(data["name"])


_interface_counter = 0


class HostInterface:
    type: str
    default_port: str

    def __init__(self, ip: str | Macro | None = None, dns: str | Macro = "", port: str | Macro | None = None, useip: bool = True):
        """
        Args:
            ip: IP address; used when ``useip`` is True. 127.0.0.1 when neither ip nor dns is given.
            dns: DNS name; used when ``useip`` is False.
            port: Port number; when not given, the standard port of the interface type.
            useip: Connect by IP address (True) or by DNS name (False).
        """
        dns = str(dns)
        if ip is None:
            if useip and dns:
                raise ValueError(f"dns '{dns}' is given without ip: add useip=False to connect by DNS name")
            ip = "127.0.0.1"
        ip = str(ip)
        if useip and not ip:
            raise ValueError("ip is required when useip=True")
        if not useip and not dns:
            raise ValueError("dns is required when useip=False")
        global _interface_counter
        _interface_counter += 1
        self.interface_ref = f"if{_interface_counter}"
        self.ip = ip
        self.dns = dns
        self.port = self.default_port if port is None else str(port)
        self.useip = YesNo.YES if useip else YesNo.NO

    def to_dict(self) -> dict:
        return {
            "type": self.type,
            "useip": self.useip.value,
            "ip": self.ip,
            "dns": self.dns,
            "port": self.port,
            "interface_ref": self.interface_ref,
        }


class AgentInterface(HostInterface):
    """Zabbix agent (passive or active) monitoring interface. Default port 10050."""

    type = "ZABBIX"
    default_port = "10050"


class IpmiInterface(HostInterface):
    """IPMI monitoring interface. Default port 623."""

    type = "IPMI"
    default_port = "623"


class JmxInterface(HostInterface):
    """JMX monitoring interface. Default port 12345."""

    type = "JMX"
    default_port = "12345"


class SnmpAuthProtocol(StrEnum):
    """SNMPv3 authentication protocol."""

    MD5 = "MD5"
    SHA1 = "SHA1"
    SHA224 = "SHA224"
    SHA256 = "SHA256"
    SHA384 = "SHA384"
    SHA512 = "SHA512"


class SnmpPrivacyProtocol(StrEnum):
    """SNMPv3 privacy (encryption) protocol."""

    DES = "DES"
    AES128 = "AES128"
    AES192 = "AES192"
    AES256 = "AES256"
    AES192C = "AES192C"
    AES256C = "AES256C"


class _SnmpInterface(HostInterface):
    type = "SNMP"
    default_port = "161"
    version: str

    def __init__(self, *address):
        super().__init__(*address)
        self._details: dict[str, str] = {"version": self.version}

    def _set(self, **fields) -> Self:
        for name, value in fields.items():
            if value is None:
                raise ValueError(f"SNMP {name} is None")
            self._details[name] = str(value)
        return self

    def set_bulk(self, enabled: bool = True) -> Self:
        """Enable or disable combined requests. Zabbix enables them by default."""
        return self._set(bulk=YesNo.YES if enabled else YesNo.NO)

    def to_dict(self) -> dict:
        return {**super().to_dict(), "details": dict(self._details)}


class SnmpV1Interface(_SnmpInterface):
    """SNMPv1 monitoring interface. Default port 161."""

    version = "SNMPV1"

    def __init__(self, community: str | Macro, ip: str | Macro | None = None, dns: str | Macro = "",
                 port: str | Macro | None = None, useip: bool = True):
        """
        Args:
            community: SNMP community, e.g. ``"{$SNMP_COMMUNITY}"``.
            ip, dns, port, useip: See HostInterface.
        """
        super().__init__(ip, dns, port, useip)
        if str(community) == "":
            raise ValueError("SNMP community is empty")
        self._set(community=community)


class SnmpV2Interface(SnmpV1Interface):
    """SNMPv2c monitoring interface. Default port 161."""

    version = "SNMPV2"

    def set_max_repetitions(self, count: int) -> Self:
        """Set the max repetition count of bulk requests. Zabbix defaults to 10."""
        return self._set(max_repetitions=count)


class SnmpV3Interface(_SnmpInterface):
    """SNMPv3 monitoring interface. Default port 161."""

    version = "SNMPV3"

    def __init__(self, security_name: str | Macro, ip: str | Macro | None = None, dns: str | Macro = "",
                 port: str | Macro | None = None, useip: bool = True):
        """
        Args:
            security_name: SNMPv3 user name.
            ip, dns, port, useip: See HostInterface.
        """
        super().__init__(ip, dns, port, useip)
        self._set(securityname=security_name)

    def set_auth(self, protocol: SnmpAuthProtocol, passphrase: str | Macro) -> Self:
        """Authenticate the user."""
        self._set(authprotocol=protocol, authpassphrase=passphrase)
        self._details.setdefault("securitylevel", "AUTHNOPRIV")
        return self

    def set_privacy(self, protocol: SnmpPrivacyProtocol, passphrase: str | Macro) -> Self:
        """Encrypt the traffic. Needs ``set_auth()`` first."""
        if "authprotocol" not in self._details:
            raise ValueError("SNMP privacy needs set_auth() first")
        return self._set(privprotocol=protocol, privpassphrase=passphrase, securitylevel="AUTHPRIV")

    def set_context(self, name: str | Macro) -> Self:
        """Set the context name."""
        return self._set(contextname=name)

    def set_max_repetitions(self, count: int) -> Self:
        """Set the max repetition count of bulk requests. Zabbix defaults to 10."""
        return self._set(max_repetitions=count)


class Host(ZbxEntity, WithTags, WithMacros, WithGroups, WithTriggers, WithGraphs, WithTemplates, WithItems, WithValueMaps, WithInventory):
    """Zabbix host definition. Exported without UUID — Zabbix rejects UUIDs on hosts."""

    def __init__(self, name: str, groups: list[HostGroup]):
        super().__init__(name)
        self.host = name
        self.interfaces: list[HostInterface] = []
        self.groups = groups
        self._default_interfaces: dict[str, HostInterface] = {}

    def link_interface(self, interface: HostInterface, default: bool = False):
        """Link a monitoring interface to this host. The first linked of each type becomes the default of that type unless overridden.

        Args:
            interface: AgentInterface or other HostInterface subclass.
            default: Force this interface to be the default of its type.
        """
        if any(i.interface_ref == interface.interface_ref for i in self.interfaces):
            raise ValueError(
                f"Duplicate interface ref '{interface.interface_ref}' on host '{self.name}'"
            )
        self.interfaces.append(interface)
        if default or interface.type not in self._default_interfaces:
            self._default_interfaces[interface.type] = interface
        return self

    def interfaces_to_list(self):
        return [
            {**iface.to_dict(), "default": YesNo.YES.value if iface is self._default_interfaces[iface.type] else YesNo.NO.value}
            for iface in self.interfaces
        ]

    def to_dict(self, **kwargs):
        self._check_inventory_coherence()
        return super().to_dict(skip_uuid=True)

    def _check_inventory_coherence(self):
        if self.inventory_mode is None:
            if self.inventory:
                raise ValueError(
                    f"Host '{self.name}' uses inventory data but inventory_mode is not set"
                )
            return
        if self.inventory_mode == InventoryMode.DISABLED and self.inventory:
            raise ValueError(
                f"Host '{self.name}' has inventory fields but inventory_mode is DISABLED"
            )

    @classmethod
    def from_dict(cls, data: dict):
        groups = [HostGroup(g["name"]) for g in data.get("groups", [])]
        host = cls(name=data["name"], groups=groups)
        for m in data.get("macros", []):
            macro = Macro.from_dict(m)
            host.macros[macro.name] = macro
        for t in data.get("tags", []):
            host.add_tag(t["tag"], t.get("value", ""))
        for tname in data.get("templates", []):
            host.templates.append(Template(name=tname["name"], groups=[]))
        for i in data.get("items", []):
            host.items.append(Item.from_dict(i, host=data["name"]))
        if "inventory_mode" in data:
            host.inventory_mode = InventoryMode(data["inventory_mode"])
        for field, value in data.get("inventory", {}).items():
            host.inventory[field] = value
        return host
