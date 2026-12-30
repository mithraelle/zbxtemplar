import yaml

import pytest

from zbxtemplar.modules import TemplarModule
from zbxtemplar.zabbix.ZbxEntity import YesNo
from zbxtemplar.zabbix import TriggerPriority, Graph, YAxisType, YAxisSide, HostGroup
from zbxtemplar.catalog.zabbix_7_4 import functions
from zbxtemplar.zabbix.Host import (
    AgentInterface, Host, IpmiInterface, JmxInterface, SnmpAuthProtocol, SnmpPrivacyProtocol,
    SnmpV1Interface, SnmpV2Interface, SnmpV3Interface,
)
from zbxtemplar.zabbix.Template import Template, TemplateGroup
from zbxtemplar.zabbix.Dashboard import ItemPattern, _WidgetRefCounter
from zbxtemplar.zabbix.DashboardWidget import Graph as dashGraph
from zbxtemplar.zabbix.DashboardWidget import ClassicGraph
from zbxtemplar.zabbix.DashboardWidget.ItemHistory import ItemHistory, ItemHistoryHeader
from zbxtemplar.zabbix.DashboardWidget.SimpleGraph import SimpleGraph
from zbxtemplar.zabbix.Item import Item, ItemType, TimePeriod, Weekday
from zbxtemplar.zabbix.ItemSource import (
    Browser, Calculated, Dependent, HttpAgent, HttpAuthType, HttpBodyType, HttpMethod, HttpRetrieveMode,
    Ipmi, Jmx, Odbc, Script, SnmpAgent, Ssh, Telnet,
)
from zbxtemplar.zabbix.Template import ValueMapType
from tests.paths import REFERENCE_DIR

REFERENCE_COMBINED = REFERENCE_DIR / "combined.yml"
REFERENCE_TEMPLATES = REFERENCE_DIR / "templates.yml"
REFERENCE_HOSTS = REFERENCE_DIR / "hosts.yml"


