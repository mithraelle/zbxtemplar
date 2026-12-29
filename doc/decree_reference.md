# Decree Configuration Reference

> This document is automatically generated from the Python source code.
> Any edits or new parameters should be added directly to the `_SCHEMA` definitions in Python.

---

## Scroll
Ordered deployment scroll: bootstrap, global macros, imports, decree, and tokens.

* `set_super_admin` (Optional, *SuperAdmin*): Super admin update — password and/or username. Requires current_password when changing password.
* `set_macro` (Optional, *list[Macro]*): Global macro definition, list of definitions, or path to a macro YAML file.
* `apply` (Optional, *str | list[str]*): Zabbix-native YAML file path or paths to import.
* `decree` (Optional, *Decree*): Inline decree data, merged decree data list, or decree YAML path.
* `set_token` (Optional, *list[UserToken]*): API tokens to issue for existing users. Runs after decree.

## SuperAdmin
Super admin credentials update for the authenticated user.

* `username` (Optional, *str*): New login name for the super admin.
* `password` (Optional, *str*): New password.
* `current_password` (Optional, *str*): Current password (required when changing password).

## Macro
Macro(name: str, value: str, description: str | None = None, type: zbxtemplar.zabbix.macro.MacroType = <MacroType.TEXT: 'TEXT'>)

* `name` (**Required**, *str*): Macro name without {$...} braces.
* `value` (**Required**, *str*): Macro value.
* `description` (Optional, *str*): Optional macro description.
* `type` (Optional, *MacroType*): Macro type: TEXT, SECRET_TEXT, SECRET, or VAULT.

## Decree
Decree YAML contents: user groups, SAML, users, actions, and host encryption.

* `user_group` (Optional, *list[UserGroup]*): User group definitions to create or update before users.
* `saml` (Optional, *SamlProvider*): SAML userdirectory definition to create or update after user groups.
* `add_user` (Optional, *list[User]*): User definitions to create or update.
* `actions` (Optional, *list[dict]*): Zabbix action definitions to create or update.
* `encryption` (Optional, *EncryptionDecree | list[EncryptionDecree]*): Encryption settings with host_defaults, hosts, and autoregistration entries.

## UserGroup
Zabbix user group and permission mapping managed by decree YAML.

* `name` (**Required**, *str*): Zabbix user group name.
* `gui_access` (Optional, *GuiAccess*): GUI access mode: DEFAULT, INTERNAL, LDAP, or DISABLED.
* `users_status` (Optional, *UsersStatus*): Member users status: ENABLED or DISABLED.
* `host_groups` (Optional, *list[PermissionGroup]*): Host group permission entries with name and permission.
* `template_groups` (Optional, *list[PermissionGroup]*): Template group permission entries with name and permission.

## SamlProvider
Zabbix SAML userdirectory entry managed by decree YAML.

* `idp_entityid` (**Required**, *str*): Identity provider entity ID.
* `sp_entityid` (**Required**, *str*): Zabbix service provider entity ID.
* `sso_url` (**Required**, *str*): Identity provider SSO URL.
* `slo_url` (Optional, *str*): Identity provider SLO URL.
* `username_attribute` (**Required**, *str*): SAML attribute to use as the Zabbix username.
* `nameid_format` (Optional, *str*): SAML NameID format URI.
* `encrypt_nameid` (Optional, *YES or NO*): Encrypt SAML NameID flag.
* `encrypt_assertions` (Optional, *YES or NO*): Encrypt SAML assertions flag.
* `sign_messages` (Optional, *YES or NO*): Sign SAML messages flag.
* `sign_assertions` (Optional, *YES or NO*): Sign SAML assertions flag.
* `sign_authn_requests` (Optional, *YES or NO*): Sign SAML authn requests flag.
* `sign_logout_requests` (Optional, *YES or NO*): Sign SAML logout requests flag.
* `sign_logout_responses` (Optional, *YES or NO*): Sign SAML logout responses flag.
* `provision_status` (Optional, *ProvisionStatus*): JIT provisioning status: DISABLED or ENABLED.
* `group_name` (Optional, *str*): SAML attribute carrying group membership.
* `user_username` (Optional, *str*): SAML attribute to use as the user's first name.
* `user_lastname` (Optional, *str*): SAML attribute to use as the user's last name.
* `disabled_user_group` (Optional, *UserGroup*): Zabbix user group to place deprovisioned SAML users into. For a real lockout, configure this group with users_status=DISABLED (gui_access=DISABLED alone blocks frontend login but not API token access).
* `provision_groups` (Optional, *list[SamlProvisionGroup]*): SAML group to Zabbix role/user group mappings.
* `provision_media` (Optional, *list[SamlProvisionMedia]*): SAML attribute to Zabbix media mappings.
* `scim_status` (Optional, *ScimStatus*): SCIM provisioning status: DISABLED or ENABLED.
* `saml_case_sensitive` (Optional, *YES or NO*): SAML case-sensitive login flag applied via authentication.update.

Zabbix 8.0 and later:

* `idp_certificate` (Optional, *str*): Identity provider certificate (PEM text).
* `sp_certificate` (Optional, *str*): Service provider certificate (PEM text). Zabbix requires it when any signing or encryption flag is on.
* `sp_private_key` (Optional, *str*): Service provider private key (PEM text). Zabbix requires it when any signing or encryption flag is on.

