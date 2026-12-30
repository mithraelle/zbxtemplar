from copy import deepcopy
from unittest.mock import MagicMock

import pytest

from zbxtemplar.decree.UserGroup import GuiAccess, Permission, PermissionGroup, UserGroup, UsersStatus
from zbxtemplar.dicts.Decree import Decree
from zbxtemplar.inquest import Diff, RawDiff, SchemaDiff, render
from zbxtemplar.zabbix import HostGroup, TriggerPriority
from zbxtemplar.modules import APIContext, Context

from tests.paths import FIXTURES_DIR, REFERENCE_DIR


HEADER = "Checking declared state against zabbix.test (raw)"
LEGEND = (
    "  Legend:  OK=match  DIFF=fields differ  MISS=not found on remote   |"
    "  + key=only on remote  - key=only on local  ~ key=value differs"
)
FIXTURES = (
    "sample_user_group.yml", "sample_set_user.yml",
    "sample_encryption_decree.yml", "sample_saml_config.yml",
)


def _full():
    ctx = Context()
    for f in FIXTURES:
        ctx.load(str(FIXTURES_DIR / f))
    return ctx


def _mirror(ctx):
    r = APIContext(api=None)
    r._user_groups = deepcopy(ctx._user_groups)
    r._users = deepcopy(ctx._users)
    r._saml = deepcopy(ctx._saml)
    r._host_encryptions = deepcopy(ctx._host_encryptions)
    r._host_groups = deepcopy(ctx._host_groups)
    return r


def _render(diffs, comparator="raw"):
    return render(diffs, target="zabbix.test", comparator=comparator, color=False)


@pytest.fixture
def show(capsys):
    def _show(text):
        with capsys.disabled():
            print("\n" + text)
    return _show


def test_equal(show):
    local = _full()
    diffs = RawDiff().compare(local, _mirror(local))
    text = _render(diffs)
    show(text)
    assert diffs == []
    assert text == "\n".join(["", HEADER, "  no diffs", ""])


def test_local_full_remote_empty(show):
    local = _full()
    diffs = RawDiff().compare(local, APIContext(api=None))
    text = _render(diffs)
    show(text)
    assert diffs == [
        Diff("user_group", ["Templar Disabled", "Templar Users"], None),
        Diff("user", ["zbx-admin", "zbx-service"], None),
        Diff("encryption", ["Templar Host"], None),
        Diff("host_group", ["Linux servers", "Templar Hosts", "Virtual machines"], None),
        Diff("saml", local._saml, None),
    ]
    assert text == "\n".join([
        "", HEADER, "  5 diffs across 5 entities", "",
        "  MISS   user_group        Templar Disabled",
        "  MISS   user_group        Templar Users",
        "  MISS   user              zbx-admin",
        "  MISS   user              zbx-service",
        "  MISS   encryption        Templar Host",
        "  MISS   host_group        Linux servers",
        "  MISS   host_group        Templar Hosts",
        "  MISS   host_group        Virtual machines",
        "  MISS   saml            ",
        "",
        LEGEND, "",
    ])


def test_local_empty_remote_full(show):
    diffs = RawDiff().compare(Context(), _mirror(_full()))
    text = _render(diffs)
    show(text)
    assert diffs == []
    assert text == "\n".join(["", HEADER, "  no diffs", ""])