class SampleTemplate(TemplarModule):
    def compose(self):
        template = self.add_template(name="Test Template", groups=[TemplateGroup("Templar Templates")]).add_tag("Service", "Testing")
        template_macro = template.add_macro("MY_MACRO", 1, "Testing The Things")

        value_map = template.add_value_map("Test Map").add_mapping("1", "UP", ValueMapType.EQUAL).add_mapping("0", "DOWN",
                                                                                                               ValueMapType.EQUAL)

        item1 = template.add_item("Item 1", "item.test[1]").add_tag("Service", "Testing 1")
        template.add_trigger(name="Simple trigger",
                             expression=functions.aggregate.Min(item1, "10") > template_macro,
                             priority=TriggerPriority.HIGH, description="A single item trigger")

        item2 = template.add_item("Item 2", "item.test[2]", type=ItemType.ZABBIX_ACTIVE).add_tag("Service", "Testing 2")
        item2.link_value_map(value_map)

        item3 = template.add_item("Item 3", "item.test[3]", type=ItemType.TRAP).add_tag("Service", "Testing 3")

        trigger_expr = ((functions.history.Last(item1) > template.get_macro("MY_MACRO"))
                        & (functions.history.Last(item2) < template.get_macro("MY_MACRO")))

        graph = template.add_graph("Test Graph", y_min=1, y_max_type=YAxisType.ITEM, y_max=item3)
        graph.link_item(item1, "1A7C11").link_item(item2, "274482", yaxisside=YAxisSide.RIGHT)

        template.add_trigger(name="Complex trigger", expression=trigger_expr,
                             priority=TriggerPriority.WARNING,
                             description="Trigger using two items")

        graph_widget = ClassicGraph(template=template.name, graph=graph, x=0, y=0, width=36, height=5)

        item_history_widget = ItemHistory(x=36, y=0, width=18, height=5)
        item_history_widget.link_item(item2, "Item 2").link_item(item1, "Item 1")
        item_history_widget.show_timestamp(True).show_column_header(ItemHistoryHeader.HORIZONTAL)

        svgg_widget = dashGraph.Graph(name="Complex graph", y=5, x=0, width=18, height=8)

        pattern_data_set = dashGraph.ItemPatternSet(label="The Pattern", palette=0)
        pattern_data_set.add_pattern(ItemPattern("item"))
        pattern_draw_style = dashGraph.Bar()
        pattern_data_set.set_draw_style(pattern_draw_style)
        pattern_data_set.set_Y_axis(dashGraph.YAxis.RIGHT)
        svgg_widget.link_data_set(pattern_data_set)

        items_data_set = dashGraph.ItemListSet(label="Two Items")
        items_data_set.link_item(item3, "1A7C11").link_item(item2, "274482")
        svgg_widget.link_data_set(items_data_set)

        svgg_widget.set_legend(show_stats=True, show_aggregation=True, legend_lines=4, variable_legend_lines=True)

        dashboard = template.add_dashboard("Sample Dashboard", auto_start=YesNo.NO, display_period=60)
        first_page = dashboard.add_page(display_period=120)
        first_page.link_widget(graph_widget)
        first_page.link_widget(item_history_widget)
        first_page.link_widget(svgg_widget)

        second_page = dashboard.add_page(name="Individual graphs")
        second_page.link_widget(SimpleGraph(name="Graph for Item1", item=item1, x=0, y=0, width=36, height=5))
        second_page.link_widget(SimpleGraph(item=item2, x=36, y=0, width=36, height=5))

        host = self.add_host("Templar Host", groups=[HostGroup("Templar Hosts")])
        host_macro = host.add_macro("MY_HOST_MACRO", 1, "Testing The Host Macro")
        host.link_template(template)
        host_item = host.add_item("Item Own", "item.test[own]").add_tag("Service", "Testing Host")
        host_if1 = AgentInterface()
        host.link_interface(host_if1)
        host_item.link_interface(host_if1)
        host.add_trigger(name="Host Simple trigger",
                         expression=functions.aggregate.Min(host_item, 10) > host_macro,
                         priority=TriggerPriority.HIGH, description="A single host item trigger")

        host_graph = host.add_graph("Host Graph")
        host_graph.link_item(host_item, "1A7C11")

        host_trigger_expr = ((functions.history.Last(host_item) > host_macro)
                             & (functions.history.Last(host_item) < host.get_macro("MY_MACRO")))
        host.add_trigger(name="Host Complex trigger", expression=host_trigger_expr,
                         priority=TriggerPriority.WARNING,
                         description="Host trigger using two items")

class EmptyTemplar(TemplarModule):
    def compose(self):
        pass


@pytest.fixture(scope="module")
def module():
    return SampleTemplate()


def test_add_template_constructs_and_returns_template():
    module = EmptyTemplar()

    template = module.add_template("Standalone Template", groups=[TemplateGroup("Templar Templates")])

    assert template.name == "Standalone Template"
    assert module.templates == [template]


def test_add_host_constructs_and_returns_host():
    module = EmptyTemplar()

    host = module.add_host("Standalone Host", groups=[HostGroup("Templar Hosts")])

    assert host.name == "Standalone Host"
    assert module.hosts == [host]


def test_add_template_rejects_duplicate_name():
    module = EmptyTemplar()
    module.add_template("Duplicate Template", groups=[TemplateGroup("Templar Templates")])

    with pytest.raises(ValueError, match="duplicate template 'Duplicate Template'"):
        module.add_template("Duplicate Template", groups=[TemplateGroup("Other Templates")])


def test_add_host_rejects_duplicate_name():
    module = EmptyTemplar()
    module.add_host("Duplicate Host", groups=[HostGroup("Templar Hosts")])

    with pytest.raises(ValueError, match="duplicate host 'Duplicate Host'"):
        module.add_host("Duplicate Host", groups=[HostGroup("Other Hosts")])


def test_add_host_group_rejects_duplicate_name():
    module = EmptyTemplar()
    module.add_host_group("Autoregistered")

    with pytest.raises(ValueError, match="duplicate host group 'Autoregistered'"):
        module.add_host_group("Autoregistered")


def test_add_host_group_accepts_object():
    module = EmptyTemplar()
    group = HostGroup("Autoregistered")

    assert module.add_host_group(group) is group
    assert module.host_groups == [group]


