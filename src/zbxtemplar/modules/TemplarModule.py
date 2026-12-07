from zbxtemplar.modules.BaseModule import BaseModule
from zbxtemplar.zabbix.Template import Template, TemplateGroup
from zbxtemplar.zabbix.Host import Host, HostGroup


class TemplarModule(BaseModule):
    """Module for building Zabbix template and host definitions.

    Subclass and implement ``compose()`` to create templates and hosts.
    Use ``add_macro()`` for module-level macros accessible to all entities via ``get_macro()``.

    Usage: subclass, implement ``compose()``, instantiate to run it.
    """

    def __init__(self, **kwargs):
        self.templates: list[Template] = []
        self.hosts: list[Host] = []
        self.host_groups: list[HostGroup] = []
        super().__init__(**kwargs)

    def add_template(self, name: str, groups: list[TemplateGroup]) -> Template:
        """Create and register a template. Raises ValueError on duplicate name.

        Args:
            name: Template display name.
            groups: Template groups this template belongs to.
        """
        if any(t.name == name for t in self.templates):
            raise ValueError(
                f"{type(self).__name__}: duplicate template '{name}'"
            )
        template = Template(name=name, groups=groups)
        self.templates.append(template)
        return template

    def add_host(self, name: str, groups: list[HostGroup]) -> Host:
        """Create and register a host. Raises ValueError on duplicate name.

        Args:
            name: Host technical name.
            groups: Host groups this host belongs to.
        """
        if any(h.name == name for h in self.hosts):
            raise ValueError(
                f"{type(self).__name__}: duplicate host '{name}'"
            )
        host = Host(name=name, groups=groups)
        self.hosts.append(host)
        return host

    def add_host_group(self, group: HostGroup | str) -> HostGroup:
        """Register a host group, exported even if no host belongs to it.
        Raises ValueError on duplicate name.

        Args:
            group: HostGroup object or host group name.
        """
        if isinstance(group, str):
            group = HostGroup(group)
        if any(g.name == group.name for g in self.host_groups):
            raise ValueError(
                f"{type(self).__name__}: duplicate host group '{group.name}'"
            )
        self.host_groups.append(group)
        return group

    def _export_templates(self, zx: dict):
        if not self.templates:
            return
        groups = {}
        for t in self.templates:
            if not t.groups:
                raise ValueError(f"Template '{t.name}' has no groups. Add at least one TemplateGroup.")
            for g in t.groups:
                groups[g.name] = g
        zx["template_groups"] = [g.to_dict() for g in sorted(groups.values(), key=lambda g: g.name)]
        zx["templates"] = [t.to_dict() for t in self.templates]

    def _export_hosts(self, zx: dict):
        groups = {g.name: g for g in self.host_groups}
        for h in self.hosts:
            if not h.groups:
                raise ValueError(f"Host '{h.name}' has no groups. Add at least one HostGroup.")
            for g in h.groups:
                groups[g.name] = g
        if groups:
            zx["host_groups"] = [g.to_dict() for g in sorted(groups.values(), key=lambda g: g.name)]
        if self.hosts:
            zx["hosts"] = [h.to_dict() for h in self.hosts]

    def _export_extras(self, zx: dict, entities: list):
        triggers = [tr for entity in entities for tr in entity.triggers]
        if triggers:
            zx["triggers"] = [t.to_dict() for t in triggers]
        graphs = [gr for entity in entities for gr in entity.graphs]
        if graphs:
            zx["graphs"] = [g.to_dict() for g in graphs]

    def export_templates(self, version: str = "7.4") -> dict:
        export = {"zabbix_export": {"version": version}}
        zx = export["zabbix_export"]
        self._export_templates(zx)
        self._export_extras(zx, self.templates)
        return export

    def export_hosts(self, version: str = "7.4") -> dict:
        export = {"zabbix_export": {"version": version}}
        zx = export["zabbix_export"]
        self._export_hosts(zx)
        self._export_extras(zx, self.hosts)
        return export

    def to_export(self, version: str = "7.4") -> dict:
        export = {"zabbix_export": {"version": version}}
        zx = export["zabbix_export"]
        self._export_templates(zx)
        self._export_hosts(zx)
        self._export_extras(zx, self.templates + self.hosts)
        return export