def test_entity_compare(show):
    local = Context()
    local.load(str(FIXTURES_DIR / "sample_user_group.yml"))
    remote = _mirror(local)
    target = remote._user_groups["Templar Users"]
    target.gui_access = GuiAccess.DEFAULT
    target.users_status = UsersStatus.ENABLED
    target.host_groups = [pg for pg in target.host_groups if pg.name != "Templar Hosts"]
    target.host_groups.append(PermissionGroup("Cloud servers", Permission.READ))
    next(pg for pg in target.host_groups if pg.name == "Linux servers").permission = Permission.READ

    raw = RawDiff().compare(local, remote)
    schema = SchemaDiff().compare(local, remote)
    raw_text = _render(raw)
    schema_text = _render(schema, comparator="schema")
    show(raw_text)
    show(schema_text)
    assert raw == [
        Diff("user_group.Templar Users.gui_access",
             GuiAccess.INTERNAL, GuiAccess.DEFAULT),
        Diff("user_group.Templar Users.users_status",
             None, UsersStatus.ENABLED),
        Diff("user_group.Templar Users.host_groups", ["Templar Hosts"], None),
        Diff("user_group.Templar Users.host_groups", None, ["Cloud servers"]),
        Diff("user_group.Templar Users.host_groups[Linux servers].permission",
             Permission.NONE, Permission.READ),
    ]
    assert schema == [
        Diff("user_group.Templar Users.gui_access",
             GuiAccess.INTERNAL, GuiAccess.DEFAULT),
        Diff("user_group.Templar Users.host_groups", ["Templar Hosts"], None),
        Diff("user_group.Templar Users.host_groups", None, ["Cloud servers"]),
        Diff("user_group.Templar Users.host_groups[Linux servers].permission",
             Permission.NONE, Permission.READ),
    ]
    assert raw_text == "\n".join([
        "", HEADER, "  5 diffs across 1 entity", "",
        "  DIFF   user_group        Templar Users",
        "      ~ gui_access:",
        '        local:  "INTERNAL"',
        '        remote: "DEFAULT"',
        "      ~ users_status:",
        '        local:  null',
        '        remote: "ENABLED"',
        '      - host_groups: ["Templar Hosts"]',
        '      + host_groups: ["Cloud servers"]',
        "      ~ host_groups[Linux servers].permission:",
        '        local:  "NONE"',
        '        remote: "READ"',
        "",
        LEGEND, "",
    ])
    assert schema_text == "\n".join([
        "", "Checking declared state against zabbix.test (schema)",
        "  4 diffs across 1 entity", "",
        "  DIFF   user_group        Templar Users",
        "      ~ gui_access:",
        '        local:  "INTERNAL"',
        '        remote: "DEFAULT"',
        '      - host_groups: ["Templar Hosts"]',
        '      + host_groups: ["Cloud servers"]',
        "      ~ host_groups[Linux servers].permission:",
        '        local:  "NONE"',
        '        remote: "READ"',
        "",
        LEGEND, "",
    ])


def _undeclared_gui_access(remote_value):
    local, remote = Context(), APIContext(api=None)
    local._user_groups = {"Ops": UserGroup("Ops")}
    remote._user_groups = {"Ops": UserGroup("Ops", remote_value, UsersStatus.ENABLED)}
    return SchemaDiff().compare(local, remote)


def test_undeclared_gui_access_at_default_is_not_drift():
    assert _undeclared_gui_access(GuiAccess.DEFAULT) == []


def test_undeclared_gui_access_changed_on_remote_is_drift():
    assert _undeclared_gui_access(GuiAccess.INTERNAL) == [
        Diff("user_group.Ops.gui_access", None, GuiAccess.INTERNAL),
    ]


def test_undeclared_permissions():
    local, remote = Context(), APIContext(api=None)
    local._user_groups = {"Ops": UserGroup("Ops")}
    remote_group = UserGroup("Ops", GuiAccess.DEFAULT, UsersStatus.ENABLED)
    remote_group.clear_host_groups().clear_template_groups()
    remote._user_groups = {"Ops": remote_group}
    assert SchemaDiff().compare(local, remote) == []

    remote_group.link_host_group("Linux servers", Permission.READ)
    assert SchemaDiff().compare(local, remote) == [
        Diff("user_group.Ops.host_groups", None, ["Linux servers"]),
    ]


def test_referenced_only_entities_are_checked_for_existence_only():
    # The users file names the group, the hosts file links the template; neither declares it.
    local = Context()
    local.load(str(FIXTURES_DIR / "sample_set_user.yml"))
    local.load(str(REFERENCE_DIR / "hosts.yml"))
    full = Context()
    full.load(str(FIXTURES_DIR / "sample_user_group.yml"))
    full.load(str(REFERENCE_DIR / "templates.yml"))
    remote = _mirror(local)
    remote._user_groups = {"Templar Users": full.get_user_group("Templar Users")}
    remote._templates = {"Test Template": full.get_template("Test Template")}
    assert SchemaDiff().compare(local, remote) == []

    remote._user_groups = {}
    remote._templates = {}
    assert SchemaDiff().compare(local, remote) == [
        Diff("user_group", ["Templar Users"], None),
        Diff("template", ["Test Template"], None),
    ]


