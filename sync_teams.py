#!/usr/bin/env python3
"""
Grafana LDAP Team Sync

Finds all Grafana teams ending with _LDAP and syncs their membership
against the corresponding LDAP group (suffix stripped: A210_LDAP → A210):
  - In LDAP but not in team  → add  (creates Grafana account if needed)
  - In team but not in LDAP  → remove

Usage:
    python3 sync_teams.py --config config.yml
    python3 sync_teams.py --config config.yml --team SalesTeam_LDAP
    python3 sync_teams.py --config config.yml --dry-run
"""

import argparse
import logging
import sys

from lib.config import config
from lib.helpers import setup_logger
from lib.grafana import (
    setup_grafana, get_all_teams, get_members_of_team,
    add_user_to_team, remove_member_from_team,
    login_taken, create_user_with_random_pw,
)
from lib.ldap import setup_ldap, get_users_of_group

TEAM_SUFFIX = "_LDAP"


def sync_team(team_name):
    """Sync a single _LDAP team. Returns (added, removed, errors)."""
    logger = logging.getLogger()
    ldap_group = team_name[:-len(TEAM_SUFFIX)]
    logger.info("──── %s → LDAP group: %s ────", team_name, ldap_group)

    ldap_users = get_users_of_group(ldap_group)
    if ldap_users is None:
        logger.warning("  LDAP group '%s' not found — skipping", ldap_group)
        return 0, 0, 0

    ldap_logins = {u["login"]: u for u in ldap_users}
    grafana_logins = {u["login"] for u in get_members_of_team(team_name)}
    logger.info("  LDAP: %d members, Grafana: %d members", len(ldap_logins), len(grafana_logins))

    added = removed = errors = 0

    for login, user in ldap_logins.items():
        if login not in grafana_logins:
            try:
                if not login_taken(login):
                    create_user_with_random_pw(user)
                add_user_to_team(login, team_name)
                added += 1
            except Exception as exc:
                logger.warning("  Failed to add '%s': %s", login, exc)
                errors += 1

    for login in grafana_logins:
        if login not in ldap_logins:
            try:
                remove_member_from_team(team_name, login)
                removed += 1
            except Exception as exc:
                logger.warning("  Failed to remove '%s': %s", login, exc)
                errors += 1

    logger.info("  Result: +%d added, -%d removed, %d errors", added, removed, errors)
    return added, removed, errors


def sync_all_teams(team_filter=None):
    logger = logging.getLogger()

    all_teams = get_all_teams()
    targets = [t for t in all_teams if t["name"].endswith(TEAM_SUFFIX)]

    if team_filter:
        targets = [t for t in targets if t["name"] == team_filter]
        if not targets:
            logger.error("Team '%s' not found in Grafana", team_filter)
            return

    logger.info("Found %d _LDAP team(s) to sync", len(targets))

    total_a = total_r = total_e = 0
    for team in targets:
        a, r, e = sync_team(team["name"])
        total_a += a
        total_r += r
        total_e += e

    logger.info("Team sync complete: %d teams, +%d added, -%d removed, %d errors",
                len(targets), total_a, total_r, total_e)


def main():
    parser = argparse.ArgumentParser(description="Sync Grafana _LDAP teams with LDAP groups.")
    parser.add_argument("--config", dest="config_path", required=True)
    parser.add_argument("--team", dest="team_name", default=None,
                        help="Sync only this team (e.g. A210_LDAP)")
    parser.add_argument("--dry-run", dest="dry_run", action="store_true", default=False)
    parser.add_argument("--log-level", dest="log_level", default="INFO")
    args = parser.parse_args()

    setup_logger(log_prefix="team_sync", log_level=args.log_level.upper(), dry_run=args.dry_run)
    logger = logging.getLogger()

    if args.dry_run:
        logger.info("!! DRY-RUN MODE — no changes will be applied !!")

    cfg = config(args.config_path)
    cfg.DRY_RUN = args.dry_run

    setup_grafana(cfg)
    setup_ldap(cfg)

    sync_all_teams(team_filter=args.team_name)

    logger.info("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