def test_empty_host_group_exported_without_hosts():
    module = EmptyTemplar()
    module.add_host_group("Autoregistered")

    zx = module.export_hosts()["zabbix_export"]

    assert [g["name"] for g in zx["host_groups"]] == ["Autoregistered"]
    assert "hosts" not in zx


def test_registered_host_group_shared_with_host_exported_once():
    module = EmptyTemplar()
    group = module.add_host_group("Templar Hosts")
    module.add_host("Standalone Host", groups=[group])
    module.add_host("Other Host", groups=[HostGroup("Templar Hosts")])

    zx = module.export_hosts()["zabbix_export"]

    assert [g["name"] for g in zx["host_groups"]] == ["Templar Hosts"]


def test_no_hosts_no_groups_exports_nothing():
    zx = EmptyTemplar().export_hosts()["zabbix_export"]

    assert "host_groups" not in zx
    assert "hosts" not in zx


def test_item_pattern_set_color_form():
    ds = dashGraph.ItemPatternSet(label="Colored", color="1A7C11")
    ds.add_pattern(ItemPattern("item"))

    fields = {f.name: f.value for f in ds.to_dict(0)}

    assert fields["ds.0.color"] == "1A7C11"
    assert "ds.0.color_palette" not in fields


def test_data_set_setters_chain():
    ds = dashGraph.ItemPatternSet(label="Chained", palette=0)

    assert ds.set_Y_axis(dashGraph.YAxis.RIGHT) is ds
    assert ds.set_approximation(dashGraph.Approximation.MAX) is ds

    fields = {f.name: f.value for f in ds.to_dict(0)}
    assert fields["ds.0.axisy"] == "1"
    assert fields["ds.0.approximation"] == "4"


def test_data_set_exports_draw_style():
    connected = dashGraph.MissedData.CONNECTED
    cases = [
        (dashGraph.Line(stacked=True, width=2, transparency=4, fill=1, missed_data=connected),
         {"type": "0", "stacked": "1", "width": "2", "transparency": "4", "fill": "1", "missingdatafunc": "1"}),
        (dashGraph.Points(point_size=3, transparency=4),
         {"type": "1", "pointsize": "3", "transparency": "4"}),
        (dashGraph.Staircase(width=2, transparency=4, fill=1, missed_data=connected),
         {"type": "2", "stacked": "0", "width": "2", "transparency": "4", "fill": "1", "missingdatafunc": "1"}),
        (dashGraph.Bar(stacked=True, transparency=4),
         {"type": "3", "stacked": "1", "transparency": "4"}),
    ]
    for style, expected in cases:
        data_set = dashGraph.ItemListSet().set_draw_style(style)
        fields = {f.name: f.to_dict()["value"] for f in data_set.to_dict(0)}

        assert fields == {"ds.0.dataset_type": "0"} | {f"ds.0.{k}": v for k, v in expected.items()}


def test_dashboard_default_display_period_omitted():
    module = EmptyTemplar()
    template = module.add_template("Dashboard Template", groups=[TemplateGroup("Templar Templates")])

    dashboard = template.add_dashboard("Plain Dashboard")

    assert "display_period" not in dashboard.to_dict()


def test_svg_graph_layout_attrs_not_leaked_as_fields():
    # Creating a Widget consumes a value from the process-global reference
    # counter; restore it so the reference-YAML fixtures stay at AAAAA..
    saved = _WidgetRefCounter._counter
    widget = dashGraph.Graph(name="Layout", x=1, y=2, width=10, height=4)
    _WidgetRefCounter._counter = saved

    data = widget.to_dict()

    assert data["name"] == "Layout"
    assert data["x"] == "1"
    assert data["y"] == "2"
    assert data["width"] == "10"
    assert data["height"] == "4"
    field_names = {f["name"] for f in data["fields"]}
    assert not field_names & {"name", "x", "y", "width", "height"}


