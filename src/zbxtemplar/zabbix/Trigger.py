from zbxtemplar.dicts.Schema import ApiStrEnum, SchemaField
from zbxtemplar.zabbix.ZbxEntity import ZbxEntity, WithTags
from zbxtemplar.zabbix.trigger_expression import TriggerExpr


class TriggerPriority(ApiStrEnum):
    """Trigger severity level."""

    NOT_CLASSIFIED = "NOT_CLASSIFIED", 0
    INFO           = "INFO",           1
    WARNING        = "WARNING",        2
    AVERAGE        = "AVERAGE",        3
    HIGH           = "HIGH",           4
    DISASTER       = "DISASTER",       5


class Trigger(ZbxEntity, WithTags):
    # Drives Comparator only; other declared fields are compared through _extra.
    _SCHEMA = [
        SchemaField("name", type=str),
        SchemaField("expression", type=str),
        SchemaField("priority", type=TriggerPriority),
        SchemaField("description", type=str, api_default=""),
        SchemaField("tags"),
        SchemaField("status", type=str, api_default="ENABLED"),
        SchemaField("recovery_mode", type=str, api_default="EXPRESSION"),
    ]

    def __init__(self, name: str, expression: TriggerExpr,
                 priority: TriggerPriority = TriggerPriority.NOT_CLASSIFIED,
                 description: str | None = None, host: str = ""):
        super().__init__(name, uuid_seed=f"{host}/{name}")
        self._host = host
        s = str(expression)
        self.expression = s[1:-1] if s.startswith("(") and s.endswith(")") else s
        self.priority = priority
        self.description = description

    @classmethod
    def from_dict(cls, data: dict, host: str = ""):
        obj = cls.__new__(cls)
        ZbxEntity.__init__(obj, data["name"])
        WithTags.__init__(obj)
        obj._host = host
        obj.expression = data.get("expression", "")
        obj.priority = TriggerPriority(data.get("priority", "NOT_CLASSIFIED"))
        obj.description = data.get("description")
        for t in data.get("tags", []):
            obj.add_tag(t["tag"], t.get("value", ""))
        obj._load_rest(data)
        return obj


class WithTriggers:
    def __init__(self):
        super().__init__()
        self._triggers: list[Trigger] = []

    def add_trigger(self, name: str, expression: TriggerExpr,
                    priority: TriggerPriority = TriggerPriority.NOT_CLASSIFIED,
                    description: str | None = None) -> Trigger:
        """Create, register and return a Trigger. Raises on duplicate name.

        Single-item expressions are inlined on the referenced item (Zabbix expects
        host-item triggers under ``items[].triggers[]``); multi-item expressions
        stay on the owning entity and are emitted at the top level. The returned
        Trigger is the same object either way — capture it to add tags.
        """
        owner = getattr(self, "name", type(self).__name__)
        own_items = getattr(self, "items", [])
        existing = list(self._triggers)
        for it in own_items:
            existing.extend(it.triggers)
        if any(t.name == name for t in existing):
            raise ValueError(f"Duplicate trigger '{name}' on '{owner}'")

        trigger = Trigger(name, expression, priority, description, host=owner)
        refs = expression.items()
        for item in refs:
            if not any(i is item for i in own_items):
                raise ValueError(
                    f"Trigger '{name}' references item '{item.key}' not owned by '{owner}'"
                )
        if len(refs) == 1:
            refs[0].triggers.append(trigger)
        else:
            self._triggers.append(trigger)
        return trigger

    def get_trigger(self, name: str) -> Trigger:
        """Look up a trigger by name, including single-item triggers inlined on items.
        Raises KeyError if not found.
        """
        for trigger in self._triggers + [t for it in getattr(self, "items", []) for t in it.triggers]:
            if trigger.name == name:
                return trigger
        raise KeyError(f"Trigger '{name}' not found on '{getattr(self, 'name', type(self).__name__)}'")

    @property
    def triggers(self):
        return list(self._triggers)