# Templates & Hosts

`self.*` calls below are `TemplarModule` methods called from inside `compose()`.

## Imports

```python
from zbxtemplar.modules import TemplarModule
from zbxtemplar.zabbix import TemplateGroup, HostGroup, AgentInterface, MacroType, InventoryMode
from zbxtemplar.zabbix.Template import ValueMapType
from zbxtemplar.catalog.zabbix_7_4 import InventoryField
```

## Groups

`TemplateGroup` and `HostGroup` are created automatically if missing when the executor imports
the YAML. All Zabbix-native objects (groups, templates, hosts, items, triggers, graphs,
dashboards, value maps) follow the same rule: `createMissing: true, updateExisting: true`.
Nothing is deleted on import: objects that exist in Zabbix but are missing from the file stay
as they are (`zbxtemplar-inquest` reports them). Template links are the one exception — see
[Linked templates](#linked-templates).

```python
tg = TemplateGroup("My Templates")
hg = HostGroup("My Hosts")
```

## Template

```python
template = self.add_template("My Template", groups=[tg])
template.add_tag("Service", "monitoring")  # value is optional, defaults to ""
```

Raises `ValueError` on duplicate name within the module.

### Macros

```python
m = template.add_macro("MY_MACRO", "value", "description")
m = template.add_macro("MY_SECRET", "s3cr3t", "desc", MacroType.SECRET_TEXT)
# MacroType: TEXT (default), SECRET_TEXT (alias: SECRET), VAULT
# Name is stored without braces; {$MY_MACRO} and MY_MACRO are equivalent

val = template.get_macro("MY_MACRO")   # searches: own → linked templates → module level
val.value                              # the macro value as string
```

### Value maps

```python
vm = template.add_value_map("Status Map")
vm.add_mapping("1", "UP", ValueMapType.EQUAL)
vm.add_mapping("0", "DOWN", ValueMapType.EQUAL)
# ValueMapType: EQUAL, GREATER_OR_EQUAL, LESS_OR_EQUAL, IN_RANGE, REGEXP, DEFAULT
```

### Linked templates

```python
template.link_template(other_template)
```

The links in the file are the complete list, for templates and hosts alike. On import, links
that exist in Zabbix but are not in the file are removed — including links added by hand in
the UI. A template or host with no links in the file loses all of its links.

Removing a link keeps the data: the items, triggers and graphs the unlinked template brought
stay on the template or host as its own copies, with their history; they just stop following
the unlinked template. Linking it again takes those copies back over.

## Host

```python
host = self.add_host("my-host", groups=[hg])
host.add_tag("env", "prod")               # value is optional, defaults to ""
host.link_template(template)
```

Raises `ValueError` on duplicate name within the module.

### Interfaces

```python
iface = AgentInterface(ip="192.168.1.10", port="10050")  # defaults: 127.0.0.1:10050
host.link_interface(iface)   # first added of each type becomes the default of that type
```

To connect by DNS name, pass `dns="..."` and `useip=False`.

`IpmiInterface` (port 623) and `JmxInterface` (port 12345) take the same arguments. SNMP has one
class per version (port 161), with the community or user name as the first argument:

```python
from zbxtemplar.zabbix import SnmpV2Interface, SnmpV3Interface, SnmpAuthProtocol, SnmpPrivacyProtocol

host.link_interface(SnmpV2Interface("{$SNMP_COMMUNITY}", ip="192.168.1.1"))   # or SnmpV1Interface

snmp_v3 = SnmpV3Interface("monitoring", ip="192.168.1.2")
snmp_v3.set_auth(SnmpAuthProtocol.SHA256, "{$SNMP_AUTH}")            # optional
snmp_v3.set_privacy(SnmpPrivacyProtocol.AES128, "{$SNMP_PRIVACY}")   # optional, after set_auth()
host.link_interface(snmp_v3)
```

The security level follows from `set_auth()` and `set_privacy()`. Also available: `set_bulk()`,
`set_max_repetitions()` (v2 and v3) and `set_context()` (v3). A setting you do not set is left out
of the export, so Zabbix uses its default; an empty string is exported as empty.

### Macros on hosts

Same API as templates. `get_macro()` searches own → linked templates → module level.

```python
m = host.add_macro("MY_HOST_MACRO", "value", "desc")
host.get_macro("MY_HOST_MACRO").value
```

### Inventory

Zabbix host inventory is a fixed set of ~70 asset-tracking fields (os, hardware, contact,
location, ...). Fields are populated manually via the host config, or automatically from
item values in `AUTOMATIC` mode (see `Item.set_inventory_link()` in
[`items_triggers.md`](items_triggers.md)).

```python
host.set_inventory_mode(InventoryMode.MANUAL)
host.set_inventory(InventoryField.OS, "Linux")
host.set_inventory(InventoryField.LOCATION, "DC1 Rack 12")
host.set_inventory(InventoryField.CONTACT, "ops@example.com")
```

**InventoryMode:** DISABLED, MANUAL, AUTOMATIC

**InventoryField** (from `zbxtemplar.catalog.zabbix_7_4`) covers the full Zabbix 7.4 field list: ALIAS, OS, OS_FULL, OS_SHORT,
HARDWARE, HARDWARE_FULL, SOFTWARE, SOFTWARE_FULL, SERIALNO_A, SERIALNO_B, TAG, ASSET_TAG,
MACADDRESS_A, MACADDRESS_B, CHASSIS, MODEL, VENDOR, HW_ARCH, CONTACT, LOCATION,
LOCATION_LAT, LOCATION_LON, NOTES, CONTRACT_NUMBER, INSTALLER_NAME, DEPLOYMENT_STATUS,
URL_A/B/C, HOST_NETWORKS, HOST_NETMASK, HOST_ROUTER, OOB_IP, OOB_NETMASK, OOB_ROUTER,
DATE_HW_PURCHASE / _INSTALL / _EXPIRY / _DECOMM, SITE_ADDRESS_A/B/C, SITE_CITY, SITE_STATE,
SITE_COUNTRY, SITE_ZIP, SITE_RACK, SITE_NOTES, POC_1_* and POC_2_* (NAME, EMAIL, PHONE_A/B,
CELL, SCREEN, NOTES), plus TYPE, TYPE_FULL, NAME, SOFTWARE_APP_A..E.

`Host.to_dict()` raises `ValueError` on two incoherent combinations that Zabbix would
silently drop on import:

- `inventory` fields set but `inventory_mode` left unset
- `inventory` fields set together with `InventoryMode.DISABLED`

An `inventory_link` set on a template/host item is **not** inspected: Zabbix harmlessly
ignores it when the host is in `MANUAL` or `DISABLED` mode, and the same template may be
reused across hosts of varying modes.