import logging
from contextlib import contextmanager

from ldap3 import Server, Connection, ALL, SUBTREE, NTLM

logger = logging.getLogger()

_cfg = None
_conn = None
_group_cache = {}
_member_cache = {}


def setup_ldap(cfg):
    global _cfg, _conn, _group_cache, _member_cache
    _cfg = cfg
    _group_cache = {}
    _member_cache = {}

    server = Server(cfg.LDAP_SERVER_URL, get_info=ALL, use_ssl=cfg.LDAP_USE_SSL, port=cfg.LDAP_PORT)
    auth_args = {"authentication": NTLM} if cfg.LDAP_IS_NTLM else {}
    _conn = Connection(server, cfg.LDAP_USER, cfg.LDAP_PASSWORD, auto_bind=True, read_only=True, **auth_args)
    logger.info("LDAP connection established (%s)", "NTLM" if cfg.LDAP_IS_NTLM else "standard")


# ─── Internal Helpers ─────────────────────────────────────────────────────────

@contextmanager
def _ensure_bound():
    """Bind if not already bound; unbind afterwards only if we initiated the bind."""
    was_unbound = not _conn.bound
    if was_unbound:
        _conn.bind()
    try:
        yield
    finally:
        if was_unbound:
            _conn.unbind()


def _unwrap(value):
    """LDAP may return a list or scalar; always return scalar or None."""
    if isinstance(value, list):
        return value[0] if value else None
    return value


def _parse_user(attrs, include_object_class=False):
    """Extract {login, name, email} from LDAP attribute dict. Returns None if incomplete."""
    login = _unwrap(attrs.get(_cfg.LDAP_USER_LOGIN_ATTRIBUTE))
    name = _unwrap(attrs.get(_cfg.LDAP_USER_NAME_ATTRIBUTE))
    mail = _unwrap(attrs.get(_cfg.LDAP_USER_MAIL_ATTRIBUTE))
    if not login or not name:
        return None
    user = {"login": login, "name": name, "email": mail or login}
    if include_object_class:
        user["objectClass"] = attrs.get("objectClass")
    return user


def _paged_search(search_base, search_filter, attributes, paged_size=500, generator=False):
    return _conn.extend.standard.paged_search(
        search_base=search_base,
        search_filter=search_filter,
        search_scope=SUBTREE,
        attributes=attributes,
        paged_size=paged_size,
        generator=generator,
    )


# ─── Public API ───────────────────────────────────────────────────────────────

def fetch_single_ldap_user(username):
    """Fetch one user by login attribute. Returns dict or None."""
    logger.info("Fetching user '%s' from LDAP", username)

    login_filter = "(%s=%s)" % (_cfg.LDAP_USER_LOGIN_ATTRIBUTE, username)
    if _cfg.LDAP_USER_SEARCH_FILTER:
        search_filter = "(&%s%s)" % (login_filter, _cfg.LDAP_USER_SEARCH_FILTER)
    else:
        search_filter = login_filter

    with _ensure_bound():
        entries = _paged_search(_cfg.LDAP_USER_SEARCH_BASE, search_filter, [
            _cfg.LDAP_USER_LOGIN_ATTRIBUTE,
            _cfg.LDAP_USER_NAME_ATTRIBUTE,
            _cfg.LDAP_USER_MAIL_ATTRIBUTE,
        ], paged_size=5)

    for entry in entries:
        if "attributes" not in entry:
            continue
        user = _parse_user(entry["attributes"])
        if user:
            return user

    logger.warning("User '%s' not found in LDAP", username)
    return None


def fetch_all_ldap_users():
    """Fetch ALL users from userSearchBase. Returns deduplicated list of dicts."""
    logger.info("Fetching ALL users from LDAP (base: %s)", _cfg.LDAP_USER_SEARCH_BASE)

    search_filter = _cfg.LDAP_USER_SEARCH_FILTER or "(objectClass=user)"

    with _ensure_bound():
        entries = _paged_search(_cfg.LDAP_USER_SEARCH_BASE, search_filter, [
            _cfg.LDAP_USER_LOGIN_ATTRIBUTE,
            _cfg.LDAP_USER_NAME_ATTRIBUTE,
            _cfg.LDAP_USER_MAIL_ATTRIBUTE,
        ])

    seen = {}
    for entry in entries:
        if "attributes" not in entry:
            continue
        user = _parse_user(entry["attributes"])
        if user:
            seen[user["login"]] = user

    logger.info("Found %d users in LDAP", len(seen))
    return list(seen.values())


def get_users_of_group(group_name):
    """Cached wrapper around _fetch_group_members."""
    if group_name not in _group_cache:
        _group_cache[group_name] = _fetch_group_members(group_name)
    return _group_cache[group_name]


def _fetch_group_members(group_name):
    """Fetch all users in an LDAP group. Handles nested groups if configured."""
    logger.debug("Fetching members of LDAP group '%s'", group_name)

    if _cfg.LDAP_GROUP_SEARCH_FILTER:
        search_filter = "(&(cn=%s)%s)" % (group_name, _cfg.LDAP_GROUP_SEARCH_FILTER)
    else:
        search_filter = "(cn=%s)" % group_name

    result = []
    group_found = False

    with _ensure_bound():
        groups = _paged_search(
            _cfg.LDAP_GROUP_SEARCH_BASE, search_filter,
            [_cfg.LDAP_MEMBER_ATTRIBUTE], paged_size=5, generator=True,
        )
        for group in groups:
            group_found = True
            for member_dn in group["attributes"][_cfg.LDAP_MEMBER_ATTRIBUTE]:
                user = _get_member(member_dn)
                if not user:
                    continue
                if "group" in (user.get("objectClass") or []):
                    if _cfg.LDAP_SEARCH_RECURSIVELY:
                        nested = get_users_of_group(user["login"])
                        if nested:
                            result.extend(nested)
                    continue
                result.append(user)

    if not group_found:
        return None

    # Deduplicate and strip objectClass
    return list({u["login"]: {k: v for k, v in u.items() if k != "objectClass"} for u in result}.values())


def _get_member(member_dn):
    """Cached single-member fetch."""
    if member_dn not in _member_cache:
        _member_cache[member_dn] = _fetch_member(member_dn)
    return _member_cache[member_dn]


def _fetch_member(member_dn):
    """Fetch an individual member by DN."""
    logger.debug("Fetching member %s", member_dn)
    search_filter = _cfg.LDAP_USER_SEARCH_FILTER or "(objectClass=*)"

    try:
        with _ensure_bound():
            entries = _paged_search(member_dn, search_filter, [
                _cfg.LDAP_USER_LOGIN_ATTRIBUTE,
                _cfg.LDAP_USER_NAME_ATTRIBUTE,
                _cfg.LDAP_USER_MAIL_ATTRIBUTE,
                "objectClass",
            ], paged_size=5)
    except Exception as e:
        logger.debug("Failed to fetch member %s: %s", member_dn, e)
        return None

    for entry in entries:
        if "attributes" not in entry:
            continue
        return _parse_user(entry["attributes"], include_object_class=True)
    return None