def test_dashboard_widgets_reference_owning_template():
    saved = _WidgetRefCounter._counter
    module = EmptyTemplar()
    template = module.add_template("Owner Template", groups=[TemplateGroup("Templar Templates")])
    foreign_item = Item("Foreign Item", "item.foreign", host="Origin Template")
    foreign_graph = Graph("Foreign Graph")

    page = template.add_dashboard("Owner Dashboard").add_page()
    item_history = ItemHistory().link_item(foreign_item, "")
    simple = SimpleGraph(item=foreign_item)
    classic = ClassicGraph(graph=foreign_graph)
    svgg = dashGraph.Graph()
    svgg.link_data_set(dashGraph.ItemListSet().link_item(foreign_item, "1A7C11"))
    for widget in (item_history, simple, classic, svgg):
        page.link_widget(widget)
    _WidgetRefCounter._counter = saved

    hosts = [f["value"]["host"] for w in page.to_dict()["widgets"]
             for f in w["fields"] if isinstance(f["value"], dict)]
    assert hosts == ["Owner Template"] * 4


def test_unlinked_widget_keeps_item_host():
    saved = _WidgetRefCounter._counter
    widget = SimpleGraph(item=Item("Foreign Item", "item.foreign", host="Origin Template"))
    _WidgetRefCounter._counter = saved

    item_field = next(f for f in widget.to_dict()["fields"] if f["name"] == "itemid.0")
    assert item_field["value"]["host"] == "Origin Template"


def test_graph_references_owning_template():
    module = EmptyTemplar()
    linked = module.add_template("Linked Template", groups=[TemplateGroup("Templar Templates")])
    linked_item = linked.add_item("Linked Item", "item.linked")
    template = module.add_template("Owner Template", groups=[TemplateGroup("Templar Templates")])
    template.link_template(linked)

    graph = template.add_graph("Owner Graph", y_max_type=YAxisType.ITEM, y_max=linked_item)
    graph.link_item(linked_item, "1A7C11")
    data = graph.to_dict()

    assert [gi["item"]["host"] for gi in data["graph_items"]] == ["Owner Template"]
    assert data["ymax_item_1"]["host"] == "Owner Template"


def test_standalone_graph_keeps_item_host():
    item = Item("Foreign Item", "item.foreign", host="Origin Template")
    graph = Graph("Foreign Graph", y_max_type=YAxisType.ITEM, y_max=item).link_item(item, "1A7C11")
    data = graph.to_dict()

    assert [gi["item"]["host"] for gi in data["graph_items"]] == ["Origin Template"]
    assert data["ymax_item_1"]["host"] == "Origin Template"


def test_owned_uuids_unique_per_template():
    def build(template_name):
        template = EmptyTemplar().add_template(template_name, groups=[TemplateGroup("Templar Templates")])
        item = template.add_item("Same Item", "item.same")
        graph = template.add_graph("Same Graph").link_item(item, "1A7C11")
        value_map = template.add_value_map("Same Map")
        trigger = template.add_trigger("Same Trigger", functions.history.Last(item) > 1)
        dashboard = template.add_dashboard("Same Dashboard")
        return item.uuid, graph.uuid, value_map.uuid, trigger.uuid, dashboard.uuid

    first, second = build("First Template"), build("Second Template")

    assert all(a != b for a, b in zip(first, second))
    assert build("First Template") == first


def test_item_setters_export_fields():
    template = EmptyTemplar().add_template("Owner Template", groups=[TemplateGroup("Templar Templates")])
    disabled = (template.add_item("Load", "load")
                .set_delay("30s").set_units("%").set_description("Load average").set_state(False))
    enabled = template.add_item("Other", "other").set_state()

    data = disabled.to_dict()

    assert (data["delay"], data["units"], data["description"], data["status"]) == ("30s", "%", "Load average", "DISABLED")
    assert enabled.to_dict()["status"] == "ENABLED"


def test_flexible_intervals_follow_delay():
    item = Item("CPU", "cpu")
    item.add_flexible_interval("10s", TimePeriod(Weekday.MONDAY, Weekday.FRIDAY, "09:00", "18:00"))
    item.add_flexible_interval("0", TimePeriod(Weekday.SUNDAY))
    item.set_delay("5m")

    assert item.to_dict()["delay"] == "5m;10s/1-5,09:00-18:00;0/7,00:00-24:00"


