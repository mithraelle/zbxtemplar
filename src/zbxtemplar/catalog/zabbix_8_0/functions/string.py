from zbxtemplar.catalog.zabbix_7_4.functions.string import *
from zbxtemplar.zabbix.trigger_expression import TriggerExpr, TriggerFunction


class Contains(TriggerFunction):
    """1 if the value contains the search value (case-sensitive), otherwise 0.

    Zabbix group: String functions
    Source: https://www.zabbix.com/documentation/8.0/en/manual/config/triggers/expression/string
    """
    def __init__(self, value: TriggerExpr, search_value: str):
        super().__init__("contains", value, search_value)


class Substring(TriggerFunction):
    """Return a substring of N characters beginning at the character position specified by 'start'.

    Zabbix group: String functions
    Source: https://www.zabbix.com/documentation/8.0/en/manual/config/triggers/expression/string
    """
    def __init__(self, value: TriggerExpr, start: int, length: int):
        super().__init__("substring", value, start, length)
