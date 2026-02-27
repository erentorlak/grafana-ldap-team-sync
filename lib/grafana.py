import logging

from grafana_client import GrafanaApi
from grafana_client.client import GrafanaBadInputError, GrafanaClientError

from .helpers import random_password

logger = logging.getLogger()
logger_mut = logging.getLogger("mutate")

_api = None
_cfg = None


def setup_grafana(cfg):
    global _api, _cfg
    _cfg = cfg
    _api = GrafanaApi(
        auth=cfg.GRAFANA_AUTH,
        host=cfg.GRAFANA_URL,
        protocol=cfg.GRAFANA_PROTOCOL,
        organization_id=cfg.GRAFANA_ORG_ID,
    )


# ─── User Operations ─────────────────────────────────────────────────────────

def login_taken(login):
    try:
        _api.users.find_user(login)
        return True
    except GrafanaClientError:
        return False


def get_id_by_login(login):
    return _api.users.find_user(login)["id"]


def get_all_users():
    users = _api.users.search_users() or []
    return [{"login": u["login"], "name": u["name"], "email": u["email"]} for u in users]


def create_user_with_random_pw(user):
    user_dict = dict(user, password=random_password(), OrgId=1)
    logger_mut.info("Creating user %s (%s)", user_dict["login"], user_dict["name"])
    if not _cfg.DRY_RUN:
        _api.admin.create_user(user_dict)


def update_user(user):
    try:
        uid = get_id_by_login(user["login"])
        info = _api.users.get_user(uid)
        is_ldap = "authLabels" in info and "LDAP" in info.get("authLabels", [])

        if is_ldap:
            logger_mut.info("Updating LDAP user %s (name=%s, mail=%s)", user["login"], user["name"], user["email"])
            payload = {"login": user["login"], "name": user["name"], "email": user["email"]}
        else:
            logger_mut.info("Updating internal user %s (mail=%s)", user["login"], user["email"])
            payload = {"login": user["login"], "email": user["email"]}

        if not _cfg.DRY_RUN:
            _api.users.update_user(uid, payload)
    except (GrafanaClientError, TypeError, KeyError) as e:
        logger.warning("Failed to update user %s: %s", user["login"], e)


# ─── Team Operations ─────────────────────────────────────────────────────────

def get_all_teams():
    return _api.teams.search_teams()


def get_id_of_team(team_name):
    teams = _api.teams.get_team_by_name(team_name)
    return teams[0]["id"] if teams else None


def get_members_of_team(team_name):
    teams = _api.teams.get_team_by_name(team_name)
    if not teams:
        return []
    members = _api.teams.get_team_members(teams[0]["id"]) or []
    return [{"login": m["login"], "name": m["name"], "email": m["email"]} for m in members]


def add_user_to_team(login, team_name):
    try:
        if not _cfg.DRY_RUN:
            _api.teams.add_team_member(get_id_of_team(team_name), get_id_by_login(login))
        logger_mut.info("Adding %s to team %s", login, team_name)
    except GrafanaBadInputError:
        pass


def remove_member_from_team(team_name, login):
    logger_mut.info("Removing %s from team %s", login, team_name)
    if not _cfg.DRY_RUN:
        _api.teams.remove_team_member(get_id_of_team(team_name), get_id_by_login(login))