def test_flexible_interval_without_delay_uses_zabbix_default():
    item = Item("CPU", "cpu").add_flexible_interval("10s", TimePeriod(Weekday.MONDAY))

    assert item.to_dict()["delay"] == "1m;10s/1,00:00-24:00"


def test_intervals_accept_macros():
    template = Template("T", groups=[TemplateGroup("G")])
    delay, fast = template.add_macro("DELAY", "1m"), template.add_macro("FAST", "10s")
    hours = template.add_macro("WORK_HOURS", TimePeriod(Weekday.MONDAY, Weekday.FRIDAY, "09:00", "18:00"))
    item = template.add_item("CPU", "cpu").set_delay(delay).add_flexible_interval(fast, hours)

    assert hours.value == "1-5,09:00-18:00"
    assert item.to_dict()["delay"] == "{$DELAY};{$FAST}/{$WORK_HOURS}"


@pytest.mark.parametrize("times", [
    {"time_from": "banana"}, {"time_from": "09:60"}, {"time_to": "25:00"}, {"time_to": "24:01"},
])
def test_time_period_rejects_invalid_time(times):
    with pytest.raises(ValueError, match="Invalid time"):
        TimePeriod(Weekday.MONDAY, **times)


@pytest.mark.parametrize("args, expected", [
    ({"weekdays": [Weekday.MONDAY, Weekday.WEDNESDAY], "hours": [9, 23], "minutes": 30}, "wd1,3h9,23m30"),
    ({"month_days": 1, "hours": 0, "seconds": 5}, "md1h0s5"),
    ({"minutes": range(0, 60, 15)}, "m0,15,30,45"),
])
def test_scheduling_interval(args, expected):
    item = Item("CPU", "cpu").set_delay("0").add_scheduling_interval(**args)

    assert item.to_dict()["delay"] == f"0;{expected}"


@pytest.mark.parametrize("args, error", [
    ({}, "is empty"), ({"hours": 24}, "invalid hours"),
    ({"hours": "9-11"}, "invalid hours"), ({"weekdays": []}, "invalid weekdays"),
])
def test_scheduling_interval_rejects_invalid_values(args, error):
    with pytest.raises(ValueError, match=error):
        Item("CPU", "cpu").add_scheduling_interval(**args)


def test_get_item_pattern_matches_own_and_linked_items():
    module = EmptyTemplar()
    linked = module.add_template("Linked Template", groups=[TemplateGroup("Templar Templates")])
    linked.add_item("Linked Item", "item.linked")
    template = module.add_template("Own Template", groups=[TemplateGroup("Templar Templates")])
    template.add_item("Own Item", "item.own")
    template.link_template(linked)

    assert template.get_item_pattern("Own *").pattern == "Own *"
    assert template.get_item_pattern("Linked Item").pattern == "Linked Item"


def test_get_item_pattern_rejects_unmatched():
    module = EmptyTemplar()
    template = module.add_template("Own Template", groups=[TemplateGroup("Templar Templates")])
    template.add_item("Own Item", "item.own")

    with pytest.raises(ValueError, match="matches no item name"):
        template.get_item_pattern("Own")


def test_combined_export_matches_reference(module):
    generated = module.to_export()

    with open(REFERENCE_COMBINED) as f:
        expected = yaml.safe_load(f)

    assert generated == expected


def test_templates_export_matches_reference(module):
    generated = module.export_templates()

    with open(REFERENCE_TEMPLATES) as f:
        expected = yaml.safe_load(f)

    assert generated == expected


def test_hosts_export_matches_reference(module):
    generated = module.export_hosts()

    with open(REFERENCE_HOSTS) as f:
        expected = yaml.safe_load(f)

    assert generated == expected


def test_interface_types_and_default_per_type():
    host = Host("Interface Host", groups=[HostGroup("Templar Hosts")])
    for interface in (AgentInterface(), IpmiInterface(), JmxInterface(),
                      SnmpV2Interface("public"), SnmpV1Interface("public", port="1161")):
        host.link_interface(interface)

    interfaces = [(i["type"], i["port"], i["default"]) for i in host.to_dict()["interfaces"]]

    assert interfaces == [("ZABBIX", "10050", "YES"), ("IPMI", "623", "YES"), ("JMX", "12345", "YES"),
                          ("SNMP", "161", "YES"), ("SNMP", "1161", "NO")]


