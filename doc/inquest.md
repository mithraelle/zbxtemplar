# Inquest Guide

## Purpose

`zbxtemplar-inquest` compares your declared Zabbix configuration (decree YAML, scrolls, or Zabbix exports) against the live state on a Zabbix server and prints what differs.

It is read-only — no changes are made to Zabbix.

## Installation

`zbxtemplar-inquest` ships with the base install:

```bash
pip install zbxtemplar
```

## Authentication

Same connection inputs as `zbxtemplar-exec`:

- `--url` or `ZABBIX_URL`
- `--token` or `ZABBIX_TOKEN`
- `--user` or `ZABBIX_USER`
- `--password` or `ZABBIX_PASSWORD`

Use `--token` for automation, or `--user` + `--password` for bootstrap.

```bash
zbxtemplar-inquest --url https://zabbix.example.com --token "$ZABBIX_TOKEN" \
  schema decree.yml
```

## Usage

```bash
zbxtemplar-inquest [--url URL] [--token TOKEN] [--user USER] [--password PASSWORD] \
                   {raw,schema} file [file ...]
```

`files` accept any of decree, scroll, or `zabbix_export` YAML — the format is auto-detected.

## Comparison Modes

### `raw`

Reports every field-level difference between the declared YAML and the live API response.

```bash
zbxtemplar-inquest --token "$ZABBIX_TOKEN" raw decree.yml
```

### `schema`

Same comparison, but quietly skips fields that the YAML doesn't set and that Zabbix has filled in with its documented default. Use this mode to focus on real drift; use `raw` when you want to see absolutely everything.

A field the YAML doesn't set is still reported when its live value differs from the Zabbix default. For user groups, applying again does not clear such a difference, because `zbxtemplar-exec` leaves undeclared fields unchanged. Declare the field, either with the live value to accept it or with the value you want.

```bash
zbxtemplar-inquest --token "$ZABBIX_TOKEN" schema decree.yml
```

## What Is Compared

`zbxtemplar-inquest` compares the configuration that `zbxtemplar-exec` applies:

- user groups
- users
- actions
- host encryption
- autoregistration encryption
- SAML directory
- templates

For a user group, the comparison covers `gui_access`, `users_status`, and host
and template group permissions. Debug mode, MFA, the user directory, and tag
filters are not compared.

A user group that is only named by a user, or a template that is only linked to
a host, is checked for existence. Its settings are not compared.

For autoregistration encryption, only the accepted modes are compared. Zabbix
does not return the PSK identity or the PSK, so a wrong key is not reported.

For a template, the comparison covers its groups, macros, tags, items, and
triggers, including the fields you set as plain attributes, such as
`preprocessing` or `snmp_oid`. In `schema` mode, such a field is compared only
if you declare it; `raw` also reports the ones that are set only in Zabbix.

Dashboards, graphs, and value map definitions are not compared, and neither are the
templates a template links to. Declaring any of them is not reported as drift.

Hosts and media types are not compared.

## Output

### Human-readable (default)

A tree grouped by entity, colorized when stdout is a terminal:

```
Checking declared state against zabbix.example.com (schema)
  3 diffs across 2 entities

  DIFF   user_group       Operations
      ~ gui_access:
        local:  "INTERNAL"
        remote: "DEFAULT"
  MISS   action           Notify on disk full
  MISS   user_group       Sales
```

Status tags:

| Tag     | Meaning                                         |
| ------- | ----------------------------------------------- |
| `OK`    | Entity matches, or exists if it is only referenced |
| `DIFF`  | Entity exists on both sides; some fields differ |
| `MISS`  | Declared locally, not found on remote           |
| `EXTRA` | Present on remote, not declared locally         |

Field markers inside a `DIFF` block:

| Marker  | Meaning                                |
| ------- | -------------------------------------- |
| `+ key` | Field only on remote                   |
| `- key` | Field only on local                    |
| `~ key` | Field present on both, value differs   |

### JSON Lines

Pass `--json` to get one JSON object per diff, suitable for CI pipelines or log aggregation:

```bash
zbxtemplar-inquest --token "$ZABBIX_TOKEN" schema decree.yml --json
```

```json
{"path": "user_group.Operations.gui_access", "local": "INTERNAL", "remote": "DEFAULT"}
```

`path` identifies the entity and field. `local` is `null` when the item exists only on the remote; `remote` is `null` when it exists only locally. Errors are emitted as `{"event": "error", "message": "..."}`.

## Exit Codes

| Code  | Meaning                                                  |
| ----- | -------------------------------------------------------- |
| `0`   | No differences found                                     |
| `1`   | Differences found, or no comparison mode given           |
| `2`   | Error (auth failure, connection error, invalid YAML, …)  |
| `130` | Interrupted by the user                                  |

These map cleanly to CI: treat non-zero as "needs review".

## Typical Use

`zbxtemplar-inquest` reports drift between the declared YAML and an already-deployed Zabbix server. Common uses:

- after an apply, to confirm the live state matches the declaration;
- as a periodic drift check in CI, to catch out-of-band changes made through the Zabbix UI;
- when investigating an incident, to quickly see how the live configuration differs from what is in git.

It is not a dry-run of `zbxtemplar-exec apply`. The diff describes the current gap between declaration and live state, not the exact set of operations a future apply would perform.