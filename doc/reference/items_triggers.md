# Items & Triggers

Items and triggers are built inside `compose()` and added to a `Template` or `Host` object.

## Imports

```python
from zbxtemplar.zabbix.Item import ItemType, TimePeriod, ValueType, Weekday
from zbxtemplar.zabbix.Trigger import TriggerPriority
from zbxtemplar.catalog.zabbix_7_4 import functions, InventoryField
```

## Item

```python
item = template.add_item(
    name="CPU load",
    key="system.cpu.load[,avg1]",
    type=ItemType.ZABBIX_PASSIVE,  # default
    value_type=ValueType.FLOAT,
    history="90d",
    trends="365d",
)
# also: host.add_item(...)
item.add_tag("Service", "monitoring")   # value optional, defaults to ""
```

**ItemType:** ZABBIX_PASSIVE, ZABBIX_ACTIVE, TRAP, SIMPLE, INTERNAL, EXTERNAL, ODBC, IPMI,
SSH, TELNET, CALCULATED, JMX, SNMP_TRAP, SNMP_AGENT, DEPENDENT, HTTP_AGENT,
ITEM_TYPE_SCRIPT, ITEM_TYPE_BROWSER

**ValueType:** UNSIGNED (default), FLOAT, CHAR, LOG, TEXT, BINARY

### Item types with settings

These item types take an object as `type`. Required settings are arguments; optional ones are
setters, which chain.

| Item type | Object | Optional setters |
|---|---|---|
| SNMP agent | `SnmpAgent(oid)` | |
| Dependent | `Dependent(master_item)` | |
| Calculated | `Calculated(formula)` | |
| HTTP agent | `HttpAgent(url)` | see below |
| Database monitor | `Odbc(query)` | `set_auth(username, password)` |
| SSH | `Ssh(script, username)` | `set_password()`, `set_key(public_file, private_file)` |
| Telnet | `Telnet(script, username)` | `set_password()` |
| Script | `Script(script)` | `add_parameter(name, value)` |
| Browser | `Browser(script)` | `add_parameter(name, value)` |
| JMX | `Jmx()` or `Jmx(endpoint)` | `set_auth(username, password)` |
| IPMI | `Ipmi(sensor)` | |

All of them are imported from `zbxtemplar.zabbix`. Other types need no settings: use `ItemType`,
e.g. `type=ItemType.TRAP`. The `ipmi.get` key has no sensor, so it takes `ItemType.IPMI`.

```python
from zbxtemplar.zabbix import SnmpAgent, Dependent, Calculated, HttpAgent, HttpMethod, HttpBodyType, HttpAuthType

template.add_item("Uptime", "snmp.uptime", type=SnmpAgent("1.3.6.1.2.1.1.3.0"))

status = template.add_item("Status", "app.status", type=HttpAgent("{$APP_URL}/status"), value_type=ValueType.TEXT)
template.add_item("Workers", "app.workers", type=Dependent(status))

used_percent = functions.history.Last(used) / functions.history.Last(total) * 100
template.add_item("Memory used", "mem.pused", type=Calculated(used_percent), value_type=ValueType.FLOAT)
```

`HttpAgent` setters:

```python
search = (HttpAgent("{$APP_URL}/search")
          .set_method(HttpMethod.POST)                        # default GET
          .add_query_field("limit", "10")
          .add_header("Accept", "application/json")
          .set_body('{"query": "*"}', HttpBodyType.JSON)      # RAW (default), JSON, XML
          .set_auth(HttpAuthType.BASIC, "{$USER}", "{$PASSWORD}")   # BASIC, NTLM, KERBEROS, DIGEST
          .set_status_codes("200-299")                        # default 200
          .set_verify())                                      # check the TLS certificate; off by default
# also: set_follow_redirects(), set_retrieve_mode(), set_convert_to_json(), set_proxy(),
#       set_client_cert(), set_client_key(), set_client_key_password()
```

A setting that is not set is left out of the YAML, and Zabbix uses its default. An empty string is
written as is: `set_status_codes("")` accepts any status code, while without the call only 200 is
accepted. `None` raises an error.

The master of a `Dependent` item must be on the same template or host; any other item raises an error.
Zabbix finds an inherited master only if it is already on the server, not when both templates are first
imported together. If it is already there, use `type=ItemType.DEPENDENT` and `item.master_item = {"key": "app.status"}`.

In a `Calculated` expression, items of the same template or host are written as `//key`, so the
formula works on every host the template is linked to. A string formula is written unchanged; use
it to refer to an item inherited from a linked template: `Calculated("last(//item.key) * 8")`.

### Common settings

```python
item.set_delay("30s")              # update interval; Zabbix default is 1m; macros allowed
item.set_units("%")
item.set_description("Load average over 1 minute")
item.set_state(enabled=False)      # disable the item
```

All setters return the item, so they chain.

### Flexible intervals