def test_group_declared_after_reference_is_compared():
    local = Context()
    local.load(str(FIXTURES_DIR / "sample_set_user.yml"))
    local.load(str(FIXTURES_DIR / "sample_user_group.yml"))
    remote = _mirror(local)
    remote._user_groups["Templar Users"].gui_access = GuiAccess.DISABLED
    assert SchemaDiff().compare(local, remote) == [
        Diff("user_group.Templar Users.gui_access", GuiAccess.INTERNAL, GuiAccess.DISABLED),
    ]


def test_list_added_and_removed(show):
    local = Context()
    local.load(str(FIXTURES_DIR / "sample_user_group.yml"))
    remote = _mirror(local)
    local._user_groups["Templar Users"].template_groups = []
    remote._user_groups["Templar Users"].host_groups = []

    raw = RawDiff().compare(local, remote)
    schema = SchemaDiff().compare(local, remote)
    text = _render(raw)
    show(text)
    expected = [
        Diff("user_group.Templar Users.host_groups",
             ["Linux servers", "Templar Hosts", "Virtual machines"], None),
        Diff("user_group.Templar Users.template_groups",
             None, ["Templar Templates"]),
    ]
    assert raw == expected
    assert schema == expected
    assert text == "\n".join([
        "", HEADER, "  2 diffs across 1 entity", "",
        "  DIFF   user_group        Templar Users",
        '      - host_groups: ["Linux servers", "Templar Hosts", "Virtual machines"]',
        '      + template_groups: ["Templar Templates"]',
        "",
        LEGEND, "",
    ])


def test_saml_partial(show):
    local = Context()
    local.load(str(FIXTURES_DIR / "sample_saml_config.yml"))
    remote = _mirror(local)
    remote._saml.username_attribute = "mail"

    raw = RawDiff().compare(local, remote)
    schema = SchemaDiff().compare(local, remote)
    text = _render(raw)
    show(text)
    expected = [Diff("saml.username_attribute", "usrEmail", "mail")]
    assert raw == expected
    assert schema == expected
    assert text == "\n".join([
        "", HEADER, "  1 diff across 1 entity", "",
        "  DIFF   saml            ",
        "      ~ username_attribute:",
        '        local:  "usrEmail"',
        '        remote: "mail"',
        "",
        LEGEND, "",
    ])


def test_ignore_policy(show):
    local = Context()
    local.load(str(FIXTURES_DIR / "sample_set_user.yml"))
    remote = _mirror(local)
    remote._users["zbx-service"].token.store_at = "/tmp/different.token"

    raw = RawDiff().compare(local, remote)
    schema = SchemaDiff().compare(local, remote)
    show(_render(raw))
    assert raw == [
        Diff("user.zbx-service.token.store_at",
             ".secrets/monitoring-ro.token", "/tmp/different.token"),
    ]
    assert schema == []


def test_pull_users_attaches_only_declared_token():
    from unittest.mock import MagicMock

    api = MagicMock()
    api.role.get.return_value = [{"roleid": "1", "name": "User role"}]
    api.mediatype.get.return_value = []
    api.user.get.return_value = [
        {"userid": "4", "username": "zbx-service", "roleid": "1", "usrgrps": [], "medias": []},
        {"userid": "5", "username": "zbx-other", "roleid": "1", "usrgrps": [], "medias": []},
    ]
    api.token.get.return_value = [
        {"userid": "4", "name": "hand-made", "expires_at": "0"},
        {"userid": "4", "name": "monitoring-ro", "expires_at": "0"},
        {"userid": "5", "name": "monitoring-ro", "expires_at": "0"},
    ]

    api_ctx = APIContext(api).pull_users(["zbx-service", "zbx-other"], {"zbx-service": "monitoring-ro"})

    assert api_ctx.get_user("zbx-service").token.name == "monitoring-ro"
    assert api_ctx.get_user("zbx-other").token is None


def test_pull_actions_names_trigger_condition_by_host_and_name():
    from unittest.mock import MagicMock

    api = MagicMock()
    api.action.get.return_value = [{
        "actionid": "9", "name": "Notify", "eventsource": "0", "status": "0", "esc_period": "1h",
        "filter": {"evaltype": "0", "conditions": [
            {"conditiontype": "2", "operator": "0", "value": "32", "formulaid": "A"},
        ]},
        "operations": [], "recovery_operations": [], "update_operations": [],
    }]
    api.trigger.get.return_value = [
        {"triggerid": "31", "description": "CPU high", "hosts": [{"host": "web01"}]},
        {"triggerid": "32", "description": "CPU high", "hosts": [{"host": "web02"}]},
    ]

    api_ctx = APIContext(api).pull_actions(["Notify"])

    assert api_ctx.get_action("Notify").to_dict()["filter"]["conditions"][0]["value"] == "web02/CPU high"


