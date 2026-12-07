import pytest

from zbxtemplar.decree.Action import AutoregistrationAction
from zbxtemplar.decree.action_operations import AutoregistrationOperations
from zbxtemplar.inquest import RawDiff
from zbxtemplar.inquest.ActionComparator import ActionComparator


@pytest.mark.parametrize("call, expected", [
    (lambda ops: ops.remove_host(),
     {"operationtype": 3}),
    (lambda ops: ops.remove_from_group("Linux Servers"),
     {"operationtype": 5, "opgroup": [{"groupid": "Linux Servers"}]}),
    (lambda ops: ops.unlink_template("Template OS Linux"),
     {"operationtype": 7, "optemplate": [{"templateid": "Template OS Linux"}]}),
    (lambda ops: ops.add_host_tag("env", "prod"),
     {"operationtype": 13, "optag": [{"tag": "env", "value": "prod"}]}),
    (lambda ops: ops.remove_host_tag("env"),
     {"operationtype": 14, "optag": [{"tag": "env", "value": ""}]}),
])
def test_autoregistration_operation_round_trip(call, expected):
    ops = AutoregistrationOperations()
    call(ops)
    assert ops.to_list() == [expected]
    assert AutoregistrationOperations.from_dict([expected]).to_list() == [expected]


@pytest.mark.parametrize("key, entries", [
    ("opgroup", [{"groupid": "g1"}, {"groupid": "g2"}]),
    ("optemplate", [{"templateid": "t1"}, {"templateid": "t2"}]),
    ("optag", [{"tag": "env", "value": "test"}, {"tag": "role", "value": ""}]),
])
def test_autoregistration_multi_target_op_loads_as_one_op_per_target(key, entries):
    optype = {"opgroup": 4, "optemplate": 6, "optag": 13}[key]
    ops = AutoregistrationOperations.from_dict([{"operationtype": optype, key: entries}])
    assert ops.to_list() == [{"operationtype": optype, key: [e]} for e in entries]


def test_grouped_tag_op_matches_separate_tag_ops():
    local = AutoregistrationAction("act")
    local.operations.add_host_tag("env", "test").add_host_tag("role")

    remote = AutoregistrationAction("act")
    remote.operations = AutoregistrationOperations.from_dict([
        {"operationtype": 13, "optag": [{"tag": "env", "value": "test"}, {"tag": "role", "value": ""}]},
    ])

    assert ActionComparator.compare(RawDiff(), local, remote, "action.act") == []
