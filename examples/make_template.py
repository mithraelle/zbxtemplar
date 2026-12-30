from zbxtemplar.modules import TemplarModule
from zbxtemplar.zabbix.ZbxEntity import YesNo
from zbxtemplar.zabbix.Dashboard import ItemPattern
from zbxtemplar.zabbix import TriggerPriority, YAxisType, YAxisSide, MacroType
from zbxtemplar.zabbix.DashboardWidget import ClassicGraph
from zbxtemplar.zabbix.DashboardWidget import Graph as dashGraph
from zbxtemplar.zabbix.DashboardWidget.ItemHistory import ItemHistory, ItemHistoryHeader
from zbxtemplar.zabbix.DashboardWidget.SimpleGraph import SimpleGraph
from zbxtemplar.zabbix.Item import ItemType, TimePeriod, ValueType, Weekday
from zbxtemplar.zabbix.ItemSource import Calculated, Dependent, HttpAgent, SnmpAgent
from zbxtemplar.zabbix import TemplateGroup, HostGroup, AgentInterface, SnmpV2Interface
from zbxtemplar.zabbix.Template import ValueMapType
from zbxtemplar.catalog.zabbix_7_4 import functions, InventoryField
from zbxtemplar.zabbix.Inventory import InventoryMode
from zbxtemplar.catalog.zabbix_7_4 import templates


