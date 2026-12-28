import pytest

from zbxtemplar.modules import Context
from tests.paths import FIXTURES_DIR, REFERENCE_DIR


class TestZabbixExport:
    def test_template_group_missing(self):
        ctx = Context().load(str(REFERENCE_DIR / "templates.yml"))
        with pytest.raises(ValueError, match="not found in context"):
            ctx.get_template_group("Nonexistent")

    def test_get_item(self):
        ctx = Context().load(str(REFERENCE_DIR / "templates.yml"))
        item = ctx.get_item("Test Template", "item.test[1]")
        assert item.name == "Item 1"
        assert item._host == "Test Template"

    def test_root_level_trigger_keeps_owner(self):
        ctx = Context().load(str(REFERENCE_DIR / "templates.yml"))
        trigger = ctx.get_template("Test Template").get_trigger("Complex trigger")
        assert trigger._host == "Test Template"

    def test_get_item_missing(self):
        ctx = Context().load(str(REFERENCE_DIR / "templates.yml"))
        with pytest.raises(ValueError, match="not found on template"):
            ctx.get_item("Test Template", "item.nonexistent")

    def test_get_graph(self):
        ctx = Context().load(str(REFERENCE_DIR / "templates.yml"))
        graph = ctx.get_graph("Test Template", "Test Graph")
        assert graph.name == "Test Graph"

    def test_get_graph_missing(self):
        ctx = Context().load(str(REFERENCE_DIR / "templates.yml"))
        with pytest.raises(ValueError, match="not found on template"):
            ctx.get_graph("Test Template", "Nonexistent")

    def test_macros_from_templates(self):
        ctx = Context().load(str(REFERENCE_DIR / "templates.yml"))
        tmpl = ctx.get_template("Test Template")
        assert tmpl.macros["MY_MACRO"].value == "1"

    def test_combined_file(self):
        ctx = Context().load(str(REFERENCE_DIR / "combined.yml"))

        # template group
        tg = ctx.get_template_group("Templar Templates")
        assert tg.name == "Templar Templates"

        # host group
        hg = ctx.get_host_group("Templar Hosts")
        assert hg.name == "Templar Hosts"

        # template with macros, tags, items
        tmpl = ctx.get_template("Test Template")
        assert tmpl.name == "Test Template"
        assert tmpl.groups[0] is tg
        assert "MY_MACRO" in tmpl.macros
        assert tmpl.macros["MY_MACRO"].value == "1"
        assert any(t.name == "Service" for t in tmpl.tags.values())
        assert len(tmpl.items) == 3
        item1 = next(i for i in tmpl.items if i.key == "item.test[1]")
        assert item1.name == "Item 1"
        assert any(t.name == "Service" for t in item1.tags.values())
        assert len(item1.triggers) == 1
        assert item1.triggers[0].name == "Simple trigger"
        assert item1.triggers[0].priority.value == "HIGH"

        # host with macros, tags, items, linked template
        host = ctx.get_host("Templar Host")
        assert host.name == "Templar Host"
        assert host.groups[0] is hg
        assert "MY_HOST_MACRO" in host.macros
        assert len(host.templates) == 1
        assert host.templates[0] is tmpl
        assert len(host.items) == 1
        host_item = host.items[0]
        assert host_item.key == "item.test[own]"
        assert len(host_item.triggers) == 2
        host_trigger_names_inline = [t.name for t in host_item.triggers]
        assert "Host Simple trigger" in host_trigger_names_inline
        assert "Host Complex trigger" in host_trigger_names_inline

        # root-level triggers attached to their owners
        tmpl_trigger_names = [t.name for t in tmpl.triggers]
        assert "Complex trigger" in tmpl_trigger_names
        assert host.triggers == []


class TestDecree:
    def test_user_group(self):
        ctx = Context().load(str(FIXTURES_DIR / "user_group.decree.yml"))
        ug = ctx.get_user_group("Templar Users")
        assert ug.gui_access == "INTERNAL"
        assert [(g.name, g.permission) for g in ug.host_groups] == [
            ("Linux servers", "NONE"), ("Virtual machines", "READ"),
        ]

    def test_user_group_collects_host_groups(self):
        ctx = Context().load(str(FIXTURES_DIR / "user_group.decree.yml"))
        assert sorted(ctx._host_groups) == ["Linux servers", "Virtual machines"]

    def test_user_group_collects_template_groups(self):
        ctx = Context().load(str(FIXTURES_DIR / "user_group.decree.yml"))
        assert sorted(ctx._template_groups) == ["Test Template"]

    def test_add_user_collects_groups(self):
        ctx = Context().load(str(FIXTURES_DIR / "add_user.yml"))
        assert sorted(ctx._user_groups) == ["Templar Users"]