Use a different update interval during a time period.

```python
work_hours = TimePeriod(Weekday.MONDAY, Weekday.FRIDAY, "09:00", "18:00")

item.set_delay("1m")                                         # the rest of the time
item.add_flexible_interval("10s", work_hours)
item.add_flexible_interval("0", TimePeriod(Weekday.SUNDAY))  # no polling on Sunday
```

`TimePeriod(day_from, day_to, time_from, time_to)` covers one day if `day_to` is left out, and
the whole day if the times are left out. Where periods overlap, Zabbix uses the smallest interval.

Both arguments can be macros, so that a host can override them:

```python
macro = template.add_macro("WORK_HOURS", work_hours)
item.add_flexible_interval("10s", macro)
```

### Scheduling intervals

Check at exact times, in addition to the update interval. Each argument takes one number or
several.

```python
# Monday and Wednesday at 9:30 and 23:30
item.add_scheduling_interval(weekdays=[Weekday.MONDAY, Weekday.WEDNESDAY], hours=[9, 23], minutes=30)

# the 1st of every month at 3:00
item.add_scheduling_interval(month_days=1, hours=3)

# every 5 minutes, on the clock: 9:00, 9:05, 9:10, ...
item.add_scheduling_interval(minutes=range(0, 60, 5))
```

To check only at these times, turn the update interval off with `item.set_delay("0")`.

### Other item fields

Fields without a setter can be set as plain attributes, using their Zabbix export names; they
are written to the YAML unchanged:

```python
item.timeout = "10s"
item.preprocessing = [{"type": "MULTIPLIER", "parameters": ["100"]}]
```

A misspelled field name is rejected by Zabbix on import.

### Value map

```python
item.link_value_map(value_map)   # ValueMap object defined on the same template
```

### Interface (hosts only)

```python
item.link_interface(iface)   # any interface linked to the host
```

### Inventory link

Populate a host inventory field automatically from this item's collected value. Only
takes effect when the owning host is in `InventoryMode.AUTOMATIC`; Zabbix ignores the
link in `MANUAL` or `DISABLED` mode.

```python
item.set_inventory_link(InventoryField.OS)
```

See [`templates_hosts.md`](templates_hosts.md#inventory) for the full field list and the
host-side `set_inventory_mode()` / `set_inventory()` API.

## Trigger expression builder

Trigger expressions are Python expression trees. Wrap items with trigger function
classes from `zbxtemplar.catalog.zabbix_7_4.functions`, then combine them with Python
operators.

```python
functions.history.Last(item)             # last(/Template/key)
functions.aggregate.Min(item, "5m")      # min(/Template/key,5m)
functions.aggregate.Avg(item, "10m")     # avg(/Template/key,10m)
```

Use normal comparison and arithmetic operators. Use `&`, `|`, and `~` for
Zabbix `and`, `or`, and `not`.

```python
expr = functions.aggregate.Avg(item1, "5m") > 90
expr = functions.history.Last(item1) > macro   # macro renders as {$MY_MACRO}
expr = ((functions.history.Last(item1) > macro)
        & (functions.history.Last(item2) < 10))
expr = ~(functions.history.Last(item1) == 0)    # renders as not (last(...) = 0)
expr = functions.history.Last(item1) != 0       # renders as last(...) <> 0
```

See [trigger_functions_glossary.md](trigger_functions_glossary.md) for the
available trigger function wrappers.

## Single-item trigger

Pass an expression tree to `add_trigger()`. Expressions referencing one item are
emitted under that item in the Zabbix export.

```python
template.add_trigger(
    name="High CPU",
    expression=functions.aggregate.Avg(item, "5m") > 90,
    priority=TriggerPriority.HIGH,
    description="optional description",
)
```

**TriggerPriority:** NOT_CLASSIFIED, INFO, WARNING, AVERAGE, HIGH, DISASTER

`add_trigger()` returns the `Trigger` regardless of where it is emitted — capture it to
add tags.

## Multi-item trigger

Expressions referencing multiple items stay on the owning template or host.

```python
expr = ((functions.history.Last(item1) > 100)
        & (functions.history.Last(item2) < 0))
trigger = template.add_trigger(
    name="Complex condition",
    expression=expr,
    priority=TriggerPriority.WARNING,
    description="optional",
)
trigger.add_tag("scope", "availability")   # Trigger also supports add_tag()
# also: host.add_trigger(...)
```

## Trigger lookup

`get_trigger(name)` returns a trigger by name from a template or host, wherever it is
emitted (under an item or on the owner). Raises `KeyError` if not found.

```python
trigger = template.get_trigger("High CPU")
# also: host.get_trigger(...)
```

Use it in a decree module to reference a trigger from a `--context` host in a trigger
condition:

```python
host = self.context.get_host("Templar Host")
action.set_conditions(TriggerCondition(host.get_trigger("Host Simple trigger")))
```
