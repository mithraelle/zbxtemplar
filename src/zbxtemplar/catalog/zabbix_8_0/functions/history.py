from zbxtemplar.catalog.zabbix_7_4.functions.history import *
from zbxtemplar.zabbix.Item import Item
from zbxtemplar.zabbix.trigger_expression import TriggerFunction


class Jsonpath(TriggerFunction):
    """An array of JSONPath query results within the evaluation period. Use inside an aggregate function.

    Zabbix group: History functions
    Source: https://www.zabbix.com/documentation/8.0/en/manual/config/triggers/expression/history
    """
    def __init__(self, item: Item, period: str, pattern: str):
        super().__init__("jsonpath", item, period, pattern)


class Xmlxpath(TriggerFunction):
    """An array of XML XPath query results within the evaluation period. Use inside an aggregate function.

    Zabbix group: History functions
    Source: https://www.zabbix.com/documentation/8.0/en/manual/config/triggers/expression/history
    """
    def __init__(self, item: Item, period: str, pattern: str):
        super().__init__("xmlxpath", item, period, pattern)
