"""Pick the entity and YAML schema classes that match a live Zabbix server."""


def schema_for(entity_cls, api):
    """Return the variant of ``entity_cls`` for the server's version, or ``entity_cls`` itself if it has none."""
    from zbxtemplar import zabbix_8_0  # imported here: it depends on zbxtemplar.modules

    if api.api_version() >= 8.0:
        return getattr(zabbix_8_0, entity_cls.__name__, entity_cls)
    return entity_cls
