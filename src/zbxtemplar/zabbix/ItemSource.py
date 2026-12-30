from __future__ import annotations

from copy import deepcopy
from enum import StrEnum
from typing import Self, TYPE_CHECKING

from zbxtemplar.zabbix.ZbxEntity import YesNo
from zbxtemplar.zabbix.trigger_expression import TriggerExpr

if TYPE_CHECKING:
    from zbxtemplar.zabbix.Item import Item
    from zbxtemplar.zabbix.macro import Macro


class ItemType(StrEnum):
    """Item collection method (how Zabbix gathers the value)."""

    ZABBIX_PASSIVE = "ZABBIX_PASSIVE"
    TRAP = "TRAP"
    SIMPLE = "SIMPLE"
    INTERNAL = "INTERNAL"
    ZABBIX_ACTIVE = "ZABBIX_ACTIVE"
    EXTERNAL = "EXTERNAL"
    ODBC = "ODBC"
    IPMI = "IPMI"
    SSH = "SSH"
    TELNET = "TELNET"
    CALCULATED = "CALCULATED"
    JMX = "JMX"
    SNMP_TRAP = "SNMP_TRAP"
    DEPENDENT = "DEPENDENT"
    HTTP_AGENT = "HTTP_AGENT"
    SNMP_AGENT = "SNMP_AGENT"
    ITEM_TYPE_SCRIPT = "SCRIPT"
    ITEM_TYPE_BROWSER = "BROWSER"
    TELEMETRY_QUERY = "TELEMETRY_QUERY"  # Zabbix 8.0+


class ItemSource:
    type: ItemType

    def __init__(self):
        self._fields: dict = {}

    def _set(self, **fields) -> Self:
        for name, value in fields.items():
            if value is None:
                raise ValueError(f"{self.type} {name} is None")
            self._fields[name] = str(value)
        return self

    def _set_required(self, **fields) -> Self:
        for name, value in fields.items():
            if str(value) == "":
                raise ValueError(f"{self.type} {name} is empty")
        return self._set(**fields)

    def _add_pair(self, field: str, name: str, value: str | Macro) -> Self:
        if value is None:
            raise ValueError(f"{self.type} {field} '{name}' is None")
        pair = {"name": name}
        if str(value):  # an export leaves an empty value out
            pair["value"] = str(value)
        self._fields.setdefault(field, []).append(pair)
        return self

    def to_dict(self, host: str) -> dict:
        """Export fields of an item owned by ``host``."""
        return deepcopy(self._fields)


class SnmpAgent(ItemSource):
    """Poll a value over SNMP. The host needs an SNMP interface."""

    type = ItemType.SNMP_AGENT

    def __init__(self, oid: str | Macro):
        """
        Args:
            oid: SNMP OID, e.g. ``"1.3.6.1.2.1.1.3.0"``, ``"get[...]"`` or ``"walk[...]"``.
        """
        super().__init__()
        self._set_required(snmp_oid=oid)


class Dependent(ItemSource):
    """Take the value from another item of the same template or host."""

    type = ItemType.DEPENDENT

    def __init__(self, master: Item):
        """
        Args:
            master: Item that collects the value.
        """
        super().__init__()
        self.master = master
        self._fields["master_item"] = {"key": master.key}


class Calculated(ItemSource):
    """Calculate the value from other items."""

    type = ItemType.CALCULATED

    def __init__(self, formula: TriggerExpr | str):
        """
        Args:
            formula: Expression built from ``functions``, or a string that is written as is.
        """
        super().__init__()
        if formula is None or isinstance(formula, str) and not formula:
            raise ValueError("Calculated item formula is empty")
        self._formula = formula

    def to_dict(self, host: str) -> dict:
        formula = str(self._formula)
        if isinstance(self._formula, TriggerExpr):
            # Zabbix does not replace the template name when it links the template to a host.
            for item in self._formula.items():
                if item._host == host:
                    formula = formula.replace(f"/{host}/{item.key}", f"//{item.key}")
        return {"params": formula}


class HttpMethod(StrEnum):
    """HTTP request method."""

    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    HEAD = "HEAD"


class HttpBodyType(StrEnum):
    """Type of the HTTP request body."""

    RAW = "RAW"
    JSON = "JSON"
    XML = "XML"


class HttpAuthType(StrEnum):
    """HTTP authentication type."""

    BASIC = "BASIC"
    NTLM = "NTLM"
    KERBEROS = "KERBEROS"
    DIGEST = "DIGEST"


class HttpRetrieveMode(StrEnum):
    """Part of the HTTP response to store."""

    BODY = "BODY"
    HEADERS = "HEADERS"
    BOTH = "BOTH"


