import hashlib
from unittest.mock import MagicMock

from zabbix_utils.types import APIVersion

from zbxtemplar.inquest import Diff, SchemaDiff
from zbxtemplar.inquest.Inquest import Inquest

DECREE = """
saml:
  idp_entityid: idp
  sp_entityid: zabbix
  sso_url: https://idp.example/sso
  username_attribute: uid
  idp_certificate: ${TEST_IDP_CERT}
"""


def _md5(text):
    return hashlib.md5(text.encode()).hexdigest()


def _check(tmp_path, **remote):
    api = MagicMock()
    api.api_version.return_value = APIVersion("8.0.1")
    api.role.get.return_value = api.mediatype.get.return_value = api.usergroup.get.return_value = []
    api.authentication.get.return_value = {"saml_case_sensitive": "1"}
    api.userdirectory.get.return_value = [{
        "idp_entityid": "idp", "sp_entityid": "zabbix", "sso_url": "https://idp.example/sso",
        "username_attribute": "uid", "slo_url": "", "nameid_format": "",
        "group_name": "", "user_username": "", "user_lastname": "",
        "idp_certificate_hash": _md5("PEM"), "sp_certificate_hash": "", "sp_private_key_hash": "",
        **remote,
    }]
    path = tmp_path / "decree.yml"
    path.write_text(DECREE)
    return Inquest([str(path)], api).check(SchemaDiff(), api)


def test_matching_certificate(tmp_path, monkeypatch):
    monkeypatch.setenv("TEST_IDP_CERT", "PEM")
    assert _check(tmp_path) == []


def test_changed_certificate(tmp_path, monkeypatch):
    monkeypatch.setenv("TEST_IDP_CERT", "PEM")
    assert _check(tmp_path, idp_certificate_hash=_md5("OTHER")) == [
        Diff("saml.idp_certificate", _md5("PEM"), _md5("OTHER"))
    ]


def test_certificate_skipped_when_variable_not_set(tmp_path, monkeypatch):
    monkeypatch.delenv("TEST_IDP_CERT", raising=False)
    assert _check(tmp_path, idp_certificate_hash=_md5("OTHER")) == []


def test_undeclared_certificate_on_server(tmp_path, monkeypatch):
    monkeypatch.setenv("TEST_IDP_CERT", "PEM")
    assert _check(tmp_path, sp_certificate_hash=_md5("SP")) == [
        Diff("saml.sp_certificate", None, _md5("SP"))
    ]