def test_snmp_details_export_only_what_was_set():
    v2 = SnmpV2Interface("public")
    v3 = SnmpV3Interface("user")
    auth = SnmpV3Interface("user").set_auth(SnmpAuthProtocol.SHA256, "")
    full = (SnmpV3Interface("user").set_auth(SnmpAuthProtocol.SHA256, "auth")
            .set_privacy(SnmpPrivacyProtocol.AES128, "priv").set_context("")
            .set_max_repetitions(20).set_bulk(False))

    assert v2.to_dict()["details"] == {"version": "SNMPV2", "community": "public"}
    assert v3.to_dict()["details"] == {"version": "SNMPV3", "securityname": "user"}
    assert auth.to_dict()["details"] == {"version": "SNMPV3", "securityname": "user", "securitylevel": "AUTHNOPRIV",
                                         "authprotocol": "SHA256", "authpassphrase": ""}
    assert full.to_dict()["details"] == {"version": "SNMPV3", "securityname": "user", "securitylevel": "AUTHPRIV",
                                         "authprotocol": "SHA256", "authpassphrase": "auth",
                                         "privprotocol": "AES128", "privpassphrase": "priv",
                                         "contextname": "", "max_repetitions": "20", "bulk": "NO"}


def test_interface_rejects_invalid_setup():
    cases = [
        ("without ip", lambda: AgentInterface(dns="host.example.com")),
        ("community is empty", lambda: SnmpV2Interface("")),
        ("community is None", lambda: SnmpV2Interface(None)),
        ("needs set_auth", lambda: SnmpV3Interface("user").set_privacy(SnmpPrivacyProtocol.DES, "priv")),
    ]
    for message, build in cases:
        with pytest.raises(ValueError, match=message):
            build()


def source_fields(source):
    data = Item("Name", "key", host="Own", type=source).to_dict()
    return {k: v for k, v in data.items() if k not in Item("Name", "key").to_dict() or k == "type"}


def test_http_agent_exports_only_what_was_set():
    full = (HttpAgent("http://app").set_method(HttpMethod.POST).add_query_field("full").add_query_field("n", "1")
            .add_header("Accept", "text/plain").set_body("", HttpBodyType.JSON)
            .set_auth(HttpAuthType.BASIC, "user", "").set_status_codes("").set_follow_redirects(False)
            .set_retrieve_mode(HttpRetrieveMode.BOTH).set_convert_to_json().set_proxy("proxy").set_verify(host=False)
            .set_client_cert("cert").set_client_key("key").set_client_key_password(""))

    assert source_fields(HttpAgent("http://app")) == {"type": "HTTP_AGENT", "url": "http://app"}
    assert source_fields(full) == {
        "type": "HTTP_AGENT", "url": "http://app", "request_method": "POST",
        "query_fields": [{"name": "full"}, {"name": "n", "value": "1"}],
        "headers": [{"name": "Accept", "value": "text/plain"}], "posts": "", "post_type": "JSON",
        "authtype": "BASIC", "username": "user", "password": "", "status_codes": "", "follow_redirects": "NO",
        "retrieve_mode": "BOTH", "output_format": "JSON", "http_proxy": "proxy", "verify_peer": "YES", "verify_host": "NO",
        "ssl_cert_file": "cert", "ssl_key_file": "key", "ssl_key_password": "",
    }