def test_pull_host_groups_registers_found_names():
    from unittest.mock import MagicMock

    api = MagicMock()
    api.hostgroup.get.return_value = [{"groupid": "7", "name": "Empty Host Group"}]

    api_ctx = APIContext(api).pull_host_groups(["Empty Host Group", "Absent"])

    api.hostgroup.get.assert_called_once_with(output=["name"], filter={"name": ["Empty Host Group", "Absent"]})
    assert list(api_ctx._host_groups) == ["Empty Host Group"]


def test_host_group_missing_on_remote(show):
    local = Context()
    local._host_groups = {"Empty Host Group": HostGroup("Empty Host Group")}
    diffs = RawDiff().compare(local, APIContext(api=None))
    show(_render(diffs))
    assert diffs == [Diff("host_group", ["Empty Host Group"], None)]


def test_host_group_present_on_remote():
    local = Context()
    local._host_groups = {"Empty Host Group": HostGroup("Empty Host Group")}
    assert RawDiff().compare(local, _mirror(local)) == []


def test_render_shows_entity_content():
    from zbxtemplar.decree.Token import Token

    text = _render([Diff("user.zbx-service.token", None, Token("monitoring-ro", Token.STDOUT, Token.EXPIRES_NEVER))])

    assert '"name": "monitoring-ro"' in text
    assert "object at" not in text


def _template(history="90d", dashboard=False):
    from zbxtemplar.catalog.zabbix_7_4 import functions
    from zbxtemplar.zabbix.Template import Template, TemplateGroup

    t = Template("Linux by Zabbix agent", [TemplateGroup("Templates/OS")])
    cpu = t.add_item("CPU load", "system.cpu.load")
    mem = t.add_item("Memory", "vm.memory.size", history=history)
    # Single-item expressions inline onto item.triggers; multi-item ones stay on
    # the template. Cover both -- each is a list of entities to compare.
    t.add_trigger("high load", functions.history.Last(cpu) > "5")
    t.add_trigger("low load", functions.history.Last(cpu) < "1")
    t.add_trigger("both busy",
                  (functions.history.Last(cpu) > "5") & (functions.history.Last(mem) < "1"))
    if dashboard:
        t.add_dashboard("Overview")
    return t


def _templates(local_tpl, remote_tpl):
    local, remote = Context(), APIContext(api=None)
    local._templates = {local_tpl.name: local_tpl}
    remote._templates = {remote_tpl.name: remote_tpl}
    return local, remote


def test_template_identical():
    """Lists of entities compare by key, not object identity."""
    local, remote = _templates(_template(), _template())
    assert SchemaDiff().compare(local, remote) == []


def test_template_unparsed_field_is_not_drift():
    """Template.from_dict never parses dashboards, so the remote side is always
    empty; IGNORE keeps that gap from surfacing as drift."""
    local, remote = _templates(_template(dashboard=True), _template())
    assert SchemaDiff().compare(local, remote) == []


def test_template_item_drift(show):
    local, remote = _templates(_template(history="7d"), _template())
    diffs = SchemaDiff().compare(local, remote)
    show(_render(diffs, "schema"))
    assert diffs == [
        Diff("template.Linux by Zabbix agent.items[vm.memory.size].history", "7d", "90d"),
    ]


def test_template_multi_item_trigger_drift(show):
    """Multi-item triggers live on the template, not the item, and reach the
    comparator through the WithTriggers property."""
    local_tpl, remote_tpl = _template(), _template()
    remote_tpl._triggers[0].priority = TriggerPriority.DISASTER
    local, remote = _templates(local_tpl, remote_tpl)
    diffs = SchemaDiff().compare(local, remote)
    show(_render(diffs, "schema"))
    assert diffs == [
        Diff("template.Linux by Zabbix agent.triggers[both busy].priority",
             TriggerPriority.NOT_CLASSIFIED, TriggerPriority.DISASTER),
    ]


def _template_with(item=None, trigger=None):
    """A template read from an export, as both sides of inquest are."""
    from zbxtemplar.zabbix.Template import Template

    return Template.from_dict({
        "name": "T", "template": "T", "groups": [{"name": "G"}],
        "items": [{"name": "I", "key": "k", **(item or {}),
                   "triggers": [{"name": "Tr", "expression": "last(/T/k)=1", **(trigger or {})}]}],
    })


