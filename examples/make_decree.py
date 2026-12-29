from zbxtemplar.modules import DecreeModule
from zbxtemplar.decree import (
    GuiAccess,
    Permission,
    SamlProvisionGroup,
    SamlProvisionMedia,
    Severity,
    Token,
    UsersStatus,
)
from zbxtemplar.catalog.zabbix_7_4 import MediaType, UserRole
from zbxtemplar.zabbix import TriggerPriority
from zbxtemplar.decree.action_conditions import HostGroupCondition, HostCondition, HostTemplateCondition, HostMetadataCondition, SeverityCondition, TriggerCondition
from zbxtemplar.decree.action_operations import SetInventoryModeOperation


class SampleDecree(DecreeModule):
    def compose(self, alert_email: str = "alerts@example.com", admin_slack: str = ""):
        test_host_group = self.context.get_host_group("Templar Hosts")
        test_template = self.context.get_template("Test Template")
        templar_host = self.context.get_host("Templar Host")

        ops_group = self.add_user_group("Templar Users", gui_access=GuiAccess.INTERNAL)
        ops_group.link_host_group("Linux servers", Permission.NONE)
        ops_group.link_host_group("Virtual machines", Permission.READ)
        ops_group.link_template_group(self.context.get_template_group("Templar Templates"), Permission.READ_WRITE)
        ops_group.link_host_group(test_host_group, Permission.READ)

        admin = self.add_user("zbx-admin", role=UserRole.SUPER_ADMIN)
        admin.set_password("${ZBX_ADMIN_PASSWORD}")
        admin.link_group(ops_group)
        admin.add_media(MediaType.EMAIL, alert_email).set_severity(
            [Severity.AVERAGE, Severity.HIGH, Severity.DISASTER]
        )
        admin.add_media(MediaType.SLACK, admin_slack)

        service = self.add_user("zbx-service", role=UserRole.USER)
        service.set_password("${ZBX_SERVICE_PASSWORD}")
        service.link_group(ops_group)
        service.set_token(
            "monitoring-ro",
            store_at=".secrets/monitoring-ro.token",
            expires_at=Token.EXPIRES_NEVER,
            force=True,
        )
        service.add_media(MediaType.SLACK, self.get_macro("TEMPLAR_GLOBAL_MACRO").value).set_state(False)

        duration_macro = self.add_macro("DEFAULT_DURATION_MACRO", "It's a time!")

        test_action = self.add_trigger_action("Test Action")
        test_action.operations.send_message(groups=[ops_group], message="Test message 0", step_duration=0)
        test_action.operations.send_message(groups=[ops_group], message="Test message 120", step_duration=120, media_type=MediaType.SLACK)
        test_action.operations.send_message(groups=[ops_group], users=[service], step_duration="3h", step_from=2, step_to=3)
        test_action.operations.send_message(groups=[ops_group], message="Test message String Macro", step_duration="{$TEST_DURATION}", step_from=5, step_to=5)
        test_action.recovery_operations.send_message(groups=[ops_group], message="Resolved").send_message(users=[service])
        test_action.update_operations.send_message(groups=[ops_group], message="Acknowledged").send_message(users=[service])
        group_condition = HostGroupCondition(test_host_group)
        template_condition = HostTemplateCondition(test_template)
        host_condition = HostCondition(templar_host)
        test_action.set_conditions(group_condition | template_condition | host_condition)
        test_action.set_notify_if_canceled(True)
        test_action.set_pause_symptoms(False)
        test_action.set_operation_step(duration_macro)

        severity_action = self.add_trigger_action("Test Severity")
        severity_action.operations.send_message(groups=[ops_group], message="Severity test")
        severity_action.set_conditions(
            SeverityCondition(TriggerPriority.HIGH) & TriggerCondition(templar_host.get_trigger("Host Simple trigger"))
            & TriggerCondition(test_template.get_trigger("Complex trigger"))
        )

        test_registration = self.add_autoregistration_action("Test Registration")
        test_registration.operations.add_host().add_to_group(test_host_group)
        test_registration.operations.link_template(test_template)
        test_registration.operations.set_inventory_mode(SetInventoryModeOperation.AUTOMATIC)
        test_registration.operations.add_host_tag("env", "test").add_host_tag("autoregistered")
        test_registration.operations.send_message(groups=[ops_group], message="Registered")
        test_registration.set_conditions(HostMetadataCondition("test", HostMetadataCondition.Op.CONTAINS))
        test_registration.set_state(enabled=False)

        saml = self.set_saml(
            idp_entityid="http://www.okta.com/example",
            sp_entityid="zabbix",
            sso_url="https://example.okta.com/sso/saml",
            username_attribute="usrEmail",
        )
        saml.set_security(sign_assertions=True, encrypt_assertions=True)
        disabled_group = self.add_user_group(
            "Templar Disabled",
            gui_access=GuiAccess.DISABLED,
            users_status=UsersStatus.DISABLED,
        )
        saml.set_provisioning(
            group_name="groups",
            disabled_user_group=disabled_group,
            user_username="firstName",
            user_lastname="lastName",
            groups=SamlProvisionGroup("zabbix-admins", UserRole.SUPER_ADMIN, [ops_group]),
            media=SamlProvisionMedia("Email", MediaType.EMAIL, "email"),
        )

        self.set_encryption_defaults(connect_unencrypted=True)
        host_encryption = self.add_host_encryption(
            self.context.get_host("Templar Host"),
            accept_unencrypted=True,
        )
        host_encryption.set_psk(identity="zbxtemplar_psk", psk="${ZBX_ENCRYPTED_PSK}")

        self.set_autoregistration_encryption(accept_unencrypted=False).set_psk(
            identity="zbxtemplar_autoreg", psk="${ZBX_AUTOREG_PSK}",
        )

        # Built-in group, referenced but not declared: inquest must not report its settings.
        api_user = self.add_user("zbx-api", role="User role")
        api_user.link_group("No access to the frontend")
        api_user.add_media(self.context.get_media_type("Test Media Type"), "test-recipient")


if __name__ == "__main__":
    import yaml

    module = SampleDecree()
    print(yaml.safe_dump(module.to_export(), default_flow_style=False, sort_keys=False))