@pytest.mark.parametrize("source, expected", [
    (SnmpAgent("1.3.6"), {"type": "SNMP_AGENT", "snmp_oid": "1.3.6"}),
    (Dependent(Item("Master", "master")), {"type": "DEPENDENT", "master_item": {"key": "master"}}),
    (Odbc("select 1").set_auth("user", ""), {"type": "ODBC", "params": "select 1", "username": "user", "password": ""}),
    (Telnet("ls", "user").set_password("pw"), {"type": "TELNET", "params": "ls", "username": "user", "password": "pw"}),
    (Ssh("ls", "user").set_key("pub", "priv"),
     {"type": "SSH", "params": "ls", "username": "user", "authtype": "PUBLIC_KEY", "publickey": "pub", "privatekey": "priv"}),
    (Script("js").add_parameter("b").add_parameter("a", "1"),
     {"type": "SCRIPT", "params": "js", "parameters": [{"name": "a", "value": "1"}, {"name": "b"}]}),
    (Browser("js"), {"type": "BROWSER", "params": "js"}),
    (Jmx().set_auth("user", "pw"),
     {"type": "JMX", "jmx_endpoint": "service:jmx:rmi:///jndi/rmi://{HOST.CONN}:{HOST.PORT}/jmxrmi",
      "username": "user", "password": "pw"}),
    (Ipmi("fan"), {"type": "IPMI", "ipmi_sensor": "fan"}),
])
def test_item_source_exports_zabbix_fields(source, expected):
    assert source_fields(source) == expected


def test_interface_address_accepts_macros():
    macro = Template("T", groups=[TemplateGroup("G")]).add_macro("M", "value")

    by_ip = AgentInterface(ip=macro, port=macro).to_dict()
    assert (by_ip["ip"], by_ip["port"]) == ("{$M}", "{$M}")
    assert AgentInterface(dns=macro, useip=False).to_dict()["dns"] == "{$M}"


def test_item_storage_periods_accept_macros():
    macro = Template("T", groups=[TemplateGroup("G")]).add_macro("M", "value")

    data = Item("Name", "key", history=macro, trends=macro).to_dict()
    assert (data["history"], data["trends"]) == ("{$M}", "{$M}")


def test_snmp_interface_accepts_macro():
    macro = Template("T", groups=[TemplateGroup("G")]).add_macro("M", "value")

    assert SnmpV2Interface(macro).to_dict()["details"]["community"] == "{$M}"


def test_item_source_accepts_macros():
    macro = Template("T", groups=[TemplateGroup("G")]).add_macro("M", "value")

    assert source_fields(HttpAgent(macro).add_query_field("n", macro).add_header("h", macro)) == {
        "type": "HTTP_AGENT", "url": "{$M}", "query_fields": [{"name": "n", "value": "{$M}"}],
        "headers": [{"name": "h", "value": "{$M}"}]}


def test_reused_item_source_does_not_change_earlier_items():
    source = HttpAgent("http://app").set_status_codes("200").add_header("a", "1")
    first = Item("First", "first", type=source)
    second = Item("Second", "second", type=source.set_status_codes("404").add_header("b", "2"))

    assert (first.status_codes, first.headers) == ("200", [{"name": "a", "value": "1"}])
    assert (second.status_codes, len(second.headers)) == ("404", 2)


def test_dependent_item_needs_master_of_same_owner():
    template, parent = (Template(n, groups=[TemplateGroup("G")]) for n in ("T", "Parent"))
    template.link_template(parent)

    template.add_item("A", "a", type=Dependent(template.add_item("Status", "status")))
    with pytest.raises(ValueError, match="'status' not owned by 'T'"):
        template.add_item("B", "b", type=Dependent(parent.add_item("Status", "status")))


def test_calculated_formula_drops_own_host_name():
    own, other = Item("Own", "a[/Own/]", host="Own"), Item("Other", "b", host="Other")
    formula = functions.history.Last(own) + functions.history.Last(other)

    assert source_fields(Calculated(formula)) == {"type": "CALCULATED", "params": "(last(//a[/Own/]) + last(/Other/b))"}
    assert source_fields(Calculated("last(/Own/a)"))["params"] == "last(/Own/a)"


def test_item_source_rejects_missing_values():
    cases = [
        ("oid is empty", lambda: SnmpAgent("")),
        ("status_codes is None", lambda: HttpAgent("http://app").set_status_codes(None)),
        ("header 'Accept' is None", lambda: HttpAgent("http://app").add_header("Accept", None)),
        ("query_fields 'n' is None", lambda: HttpAgent("http://app").add_query_field("n", None)),
        ("formula is empty", lambda: Calculated("")),
    ]
    for error, build in cases:
        with pytest.raises(ValueError, match=error):
            build()