_STEP = {"type": "MULTIPLIER", "parameters": ["8"]}


@pytest.mark.parametrize("local, remote, field, values", [
    ({}, {"item": {"delay": "5m"}}, "delay", (None, "5m")),
    ({"item": {"delay": "30s"}}, {}, "delay", ("30s", "1m")),
    ({"item": {"history": "90d"}}, {}, "history", ("90d", "31d")),
    ({"item": {"preprocessing": [_STEP]}}, {}, "preprocessing", ([_STEP], None)),
    ({"item": {"valuemap": {"name": "A"}}}, {"item": {"valuemap": {"name": "B"}}},
     "valuemap", ({"name": "A"}, {"name": "B"})),
    ({}, {"trigger": {"status": "DISABLED"}}, "triggers[Tr].status", (None, "DISABLED")),
    ({"trigger": {"manual_close": "YES"}}, {}, "triggers[Tr].manual_close", ("YES", None)),
])
def test_template_field_drift(local, remote, field, values):
    ctx, api_ctx = _templates(_template_with(**local), _template_with(**remote))
    expected = [Diff(f"template.T.items[k].{field}", *values)]
    assert SchemaDiff().compare(ctx, api_ctx) == expected
    assert RawDiff().compare(ctx, api_ctx) == expected


@pytest.mark.parametrize("local, remote", [
    ({"item": {"delay": "1m", "status": "ENABLED"}}, {}),  # an export leaves defaults out
    ({"item": {"history": "31d", "trends": "365d"}}, {}),
    ({"item": {"status_codes": "200", "follow_redirects": "YES", "posts": ""}}, {}),
    ({"item": {"description": "a\nb\n"}}, {"item": {"description": "a\nb"}}),  # Zabbix trims text
])
def test_template_field_without_drift(local, remote):
    ctx, api_ctx = _templates(_template_with(**local), _template_with(**remote))
    assert SchemaDiff().compare(ctx, api_ctx) == []
    assert RawDiff().compare(ctx, api_ctx) == []


@pytest.mark.parametrize("local, remote", [
    ({}, {"timeout": "5s"}),
    ({"preprocessing": [{"type": "CHANGE_PER_SECOND"}]},
     {"preprocessing": [{"type": "CHANGE_PER_SECOND", "error_handler": "DISCARD_VALUE"}]}),
])
def test_undeclared_field_without_known_default_is_reported_in_raw_only(local, remote):
    ctx, api_ctx = _templates(_template_with(local), _template_with(remote))
    assert SchemaDiff().compare(ctx, api_ctx) == []
    assert len(RawDiff().compare(ctx, api_ctx)) == 1


def test_action_filter_equal_all_shapes():
    from zbxtemplar.decree.Action import AutoregistrationAction
    from zbxtemplar.decree.action_conditions import (
        ConditionList, EvalType, HostGroupCondition, HostTemplateCondition,
    )
    from zbxtemplar.inquest.ActionComparator import ActionComparator

    pairs = [
        (AutoregistrationAction("a"), AutoregistrationAction("a")),
    ]

    a = AutoregistrationAction("a")
    a.set_conditions(ConditionList(EvalType.AND).add(HostGroupCondition("g")))
    b = AutoregistrationAction("a")
    b.set_conditions(ConditionList(EvalType.AND).add(HostGroupCondition("g")))
    pairs.append((a, b))

    a = AutoregistrationAction("a")
    a.set_conditions(HostGroupCondition("g") | HostTemplateCondition("t"))
    b = AutoregistrationAction("a")
    b.set_conditions(HostGroupCondition("g") | HostTemplateCondition("t"))
    pairs.append((a, b))

    for local, remote in pairs:
        assert ActionComparator.compare(RawDiff(), local, remote, "act") == []


def test_action_filter_set_or_unset(show):
    from zbxtemplar.decree.Action import AutoregistrationAction
    from zbxtemplar.decree.action_conditions import HostGroupCondition
    from zbxtemplar.inquest.ActionComparator import ActionComparator

    has_filter = AutoregistrationAction("a")
    has_filter.set_conditions(HostGroupCondition("g"))
    bare = AutoregistrationAction("a")

    diffs = ActionComparator.compare(RawDiff(), has_filter, bare, "action.a")
    assert diffs == [Diff("action.a.filter", "ConditionExpression", None)]
    text = _render(diffs)
    show(text)
    assert text == "\n".join([
        "", HEADER, "  1 diff across 1 entity", "",
        "  DIFF   action            a",
        "      ~ filter:",
        '        local:  "ConditionExpression"',
        "        remote: null",
        "",
        LEGEND, "",
    ])

    diffs = ActionComparator.compare(RawDiff(), bare, has_filter, "action.a")
    assert diffs == [Diff("action.a.filter", None, "ConditionExpression")]