## SamlProvisionGroup
SAML JIT provisioning group mapping managed by decree YAML.

* `name` (**Required**, *str*): SAML group attribute value to match.
* `role` (**Required**, *str*): Zabbix role name to resolve via role.get.
* `user_groups` (Optional, *list[UserGroup]*): Zabbix user groups to attach to provisioned users.

## SamlProvisionMedia
SAML JIT provisioning media mapping managed by decree YAML.

* `name` (**Required**, *str*): SAML provision media mapping name.
* `attribute` (**Required**, *str*): SAML attribute to copy into sendto at provisioning time.
* `type` (**Required**, *str*): Zabbix media type name.
* `active` (Optional, *ENABLED or DISABLED*): Whether the media is enabled.
* `severity` (Optional, *list[Severity]*): Enabled trigger severities.
* `period` (Optional, *str*): Zabbix media active time period, for example 1-7,00:00-24:00.

## User
Zabbix user account managed by decree YAML.

* `username` (**Required**, *str*): Zabbix username.
* `role` (**Required**, *str*): Zabbix role name assigned to the user.
* `password` (Optional, *str*): Password to set when creating or updating the user.
* `groups` (Optional, *list[str]*): User group names to attach to the user.
* `medias` (Optional, *list[UserMedia]*): Media definitions for the user.
* `token` (Optional, *Token*): API token provisioning configuration for the user.
* `force_token` (Optional, *bool*): Update and re-generate an existing token with the same name.

## UserMedia
Notification media configuration for a managed user.

* `type` (**Required**, *str*): Zabbix media type name.
* `sendto` (**Required**, *str*): Recipient address or target for the media type.
* `active` (Optional, *ENABLED or DISABLED*): Whether the media is enabled.
* `severity` (Optional, *list[Severity]*): Enabled trigger severities.
* `period` (Optional, *str*): Zabbix media active time period, for example 1-7,00:00-24:00.

## Token
API token provisioning settings for a managed user.

* `name` (**Required**, *str*): API token name.
* `store_at` (**Required**, *str | STDOUT*): Output sink for the generated token secret: a file path or STDOUT.
* `expires_at` (Optional, *int | NEVER*): Token expiration as a future Unix timestamp, or NEVER for a non-expiring token.

## EncryptionDecree
Encryption block: shared host_defaults, per-host entries, and autoregistration.

* `host_defaults` (Optional, *Encryption*): Default encryption settings merged into each host entry.
* `hosts` (Optional, *list[HostEncryption]*): Per-host encryption settings to apply. Required unless autoregistration is set.
* `autoregistration` (Optional, *AutoregistrationEncryption*): Server-wide encryption settings for active agent autoregistration.

## Encryption
Zabbix host-communication encryption settings: modes plus PSK/CERT credentials.

* `connect` (Optional, *str*): Comma-separated encryption modes used for outbound connections: UNENCRYPTED, PSK, or CERT.
* `accept` (Optional, *str*): Comma-separated encryption modes accepted by the host: UNENCRYPTED, PSK, or CERT.
* `psk_identity` (Optional, *str*): PSK identity required when PSK mode is enabled.
* `psk` (Optional, *str*): PSK secret required when PSK mode is enabled.
* `issuer` (Optional, *str*): TLS certificate issuer required with subject when CERT mode is enabled.
* `subject` (Optional, *str*): TLS certificate subject required with issuer when CERT mode is enabled.

## HostEncryption
Host-level encryption settings applied through the Zabbix API.

* `connect` (Optional, *str*): Comma-separated encryption modes used for outbound connections: UNENCRYPTED, PSK, or CERT.
* `accept` (Optional, *str*): Comma-separated encryption modes accepted by the host: UNENCRYPTED, PSK, or CERT.
* `psk_identity` (Optional, *str*): PSK identity required when PSK mode is enabled.
* `psk` (Optional, *str*): PSK secret required when PSK mode is enabled.
* `issuer` (Optional, *str*): TLS certificate issuer required with subject when CERT mode is enabled.
* `subject` (Optional, *str*): TLS certificate subject required with issuer when CERT mode is enabled.
* `host` (**Required**, *str*): Zabbix host technical name to update.

## AutoregistrationEncryption
Server-wide encryption settings for active agent autoregistration.

* `accept` (**Required**, *str*): Comma-separated encryption modes accepted for autoregistration: UNENCRYPTED or PSK.
* `psk_identity` (Optional, *str*): PSK identity required when PSK mode is enabled.
* `psk` (Optional, *str*): PSK secret required when PSK mode is enabled, at least 32 hex digits.

## PermissionGroup
Host or template group permission entry on a UserGroup.

* `name` (**Required**, *str*): Host or template group name.
* `permission` (**Required**, *Permission*): Permission level: NONE, READ, or READ_WRITE.

## UserToken
API token for an existing Zabbix user. The user itself is not created or changed.

* `username` (**Required**, *str*): Existing Zabbix username that owns the token.
* `token` (**Required**, *Token*): API token provisioning configuration.
* `force_token` (Optional, *bool*): Update and re-generate an existing token with the same name.
