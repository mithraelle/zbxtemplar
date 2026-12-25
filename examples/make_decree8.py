from zbxtemplar.decree import GuiAccess, SamlProvisionGroup, UsersStatus
from zbxtemplar.zabbix_8_0 import DecreeModule


class SampleDecree8(DecreeModule):
    def compose(self):
        ops_group = self.add_user_group("Templar Users", gui_access=GuiAccess.INTERNAL)
        disabled_group = self.add_user_group(
            "Templar Disabled",
            gui_access=GuiAccess.DISABLED,
            users_status=UsersStatus.DISABLED,
        )

        saml = self.set_saml(
            idp_entityid="http://www.okta.com/example",
            sp_entityid="zabbix",
            sso_url="https://example.okta.com/sso/saml",
            username_attribute="usrEmail",
        )
        saml.set_security(sign_assertions=True, encrypt_assertions=True)
        saml.set_certificates(
            idp_certificate="${SAML_IDP_CERT}",
            sp_certificate="${SAML_SP_CERT}",
            sp_private_key="${SAML_SP_KEY}",
        )
        saml.set_provisioning(
            group_name="groups",
            disabled_user_group=disabled_group,
            groups=SamlProvisionGroup("zabbix-admins", "Super admin role", [ops_group]),
        )
