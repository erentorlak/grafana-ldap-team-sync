#!/usr/bin/env python3
"""
Grafana LDAP User Sync

Fetches users from LDAP and creates or updates their Grafana accounts.
Does not manage team membership — accounts only.

Usage:
    python3 sync_users_only.py --config config.yml
    python3 sync_users_only.py --config config.yml --user jdoe
    python3 sync_users_only.py --config config.yml --group SalesTeam
    python3 sync_users_only.py --config config.yml --refresh-existing
    python3 sync_users_only.py --config config.yml --dry-run
"""

import argparse
import logging
import sys

from lib.config import config
from lib.helpers import setup_logger
from lib.grafana import setup_grafana, login_taken, create_user_with_random_pw, update_user, get_all_users
from lib.ldap import setup_ldap, fetch_all_ldap_users, fetch_single_ldap_user, get_users_of_group


def fetch_ldap_users(args):
    """Resolve which LDAP users to sync based on CLI arguments."""
    logger = logging.getLogger()

    if args.single_user:
        logger.info("Mode: single user '%s'", args.single_user)
        user = fetch_single_ldap_user(args.single_user)
        if not user:
            logger.error("User '%s' not found in LDAP!", args.single_user)
            return None
        return [user]

    if args.group_name:
        logger.info("Mode: group '%s'", args.group_name)
        users = get_users_of_group(args.group_name)
        if users is None:
            logger.error("Group '%s' not found in LDAP!", args.group_name)
            return None
        return users

    logger.info("Mode: ALL LDAP users")
    return fetch_all_ldap_users()


def refresh_existing_users():
    """
    Looks up every existing Grafana user in LDAP and updates their name/email
    if it has changed. Does NOT create new accounts.
    """
    logger = logging.getLogger()

    grafana_users = get_all_users()
    logger.info("Found %d users in Grafana. Comparing with LDAP...", len(grafana_users))

    updated = skipped = not_in_ldap = errors = 0

    for g_user in grafana_users:
        login = g_user["login"]
        try:
            ldap_user = fetch_single_ldap_user(login)
            if ldap_user is None:
                logger.debug("'%s' not found in LDAP — skipping.", login)
                not_in_ldap += 1
                continue
            if g_user.get("name") != ldap_user.get("name") or g_user.get("email") != ldap_user.get("email"):
                update_user(ldap_user)
                updated += 1
            else:
                skipped += 1
        except Exception as exc:
            logger.warning("Failed to refresh '%s': %s", login, exc)
            errors += 1

    logger.info("Refresh complete: %d updated, %d unchanged, %d not in LDAP, %d errors (of %d)",
                updated, skipped, not_in_ldap, errors, len(grafana_users))


def sync_users(ldap_users):
    logger = logging.getLogger()

    if not ldap_users:
        logger.warning("No users found — nothing to do.")
        return

    grafana_users = {u["login"]: u for u in get_all_users()}
    logger.info("LDAP: %d users, Grafana: %d users", len(ldap_users), len(grafana_users))

    created = updated = skipped = errors = 0

    for ldap_user in ldap_users:
        login = ldap_user["login"]
        try:
            if login not in grafana_users and not login_taken(login):
                create_user_with_random_pw(ldap_user)
                created += 1
            else:
                g = grafana_users.get(login, {})
                if g.get("name") != ldap_user.get("name"):
                    update_user(ldap_user)
                    updated += 1
                else:
                    skipped += 1
        except Exception as exc:
            logger.warning("Failed to sync '%s': %s", login, exc)
            errors += 1

    logger.info("Sync complete: %d created, %d updated, %d unchanged, %d errors (of %d)",
                created, updated, skipped, errors, len(ldap_users))


def main():
    parser = argparse.ArgumentParser(description="Sync LDAP users to Grafana.")
    parser.add_argument("--config", dest="config_path", required=True)
    parser.add_argument("--user", dest="single_user", default=None,
                        help="Sync a single user by LDAP login (e.g. jdoe)")
    parser.add_argument("--group", dest="group_name", default=None,
                        help="Sync users from this LDAP group (e.g. A210)")
    parser.add_argument("--refresh-existing", dest="refresh_existing", action="store_true", default=False,
                        help="Update info of all existing Grafana users from LDAP. Does not create new accounts.")
    parser.add_argument("--dry-run", dest="dry_run", action="store_true", default=False)
    parser.add_argument("--log-level", dest="log_level", default="INFO")
    args = parser.parse_args()

    setup_logger(log_prefix="user_sync", log_level=args.log_level.upper(), dry_run=args.dry_run)
    logger = logging.getLogger()

    if args.dry_run:
        logger.info("!! DRY-RUN MODE — no changes will be applied !!")

    cfg = config(args.config_path)
    cfg.DRY_RUN = args.dry_run

    setup_grafana(cfg)
    setup_ldap(cfg)

    if args.refresh_existing:
        logger.info("Mode: refresh existing Grafana users from LDAP")
        refresh_existing_users()
    else:
        ldap_users = fetch_ldap_users(args)
        if ldap_users is not None:
            sync_users(ldap_users)

    logger.info("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