class SampleTemplate(TemplarModule):
    def compose(self):
        self.add_macro("TEMPLAR_GLOBAL_MACRO", 1, "Global macro")

        self.add_host_group("Empty Host Group")

        template_group = TemplateGroup("Templar Templates")
        host_group = HostGroup("Templar Hosts")

        template = (self.add_template("Test Template", groups=[template_group])
                    .add_tag("Service","Testing"))
        template_macro = template.add_macro("MY_MACRO", 1, "Testing The Things")

        value_map = (template.add_value_map("Test Map").add_mapping("1", "UP", ValueMapType.EQUAL)
                     .add_mapping("0", "DOWN", ValueMapType.EQUAL))

        item1 = template.add_item("Item 1", "item.test[1]").add_tag("Service", "Testing 1")
        item1.set_delay("1m")
        work_hours = template.add_macro("WORK_HOURS", TimePeriod(Weekday.MONDAY, Weekday.FRIDAY, "09:00", "18:00"))
        item1.add_flexible_interval("10s", work_hours)
        item1.add_flexible_interval("0", TimePeriod(Weekday.SUNDAY))
        item1.add_scheduling_interval(weekdays=[Weekday.MONDAY, Weekday.WEDNESDAY], hours=[9, 23], minutes=30)
        template.add_trigger(name="Simple trigger",
                             expression=functions.aggregate.Min(item1, "10") > template_macro,
                             priority=TriggerPriority.HIGH, description="A single item trigger")

        item2 = (template.add_item("Item 2", "item.test[2]", type=ItemType.ZABBIX_ACTIVE)
                 .add_tag("Service", "Testing 2"))
        item2.link_value_map(value_map)
        item2.set_inventory_link(InventoryField.ASSET_TAG)

        item3 = (template.add_item("Item 3", "item.test[3]", type=ItemType.TRAP)
                 .add_tag("Service", "Testing 3"))

        trigger_expr = ((functions.history.Last(item1) > template.get_macro("MY_MACRO"))
                              & (functions.history.Last(item2) < template.get_macro("MY_MACRO")))

        template.add_trigger(name="Complex trigger", expression=trigger_expr,
                             priority=TriggerPriority.WARNING,
                             description="Trigger using two items")

        graph = template.add_graph("Test Graph", y_min=1, y_max_type=YAxisType.ITEM, y_max=item3)
        graph.link_item(item1, "1A7C11").link_item(item2, "274482", yaxisside=YAxisSide.RIGHT)


        classic_graph_widget = ClassicGraph(template=template.name, graph=graph, x=0, y=0, width=36, height=5)

        item_history_widget = ItemHistory(x=36, y=0, width=18, height=5)
        item_history_widget.link_item(item2, "Item 2").link_item(item1, "Item 1")
        item_history_widget.show_timestamp(True).show_column_header(ItemHistoryHeader.HORIZONTAL)

        graph_widget = dashGraph.Graph(name="Complex graph", y=5, x=0, width=18, height=8)

        pattern_data_set = dashGraph.ItemPatternSet(label="The Pattern", palette=0)
        pattern_data_set.add_pattern(ItemPattern("item"))
        pattern_draw_style = dashGraph.Bar()
        pattern_data_set.set_draw_style(pattern_draw_style)
        pattern_data_set.set_Y_axis(dashGraph.YAxis.RIGHT)
        graph_widget.link_data_set(pattern_data_set)

        items_data_set = dashGraph.ItemListSet(label="Two Items")
        items_data_set.link_item(item3, "1A7C11").link_item(item2, "274482")
        graph_widget.link_data_set(items_data_set)

        graph_widget.set_legend(show_stats=True, show_aggregation=True, legend_lines=4, variable_legend_lines=True)

        dashboard = template.add_dashboard("Sample Dashboard", auto_start=YesNo.NO, display_period=60)
        first_page = dashboard.add_page(display_period=120)
        first_page.link_widget(classic_graph_widget)
        first_page.link_widget(item_history_widget)
        first_page.link_widget(graph_widget)

        second_page = dashboard.add_page(name="Individual graphs")
        second_page.link_widget(SimpleGraph(name="Graph for Item1", item=item1, x=0, y=0, width=36, height=5))
        second_page.link_widget(SimpleGraph(item=item2, x=36, y=0, width=36, height=5))

        host = self.add_host("Templar Host", groups=[host_group])
        host.link_template(templates.OperatingSystems.Linux_by_Zabbix_agent)
        host.set_inventory_mode(InventoryMode.MANUAL).set_inventory(InventoryField.OS, "Linux").set_inventory(InventoryField.NAME, "Templar Test")

        host_macro = host.add_macro("MY_HOST_MACRO", 1, "Testing The Host Macro")
        host.add_macro("MY_SECRET_MACRO", "some secret", "Testing The Secrets", MacroType.SECRET)
        host.link_template(template)
        host_item = host.add_item("Item Own", "item.test[own]").add_tag("Service", "Testing Host")
        host_if1 = AgentInterface()
        host.link_interface(host_if1)
        host_item.link_interface(host_if1)
        snmp_interface = SnmpV2Interface("{$SNMP_COMMUNITY}", ip="192.168.1.11")
        host.link_interface(snmp_interface)
        snmp_item = host.add_item("SNMP Uptime", "snmp.uptime", type=SnmpAgent("1.3.6.1.2.1.1.3.0"))
        snmp_item.link_interface(snmp_interface)
        host.add_trigger(name="Host Simple trigger", expression=functions.aggregate.Min(host_item, 10) > host_macro,
                         priority=TriggerPriority.HIGH, description="A single host item trigger")

        host_graph = host.add_graph("Host Graph")
        host_graph.link_item(host_item, "1A7C11")

        host_trigger_expr = (functions.history.Last(host_item) > host_macro) & (functions.history.Last(host_item) <  host.get_macro("MY_MACRO"))
        host.add_trigger(name="Host Complex trigger", expression=host_trigger_expr,
                         priority=TriggerPriority.WARNING,
                         description="Host trigger using two items")

        second_template = self.add_template("Second Template", groups=[template_group])
        second_item1 = second_template.add_item("Second Item 1", "item.second[1]")
        second_item2 = second_template.add_item("Second Item 2", "item.second[2]")
        second_item2.set_delay("0").add_scheduling_interval(minutes=range(0, 60, 5))
        # One HTTP request collects a JSON document, the dependent item takes a value out of it.
        status_request = (HttpAgent("http://{HOST.CONN}/status")
                          .add_header("Accept", "application/json")
                          .set_status_codes("200-299"))
        status = second_template.add_item("App status", "app.status", type=status_request, value_type=ValueType.TEXT)
        workers = second_template.add_item("App workers", "app.workers", type=Dependent(status))
        workers.preprocessing = [{"type": "JSONPATH", "parameters": ["$.workers"]}]
        second_template.add_item("Second Items Sum", "item.second.sum", type=Calculated(
            functions.history.Last(second_item1) + functions.history.Last(second_item2)))
        second_graph = second_template.add_graph("Second Graph")
        second_graph.link_item(second_item1, "1A7C11").link_item(second_item2, "274482")

        super_template = self.add_template("Super Template", groups=[template_group])
        super_template.link_template(template)
        super_template.link_template(second_template)
        super_template.add_macro("SUPER_TEMPLATE_MACRO", "SUPER TEMPLATE MACRO")

        umbrella_graph = super_template.add_graph("Umbrella Graph")
        umbrella_graph.link_item(item1, "1A7C11").link_item(second_item1, "274482")

        umbrella_dashboard = super_template.add_dashboard("Umbrella Dashboard")
        umbrella_page = umbrella_dashboard.add_page()
        umbrella_page.link_widget(ClassicGraph(graph=graph, x=0, y=0, width=36, height=5))
        umbrella_page.link_widget(ClassicGraph(graph=second_graph, x=36, y=0, width=36, height=5))
        umbrella_page.link_widget(ClassicGraph(graph=umbrella_graph, x=0, y=5, width=72, height=5))

        super_host = self.add_host("Templar Super Host", groups=[host_group])
        super_host.link_template(super_template)
        super_host.link_interface(host_if1)
        super_host_item = super_host.add_item("Super Host Item", "item.test[super]")
        super_host_item.link_interface(host_if1)
        super_host.add_trigger(name="Global Macro Test",
                               expression=functions.aggregate.Min(super_host_item, "10") > super_host.get_macro("TEMPLAR_GLOBAL_MACRO"))
        super_host.add_trigger(name="Global Macro Test 2",
                               expression=functions.aggregate.Min(super_host_item, "10") > super_host.get_macro("MY_MACRO"))


if __name__ == "__main__":
    import yaml

    module = SampleTemplate()
    print(yaml.safe_dump(module.to_export(), default_flow_style=False, sort_keys=False))
