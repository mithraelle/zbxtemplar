# zbxtemplar Reference

Compact, task-oriented lookup tables for writing zbxtemplar modules — the quick-reference companion to the narrative authoring docs:

- [Authoring Monitoring](../authoring-monitoring.md)
- [Authoring Decree](../authoring-decree.md)
- [Authoring Actions](../authoring-actions.md)

Version-dependent vocabularies (trigger functions, inventory fields, media type and user role names) are imported from a versioned catalog: `zbxtemplar.catalog.zabbix_7_4` or `zbxtemplar.catalog.zabbix_8_0`. The examples here use 7.4; for 8.0, change the import path (see [Versioned Catalog](../architecture.md#versioned-catalog)).

| File | Covers |
|---|---|
| `modules.md` | Understand module structure, CLI flags, `--param`, `--context` |
| `templates_hosts.md` | Create templates, hosts, groups, macros, value maps |
| `items_triggers.md` | Add items and triggers to a template or host |
| `trigger_functions_glossary.md` | Look up trigger function wrappers for the expression builder |
| `graphs.md` | Add classic (template-level) graphs |
| `dashboards.md` | Add dashboards and widgets (ClassicGraph, SimpleGraph, ItemHistory, SVG graph, PatternGraph) |
| `decree.md` | Define user groups, users, media, API tokens |
| `actions.md` | Configure trigger/autoregistration actions, conditions, operations |
| `saml_encryption.md` | Configure SAML provisioning or host PSK/cert encryption |
