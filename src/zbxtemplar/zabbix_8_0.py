"""Zabbix 8.0 module base classes, and the entities and YAML schemas that differ from 7.4."""
from typing import Self

from zbxtemplar import modules
from zbxtemplar.decree import saml
from zbxtemplar.dicts.Decree import Decree as BaseDecree
from zbxtemplar.dicts.Schema import FieldPolicy, field
from zbxtemplar.dicts.Scroll import Scroll as BaseScroll


class SamlProvider(saml.SamlProvider):
    """Zabbix 8.0 SAML userdirectory entry: adds PEM certificates stored in the Zabbix database."""

    idp_certificate: str | None = field(
        description="Identity provider certificate (PEM text).",
        api_key="idp_certificate_hash", api_default="", policy=FieldPolicy.MD5,
    )
    sp_certificate: str | None = field(
        description="Service provider certificate (PEM text). Zabbix requires it when any signing or encryption flag is on.",
        api_key="sp_certificate_hash", api_default="", policy=FieldPolicy.MD5,
    )
    sp_private_key: str | None = field(
        description="Service provider private key (PEM text). Zabbix requires it when any signing or encryption flag is on.",
        api_key="sp_private_key_hash", api_default="", policy=FieldPolicy.MD5,
    )

    def set_certificates(
        self,
        idp_certificate: str,
        sp_certificate: str | None = None,
        sp_private_key: str | None = None,
    ) -> Self:
        """Set SAML certificates as PEM text. Supports env-var placeholder syntax, e.g. ``"${SAML_SP_KEY}"``."""
        self.idp_certificate = idp_certificate
        self.sp_certificate = sp_certificate
        self.sp_private_key = sp_private_key
        return self


class Decree(BaseDecree):
    saml: SamlProvider | None = field(
        str_type="SamlProvider",
        description="SAML userdirectory definition to create or update after user groups.",
    )


class Scroll(BaseScroll):
    decree: Decree | None = field(
        str_type="Decree",
        description="Inline decree data, merged decree data list, or decree YAML path.",
    )


class DecreeModule(modules.DecreeModule):
    saml_class = SamlProvider

    # Repeated only to narrow the return type for IDEs and type checkers.
    def set_saml(
        self,
        idp_entityid: str,
        sp_entityid: str,
        sso_url: str,
        username_attribute: str,
        slo_url: str | None = None,
    ) -> SamlProvider:
        return super().set_saml(idp_entityid, sp_entityid, sso_url, username_attribute, slo_url)  # type: ignore[return-value]
