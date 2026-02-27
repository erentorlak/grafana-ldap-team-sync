import logging
import yaml

logger = logging.getLogger(__name__)


class config:
    def __init__(self, config_path="config.yml"):
        """Load configuration from the given path (defaults to `config.yml`)."""
        try:
            with open(config_path) as f:
                raw = yaml.safe_load(f)["config"]
        except FileNotFoundError:
            logger.error("Config file '%s' not found!", config_path)
            raise
        except Exception as e:
            logger.error("Error reading config '%s': %s", config_path, e)
            raise

        g = raw.get("grafana", {})
        self.GRAFANA_URL = g.get("url", "")
        self.GRAFANA_PROTOCOL = g.get("protocol", "http")
        self.GRAFANA_AUTH = (g.get("user", ""), g.get("password", ""))
        self.GRAFANA_ORG_ID = g.get("org_id")

        ld = raw.get("ldap", {})
        self.LDAP_SERVER_URL = ld.get("url", "")
        self.LDAP_PORT = ld.get("port", 389)
        self.LDAP_USER = ld.get("login", "")
        self.LDAP_PASSWORD = ld.get("password", "")
        self.LDAP_IS_NTLM = ld.get("useNTLM", False)
        self.LDAP_USE_SSL = ld.get("useSSL", False)
        self.LDAP_SEARCH_RECURSIVELY = ld.get("searchRecursively", False)

        self.LDAP_GROUP_SEARCH_BASE = ld.get("groupSearchBase", "")
        self.LDAP_GROUP_SEARCH_FILTER = ld.get("groupSearchFilter", "")
        self.LDAP_MEMBER_ATTRIBUTE = ld.get("memberAttributeName", "member")

        self.LDAP_USER_SEARCH_BASE = ld.get("userSearchBase", "")
        self.LDAP_USER_SEARCH_FILTER = ld.get("userSearchFilter", "")
        self.LDAP_USER_LOGIN_ATTRIBUTE = ld.get("userLoginAttribute", "sAMAccountName")
        self.LDAP_USER_NAME_ATTRIBUTE = ld.get("userNameAttribute", "cn")
        self.LDAP_USER_MAIL_ATTRIBUTE = ld.get("userMailAttribute", "mail")

        self.DRY_RUN = False