def test_action_filter_shape_mismatch(show):
    from zbxtemplar.decree.Action import AutoregistrationAction
    from zbxtemplar.decree.action_conditions import (
        ConditionList, EvalType, HostGroupCondition,
    )
    from zbxtemplar.inquest.ActionComparator import ActionComparator

    local = AutoregistrationAction("a")
    local.set_conditions(ConditionList(EvalType.AND).add(HostGroupCondition("g")))
    remote = AutoregistrationAction("a")
    remote.set_conditions(HostGroupCondition("g"))

    diffs = ActionComparator.compare(RawDiff(), local, remote, "action.a")
    assert diffs == [Diff("action.a.filter", "ConditionList", "ConditionExpression")]
    text = _render(diffs)
    show(text)
    assert text == "\n".join([
        "", HEADER, "  1 diff across 1 entity", "",
        "  DIFF   action            a",
        "      ~ filter:",
        '        local:  "ConditionList"',
        '        remote: "ConditionExpression"',
        "",
        LEGEND, "",
    ])


def test_action_filter_list_branches(show):
    from zbxtemplar.decree.Action import AutoregistrationAction
    from zbxtemplar.decree.action_conditions import (
        ConditionList, EvalType,
        HostGroupCondition, HostMetadataCondition, HostTemplateCondition,
    )
    from zbxtemplar.inquest.ActionComparator import ActionComparator

    local = AutoregistrationAction("a")
    local.set_conditions(
        ConditionList(EvalType.AND)
        .add(HostGroupCondition("g1"))
        .add(HostGroupCondition("same"))
        .add(HostTemplateCondition("t1"))
        .add(HostGroupCondition("only-local"))
    )
    remote = AutoregistrationAction("a")
    remote.set_conditions(
        ConditionList(EvalType.OR)
        .add(HostGroupCondition("g2"))
        .add(HostGroupCondition("same"))
        .add(HostMetadataCondition("p"))
    )

    diffs = ActionComparator.compare(RawDiff(), local, remote, "action.a")
    assert diffs == [
        Diff("action.a.filter.evaltype", "AND", "OR"),
        Diff("action.a.filter[0].value", "g1", "g2"),
        Diff(
            "action.a.filter[2]",
            "HostTemplateCondition(op=EQUALS, value='t1')",
            "HostMetadataCondition(op=CONTAINS, value='p')",
        ),
        Diff("action.a.filter", ["HostGroupCondition(op=EQUALS, value='only-local')"], None),
    ]
    text = _render(diffs)
    show(text)
    assert text == "\n".join([
        "", HEADER, "  4 diffs across 1 entity", "",
        "  DIFF   action            a",
        "      ~ filter.evaltype:",
        '        local:  "AND"',
        '        remote: "OR"',
        "      ~ filter[0].value:",
        '        local:  "g1"',
        '        remote: "g2"',
        "      ~ filter[2]:",
        '        local:  "HostTemplateCondition(op=EQUALS, value=\'t1\')"',
        '        remote: "HostMetadataCondition(op=CONTAINS, value=\'p\')"',
        '      - filter: ["HostGroupCondition(op=EQUALS, value=\'only-local\')"]',
        "",
        LEGEND, "",
    ])