class TestSetMacro:
    def test_macro_values(self):
        ctx = Context().load(str(FIXTURES_DIR / "set_macro.yml"))
        assert ctx.get_macro("{$SNMP_COMMUNITY}").value == "public"
        secret = ctx.get_macro("{$DB_PASSWORD}")
        assert (secret.value, secret.type) == ("MY_PASSWORD", "SECRET_TEXT")


class TestMultipleLoads:
    def test_accumulates(self):
        ctx = Context()
        ctx.load(str(REFERENCE_DIR / "templates.yml"))
        ctx.load(str(REFERENCE_DIR / "hosts.yml"))
        ctx.load(str(FIXTURES_DIR / "set_macro.yml"))
        ctx.load(str(FIXTURES_DIR / "user_group.decree.yml"))
        assert sorted(ctx._template_groups) == ["Templar Templates", "Test Template"]
        assert sorted(ctx._host_groups) == ["Linux servers", "Templar Hosts", "Virtual machines"]
        assert sorted(ctx._user_groups) == ["Templar Users"]
        assert sorted(ctx._macros) == ["DB_PASSWORD", "SNMP_COMMUNITY"]

    def test_chaining(self):
        ctx = (Context()
               .load(str(REFERENCE_DIR / "templates.yml"))
               .load(str(FIXTURES_DIR / "user_group.decree.yml")))
        assert sorted(ctx._template_groups) == ["Templar Templates", "Test Template"]
        assert sorted(ctx._user_groups) == ["Templar Users"]


    def test_reverse_order_preserves_identity(self):
        """Host loaded first creates a stub template; templates loaded second upgrades in-place.
        Host object keeps its reference to the same template object."""
        ctx = Context()
        ctx.load(str(REFERENCE_DIR / "hosts.yml"))

        host = ctx.get_host("Templar Host")
        linked_tmpl = host.templates[0]
        assert linked_tmpl.name == "Test Template"
        assert len(linked_tmpl.items) == 0  # stub — no items yet

        # Load templates — should upgrade the stub, not replace it
        ctx.load(str(REFERENCE_DIR / "templates.yml"))

        tmpl_rich = ctx.get_template("Test Template")
        assert tmpl_rich is linked_tmpl  # same object
        assert len(linked_tmpl.items) == 3  # now has items
        assert host.templates[0] is tmpl_rich  # host still points to it

    def test_reverse_order_host_group_upgraded(self):
        """Host group stub from hosts file gets upgraded when combined file reloads it."""
        ctx = Context()
        ctx.load(str(REFERENCE_DIR / "hosts.yml"))

        hg = ctx.get_host_group("Templar Hosts")
        host = ctx.get_host("Templar Host")
        assert host.groups[0] is hg

        # Reload from combined — same host group should be upgraded in-place
        ctx.load(str(REFERENCE_DIR / "combined.yml"))

        hg_after = ctx.get_host_group("Templar Hosts")
        assert hg_after is hg
        assert host.groups[0] is hg  # host still references the same object


class TestGroupsOnly:
    @pytest.mark.parametrize("section, lookup", [
        ("host_groups", "get_host_group"),
        ("template_groups", "get_template_group"),
    ])
    def test_export_with_only_groups(self, tmp_path, section, lookup):
        p = tmp_path / "groups.yml"
        p.write_text(f"zabbix_export:\n  version: '7.4'\n  {section}:\n    - {{name: Prod}}\n")
        assert getattr(Context().load(str(p)), lookup)("Prod").name == "Prod"


class TestMediaTypes:
    def test_media_type(self, tmp_path):
        p = tmp_path / "media.yml"
        p.write_text("zabbix_export:\n  version: '7.4'\n  media_types:\n    - {name: Notify, type: SCRIPT}\n")
        ctx = Context().load(str(p))
        assert ctx.get_media_type("Notify") == "Notify"
        with pytest.raises(ValueError, match="Media type 'Nope' not found in context"):
            ctx.get_media_type("Nope")

    def test_media_type_without_name_rejected(self, tmp_path):
        p = tmp_path / "media.yml"
        p.write_text("zabbix_export:\n  media_types:\n    - {type: SCRIPT}\n")
        with pytest.raises(ValueError, match="every entry needs a name"):
            Context().load(str(p))


class TestUnknownFormat:
    def test_unknown_keys_rejected(self, tmp_path):
        p = tmp_path / "junk.yml"
        p.write_text("totally_bogus_key: 1\nanother_nonsense: 2\n")
        with pytest.raises(ValueError, match="unknown format"):
            Context().load(str(p))

    def test_export_without_known_sections_rejected(self, tmp_path):
        p = tmp_path / "empty.yml"
        p.write_text("zabbix_export:\n  version: '7.4'\n")
        with pytest.raises(ValueError, match="unknown format"):
            Context().load(str(p))

    def test_error_shows_keys(self, tmp_path):
        p = tmp_path / "junk.yml"
        p.write_text("totally_bogus_key: 1\nanother_nonsense: 2\n")
        with pytest.raises(ValueError, match="totally_bogus_key"):
            Context().load(str(p))

