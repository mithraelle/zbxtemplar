import os

import yaml

from zbxtemplar.decree.Action import Action
from zbxtemplar.decree.UserGroup import UserGroup
from zbxtemplar.decree.User import User
from zbxtemplar.decree.Encryption import AutoregistrationEncryption, HostEncryption
from zbxtemplar.decree.saml import SamlProvider
from zbxtemplar.zabbix.macro import Macro
from zbxtemplar.zabbix.Graph import Graph
from zbxtemplar.zabbix.Item import Item
from zbxtemplar.zabbix.Template import Template, TemplateGroup
from zbxtemplar.zabbix.Host import Host, HostGroup
from zbxtemplar.dicts.Schema import Schema
from zbxtemplar.dicts.ZabbixExport import ZabbixExport
from zbxtemplar.dicts.Decree import Decree
from zbxtemplar.dicts.Scroll import Scroll
from zbxtemplar.versions import schema_for


class Context:
    """Read-only registry of Zabbix entities loaded from YAML files via ``--context``.

    Populated by the CLI before ``compose()`` is called. Use ``get_*()`` methods to
    resolve named entities for use in decree conditions, permissions, and SAML provisioning.
    All ``get_*()`` methods raise ValueError if the requested name is not found.
    """

    _FORMATS = {
        ZabbixExport: "_merge_zabbix_export",
        Scroll: "_merge_scroll",
        Decree: "_merge_decree",
    }

    def __init__(self):
        self._macros: dict[str, Macro] = {}
        self._template_groups = {}
        self._host_groups = {}
        self._templates = {}
        self._hosts = {}
        self._media_types: set[str] = set()
        self._user_groups = {}
        self._users: dict[str, User] = {}
        self._saml: SamlProvider | None = None
        self._host_encryptions: dict[str, HostEncryption] = {}
        self._autoregistration: dict[str, AutoregistrationEncryption] = {}
        self._actions: dict[str, Action] = {}

    def get_macro(self, name: str) -> Macro:
        """Look up a global macro by name. Name may include or omit ``{$...}`` braces."""
        clean = name.replace("{$", "").replace("}", "")
        if clean not in self._macros:
            raise ValueError(f"Macro '{name}' not found in context")
        return self._macros[clean]

    def get_template_group(self, name: str) -> TemplateGroup:
        """Look up a template group by name."""
        if name not in self._template_groups:
            raise ValueError(f"Template group '{name}' not found in context")
        return self._template_groups[name]

    def get_host_group(self, name: str) -> HostGroup:
        """Look up a host group by name."""
        if name not in self._host_groups:
            raise ValueError(f"Host group '{name}' not found in context")
        return self._host_groups[name]

    def get_template(self, name: str) -> Template:
        """Look up a template by name."""
        if name not in self._templates:
            raise ValueError(f"Template '{name}' not found in context")
        return self._templates[name]

    def get_item(self, template: str, key: str) -> Item:
        """Look up an item by key on a context template."""
        for item in self.get_template(template).items:
            if item.key == key:
                return item
        raise ValueError(f"Item '{key}' not found on template '{template}' in context")

    def get_graph(self, template: str, name: str) -> Graph:
        """Look up a graph by name on a context template."""
        for graph in self.get_template(template).graphs:
            if graph.name == name:
                return graph
        raise ValueError(f"Graph '{name}' not found on template '{template}' in context")

    def get_host(self, name: str) -> Host:
        """Look up a host by name."""
        if name not in self._hosts:
            raise ValueError(f"Host '{name}' not found in context")
        return self._hosts[name]

    def get_media_type(self, name: str) -> str:
        """Check that a media type is in the context and return its name."""
        if name not in self._media_types:
            raise ValueError(f"Media type '{name}' not found in context")
        return name

    def get_user_group(self, name: str) -> UserGroup:
        """Look up a user group by name."""
        if name not in self._user_groups:
            raise ValueError(f"User group '{name}' not found in context")
        return self._user_groups[name]

    @staticmethod
    def _upsert(registry: dict, key, obj):
        if key in registry:
            registry[key].__dict__.update(obj.__dict__, _reference_only=False)
        else:
            registry[key] = obj

    @staticmethod
    def _reference(registry: dict, key, obj):
        """Register an entity known only by name, unless it is already there. Inquest checks only that it exists."""
        obj._reference_only = True
        return registry.setdefault(key, obj)

    def load(self, filename: str, api=None):
        """Load a YAML file. With ``api``, use the schema of that server's Zabbix version."""
        path = os.path.abspath(filename)
        prev_base = Schema._base_dir
        Schema._base_dir = os.path.dirname(path)
        try:
            entity_cls = Schema.detect_type(filename)
            data = Schema._load_yaml(path)
            merge = getattr(self, self._FORMATS[entity_cls])
            if api is not None:
                entity_cls = schema_for(entity_cls, api)
            merge(entity_cls.from_data(data))
            return self
        finally:
            Schema._base_dir = prev_base

    def _merge_zabbix_export(self, zx: ZabbixExport):
        for g in zx.template_groups or []:
            self._upsert(self._template_groups, g.name, g)
        for g in zx.host_groups or []:
            self._upsert(self._host_groups, g.name, g)
        for t in zx.templates or []:
            t.groups = [self._template_groups.setdefault(g.name, g) for g in t.groups]
            self._upsert(self._templates, t.name, t)
        for h in zx.hosts or []:
            h.groups = [self._host_groups.setdefault(g.name, g) for g in h.groups]
            h.templates = [self._reference(self._templates, tpl.name, tpl) for tpl in h.templates]
            self._upsert(self._hosts, h.name, h)
        for m in zx.media_types or []:
            if not isinstance(m, dict) or not m.get("name"):
                raise ValueError("ZabbixExport.media_types: every entry needs a name")
            self._media_types.add(m["name"])

    def _merge_decree(self, decree: Decree):
        for ug in decree.user_group or []:
            self._upsert(self._user_groups, ug.name, ug)
            for hg in ug.host_groups or []:
                self._host_groups.setdefault(hg.name, HostGroup(hg.name))
            for tg in ug.template_groups or []:
                self._template_groups.setdefault(tg.name, TemplateGroup(tg.name))
        for u in decree.add_user or []:
            self._upsert(self._users, u.username, u)
            for name in u.groups or []:
                self._reference(self._user_groups, name, UserGroup(name))
        if decree.saml is not None:
            self._saml = decree.saml
        for enc in decree.encryption or []:
            for host in enc.hosts or []:
                self._upsert(self._host_encryptions, host.host, host)
            if enc.autoregistration is not None:
                self._autoregistration["encryption"] = enc.autoregistration
        for action in decree.actions or []:
            self._upsert(self._actions, action.name, action)

    def get_action(self, name: str) -> Action:
        """Look up an action by name."""
        if name not in self._actions:
            raise ValueError(f"Action '{name}' not found in context")
        return self._actions[name]

    def get_saml(self) -> SamlProvider:
        """Look up the SAML provider config."""
        if self._saml is None:
            raise ValueError("SAML config not found in context")
        return self._saml

    def get_host_encryption(self, host: str) -> HostEncryption:
        """Look up host encryption settings by host technical name."""
        if host not in self._host_encryptions:
            raise ValueError(f"Host encryption '{host}' not found in context")
        return self._host_encryptions[host]

    def _merge_scroll(self, scroll: Scroll):
        for m in scroll.set_macro or []:
            self._upsert(self._macros, m.name, m)
        for path in scroll.apply or []:
            with open(Schema._resolve_path(path)) as f:
                raw = yaml.safe_load(f)
            self._merge_zabbix_export(ZabbixExport.from_data(raw))
        if scroll.decree is not None:
            self._merge_decree(scroll.decree)