def test_action_filter_expression_branches(show):
    from zbxtemplar.decree.Action import AutoregistrationAction
    from zbxtemplar.decree.action_conditions import ConditionExpression
    from zbxtemplar.inquest.ActionComparator import ActionComparator

    local = AutoregistrationAction("a")
    local.set_conditions(ConditionExpression.from_dict({
        "evaltype": 3,
        "formula": "A and B",
        "conditions": [
            {"conditiontype": 0,  "operator": 0, "value": "g-local",  "formulaid": "A"},
            {"conditiontype": 13, "operator": 0, "value": "t-shared", "formulaid": "B"},
        ],
    }))
    remote = AutoregistrationAction("a")
    remote.set_conditions(ConditionExpression.from_dict({
        "evaltype": 3,
        "formula": "A or B or C",
        "conditions": [
            {"conditiontype": 0,  "operator": 0, "value": "g-remote", "formulaid": "A"},
            {"conditiontype": 13, "operator": 0, "value": "t-shared", "formulaid": "B"},
            {"conditiontype": 0,  "operator": 0, "value": "extra",    "formulaid": "C"},
        ],
    }))

    diffs = ActionComparator.compare(RawDiff(), local, remote, "action.a")
    assert diffs == [
        Diff("action.a.filter.formula", "A and B", "A or B or C"),
        Diff("action.a.filter", None, ["HostGroupCondition(op=EQUALS, value='extra')"]),
        Diff("action.a.filter[A].value", "g-local", "g-remote"),
    ]
    text = _render(diffs)
    show(text)
    assert text == "\n".join([
        "", HEADER, "  3 diffs across 1 entity", "",
        "  DIFF   action            a",
        "      ~ filter.formula:",
        '        local:  "A and B"',
        '        remote: "A or B or C"',
        '      + filter: ["HostGroupCondition(op=EQUALS, value=\'extra\')"]',
        "      ~ filter[A].value:",
        '        local:  "g-local"',
        '        remote: "g-remote"',
        "",
        LEGEND, "",
    ])


def test_action_op_grouping_pairing_tails(show):
    from zbxtemplar.decree.Action import AutoregistrationAction
    from zbxtemplar.decree.action_operations import SetInventoryModeOperation
    from zbxtemplar.inquest.ActionComparator import ActionComparator

    local = AutoregistrationAction("act")
    local.operations.send_message(users=["alice"], subject="A")
    local.operations.add_host()
    local.operations.add_to_group("g1")
    local.operations.link_template("t1")
    local.operations.set_inventory_mode(SetInventoryModeOperation.MANUAL)
    local.operations.disable_host()

    remote = AutoregistrationAction("act")
    remote.operations.send_message(users=["alice"], subject="A_PRIME")
    remote.operations.add_host()
    remote.operations.add_to_group("g2")
    remote.operations.link_template("t2")
    remote.operations.set_inventory_mode(SetInventoryModeOperation.AUTOMATIC)
    remote.operations.enable_host()

    diffs = ActionComparator.compare(RawDiff(), local, remote, "action.act")
    assert diffs == [
        Diff("action.act.operations[SendMessageOperation][0].subject", "A", "A_PRIME"),
        Diff("action.act.operations[AddToGroupOperation][0].group", "g1", "g2"),
        Diff("action.act.operations[LinkTemplateOperation][0].template", "t1", "t2"),
        Diff("action.act.operations", None, ["EnableHostOperation"]),
        Diff("action.act.operations", ["DisableHostOperation"], None),
        Diff("action.act.operations[SetInventoryModeOperation][0].inventory_mode", 0, 1),
    ]

    text = _render(diffs)
    show(text)
    assert text == "\n".join([
        "", HEADER, "  6 diffs across 1 entity", "",
        "  DIFF   action            act",
        "      ~ operations[SendMessageOperation][0].subject:",
        '        local:  "A"',
        '        remote: "A_PRIME"',
        "      ~ operations[AddToGroupOperation][0].group:",
        '        local:  "g1"',
        '        remote: "g2"',
        "      ~ operations[LinkTemplateOperation][0].template:",
        '        local:  "t1"',
        '        remote: "t2"',
        '      + operations: ["EnableHostOperation"]',
        '      - operations: ["DisableHostOperation"]',
        "      ~ operations[SetInventoryModeOperation][0].inventory_mode:",
        "        local:  0",
        "        remote: 1",
        "",
        LEGEND, "",
    ])


@pytest.mark.parametrize("tls_accept, expected", [
    ("2", []),
    ("3", [Diff("autoregistration.encryption.accept", None, ["UNENCRYPTED"])]),
])
def test_autoregistration_encryption(tls_accept, expected):
    local = Context()
    local._merge_decree(Decree.from_data({"encryption": {"autoregistration": {
        "accept": "PSK", "psk_identity": "autoreg", "psk": "${AUTOREG_PSK}",
    }}}))
    api = MagicMock()
    api.autoregistration.get.return_value = {"tls_accept": tls_accept}
    diffs = SchemaDiff().compare(local, APIContext.from_context(local, api))
    assert diffs == expected
