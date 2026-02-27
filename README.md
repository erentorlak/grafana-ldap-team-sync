# Grafana LDAP Sync Manager

A Python-based tool that synchronizes LDAP users and team memberships into Grafana.
It works with **Active Directory** and other LDAP-compatible directories.

## How it works

- Grafana teams whose names end with `_LDAP` are automatically discovered and synced with their corresponding LDAP group (e.g. `SalesTeam_LDAP` ↔ LDAP group `SalesTeam`).
- Individual users or entire LDAP groups can be added to Grafana on demand.
- A **dry-run mode** lets you preview every change before applying it.

---

## Quick Start

### 1. Install dependencies

```bash
pip3 install -r requirements.txt
```

### 2. Configure

```bash
cp config.yml.example config.yml
```

Edit `config.yml` with your Grafana URL, admin credentials, and LDAP connection details.

### 3. Run the interactive menu

```bash
./sync_help_interface.sh
```

---

## Interactive Menu

```
Main Menu
├── 1) User Sync
│   ├── Show what syncing a group would do    (dry-run)
│   ├── Show what adding a single user would do (dry-run)
│   ├── Sync a group
│   └── Add a single user
│
├── 2) Team Sync
│   ├── Show what syncing all _LDAP teams would do  (dry-run)
│   ├── Show what syncing a specific team would do  (dry-run)
│   ├── Sync all _LDAP teams
│   └── Sync a specific team
│
├── 3) Full Sync
│   ├── Preview full sync  (dry-run)
│   └── Run full sync      (refresh user info + sync all team memberships)
│
└── 4) System Info
    ├── Grafana / LDAP connection details
    ├── Grafana reachability test
    ├── User count
    └── List of _LDAP teams
```

---

## Command-line Usage

All scripts can also be called directly without the interactive menu.

### User Sync

```bash
# Add users from an LDAP group
python3 sync_users.py --config config.yml --group SalesTeam

# Add a single user by LDAP login
python3 sync_users.py --config config.yml --user jdoe

# Refresh name/email for all existing Grafana users (no new accounts created)
python3 sync_users.py --config config.yml --refresh-existing

# Dry-run any of the above
python3 sync_users.py --config config.yml --group SalesTeam --dry-run
python3 sync_users.py --config config.yml --user jdoe --dry-run
python3 sync_users.py --config config.yml --refresh-existing --dry-run
```

### Team Sync

```bash
# Sync all _LDAP teams
python3 sync_teams.py --config config.yml

# Sync a specific team
python3 sync_teams.py --config config.yml --team SalesTeam_LDAP

# Dry-run
python3 sync_teams.py --config config.yml --dry-run
python3 sync_teams.py --config config.yml --team SalesTeam_LDAP --dry-run
```

---

## Team Sync Logic

The team sync works entirely from Grafana's side — no CSV mapping needed.

1. Grafana teams ending with `_LDAP` are discovered automatically.
2. The suffix is stripped to derive the LDAP group name (`SalesTeam_LDAP` → `SalesTeam`).
3. Membership is reconciled:
   - User in LDAP group but **not** in Grafana team → **added** (Grafana account created if needed)
   - User in Grafana team but **not** in LDAP group → **removed**

To have a team managed by this tool, simply create a Grafana team whose name ends with `_LDAP`.

---

## Full Sync

Full Sync combines two steps:

| Step | What it does |
|------|-------------|
| 1. Refresh user info | Looks up every existing Grafana user in LDAP and updates their name/email if changed. Does **not** create new accounts. |
| 2. Sync team memberships | Adds/removes members for all `_LDAP` teams based on their LDAP groups. |

---

## Configuration Reference

See [`config.yml.example`](config.yml.example) for a fully annotated configuration file.

| Key | Description |
|-----|-------------|
| `grafana.url` | Grafana host (no protocol prefix) |
| `grafana.protocol` | `http` or `https` |
| `grafana.user` | Grafana admin username |
| `grafana.password` | Grafana admin password |
| `ldap.url` | LDAP server hostname or IP |
| `ldap.port` | LDAP port (usually 389 or 636) |
| `ldap.login` | Service account DN used to bind |
| `ldap.password` | Service account password |
| `ldap.userSearchBase` | Base DN for user lookups |
| `ldap.groupSearchBase` | Base DN for group lookups |
| `ldap.userLoginAttribute` | Attribute mapped to Grafana login (e.g. `sAMAccountName`) |
| `ldap.userNameAttribute` | Attribute mapped to Grafana display name (e.g. `cn`) |
| `ldap.userMailAttribute` | Attribute mapped to Grafana email (e.g. `mail`) |

---

## Project Structure

```
├── sync_help_interface.sh   ← Interactive menu (entry point)
├── sync_users.py            ← User sync engine
├── sync_teams.py            ← Team sync engine
├── config.yml.example       ← Configuration template
├── requirements.txt         ← Python dependencies
└── lib/
    ├── config.py            ← Config loader
    ├── grafana.py           ← Grafana API wrapper
    ├── ldap.py              ← LDAP query layer
    └── helpers.py           ← Shared utilities (logging, password gen)
```

---

## Requirements

- Python 3.8+
- Grafana 9+ with an admin account
- LDAP / Active Directory accessible from the machine running this tool

```
requests~=2.32.3
grafana_client~=4.2.0
ldap3~=2.9.1
PyYAML~=6.0.2
```

Credits to : https://github.com/NovatecConsulting/grafana-ldap-sync-script