class HttpAgent(ItemSource):
    """Poll a value over HTTP. Settings that are not set keep their Zabbix defaults."""

    type = ItemType.HTTP_AGENT

    def __init__(self, url: str | Macro):
        """
        Args:
            url: Request URL, e.g. ``"{$APP_URL}/status"``.
        """
        super().__init__()
        self._set_required(url=url)

    def set_method(self, method: HttpMethod) -> Self:
        """Set the request method. Zabbix defaults to GET."""
        return self._set(request_method=method)

    def add_query_field(self, name: str, value: str | Macro = "") -> Self:
        """Add a URL query parameter."""
        return self._add_pair("query_fields", name, value)

    def add_header(self, name: str, value: str | Macro) -> Self:
        """Add a request header."""
        if value is None:
            raise ValueError(f"{self.type} header '{name}' is None")
        self._fields.setdefault("headers", []).append({"name": name, "value": str(value)})
        return self

    def set_body(self, body: str | Macro, type: HttpBodyType = HttpBodyType.RAW) -> Self:
        """Set the request body. Does not change the request method."""
        return self._set(posts=body, post_type=type)

    def set_auth(self, type: HttpAuthType, username: str | Macro, password: str | Macro) -> Self:
        """Authenticate the request."""
        return self._set(authtype=type, username=username, password=password)

    def set_status_codes(self, codes: str | Macro) -> Self:
        """Set the accepted status codes, e.g. ``"200,201,300-399"``. ``""`` accepts any; Zabbix defaults to 200."""
        return self._set(status_codes=codes)

    def set_follow_redirects(self, enabled: bool = True) -> Self:
        """Follow redirects or not. Zabbix follows them by default."""
        return self._set(follow_redirects=YesNo.YES if enabled else YesNo.NO)

    def set_retrieve_mode(self, mode: HttpRetrieveMode) -> Self:
        """Set which part of the response to store. Zabbix defaults to the body."""
        return self._set(retrieve_mode=mode)

    def set_convert_to_json(self, enabled: bool = True) -> Self:
        """Store the response as JSON with headers and body. Off by default."""
        return self._set(output_format="JSON" if enabled else "RAW")

    def set_proxy(self, proxy: str | Macro) -> Self:
        """Set the HTTP proxy, e.g. ``"http://proxy.example.com:3128"``."""
        return self._set(http_proxy=proxy)

    def set_verify(self, peer: bool = True, host: bool = True) -> Self:
        """Check the server certificate and the host name in it. Zabbix checks neither by default."""
        return self._set(verify_peer=YesNo.YES if peer else YesNo.NO,
                         verify_host=YesNo.YES if host else YesNo.NO)

    def set_client_cert(self, cert_file: str | Macro) -> Self:
        """Authenticate with a client certificate: a file name on the Zabbix server or proxy."""
        return self._set(ssl_cert_file=cert_file)

    def set_client_key(self, key_file: str | Macro) -> Self:
        """Set the private key file, if the certificate file does not hold the key."""
        return self._set(ssl_key_file=key_file)

    def set_client_key_password(self, password: str | Macro) -> Self:
        """Set the password of the private key."""
        return self._set(ssl_key_password=password)


class Odbc(ItemSource):
    """Run an SQL query over ODBC. The data source name goes into the item key."""

    type = ItemType.ODBC

    def __init__(self, query: str | Macro):
        """
        Args:
            query: SQL query.
        """
        super().__init__()
        self._set_required(params=query)

    def set_auth(self, username: str | Macro, password: str | Macro) -> Self:
        """Set the database user, if ``odbc.ini`` does not."""
        return self._set(username=username, password=password)


class Telnet(ItemSource):
    """Run commands over Telnet."""

    type = ItemType.TELNET

    def __init__(self, script: str | Macro, username: str | Macro):
        """
        Args:
            script: Commands to run.
            username: Login name.
        """
        super().__init__()
        self._set_required(params=script, username=username)

    def set_password(self, password: str | Macro) -> Self:
        """Set the login password."""
        return self._set(password=password)


class Ssh(Telnet):
    """Run commands over SSH. Logs in with a password unless ``set_key()`` is called."""

    type = ItemType.SSH

    def set_key(self, public_file: str | Macro, private_file: str | Macro) -> Self:
        """Log in with a key: file names on the Zabbix server or proxy. The password is then the key passphrase."""
        self._set_required(publickey=public_file, privatekey=private_file)
        return self._set(authtype="PUBLIC_KEY")


class Script(ItemSource):
    """Run JavaScript on the Zabbix server or proxy."""

    type = ItemType.ITEM_TYPE_SCRIPT

    def __init__(self, script: str):
        """
        Args:
            script: JavaScript code.
        """
        super().__init__()
        self._set_required(params=script)

    def add_parameter(self, name: str, value: str | Macro = "") -> Self:
        """Add a parameter that the script reads from ``value``."""
        self._add_pair("parameters", name, value)
        self._fields["parameters"].sort(key=lambda p: p["name"])  # as in an export
        return self


class Browser(Script):
    """Run JavaScript that controls a web browser."""

    type = ItemType.ITEM_TYPE_BROWSER


class Jmx(ItemSource):
    """Poll a Java application over JMX. The host needs a JMX interface."""

    type = ItemType.JMX

    def __init__(self, endpoint: str | Macro = "service:jmx:rmi:///jndi/rmi://{HOST.CONN}:{HOST.PORT}/jmxrmi"):
        """
        Args:
            endpoint: JMX endpoint; defaults to the standard one.
        """
        super().__init__()
        self._set_required(jmx_endpoint=endpoint)

    def set_auth(self, username: str | Macro, password: str | Macro) -> Self:
        """Set the JMX user."""
        return self._set(username=username, password=password)


class Ipmi(ItemSource):
    """Poll an IPMI sensor. The host needs an IPMI interface."""

    type = ItemType.IPMI

    def __init__(self, sensor: str | Macro):
        """
        Args:
            sensor: Sensor ID or name, e.g. ``"FAN MOD 1A RPM"``.
        """
        super().__init__()
        self._set_required(ipmi_sensor=sensor)
