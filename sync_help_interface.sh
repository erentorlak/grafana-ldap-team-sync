#!/bin/bash
# ═══════════════════════════════════════════════════════════════════
#  Grafana LDAP Sync Manager — Interactive Menu
# ═══════════════════════════════════════════════════════════════════

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_FILE="${CONFIG_FILE:-config.yml}"
cd "$SCRIPT_DIR"

# ─── Colors ───────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
CYAN='\033[0;36m'; BOLD='\033[1m'; DIM='\033[2m'; NC='\033[0m'

# ─── Helpers ──────────────────────────────────────────────────────
hr()    { echo -e "${DIM}$(printf '─%.0s' {1..60})${NC}"; }
pause() { echo ""; read -rp "  Press Enter to continue..." _; }

confirm() {
    echo ""
    read -rp "  $1 (y/n): " answer
    [[ "$answer" == [yY] || "$answer" == "yes" ]]
}

run_cmd() {
    echo ""; hr
    echo -e "  ${DIM}$ $1${NC}"
    hr; echo ""
    eval "$1"
    echo ""; hr
}

banner() {
    clear; echo ""
    echo -e "${CYAN}${BOLD}  ╔═══════════════════════════════════════════════════╗${NC}"
    echo -e "${CYAN}${BOLD}  ║     Grafana LDAP Sync Manager                    ║${NC}"
    echo -e "${CYAN}${BOLD}  ╚═══════════════════════════════════════════════════╝${NC}"
    echo -e "  ${DIM}Config: $CONFIG_FILE${NC}"
    echo ""
}

section_preview() {
    echo ""
    echo -e "  ${YELLOW}${BOLD}  ── DRY RUN ────────────────────────────────────────${NC}"
    echo -e "  ${YELLOW}     No changes will be made — preview only${NC}"
}

section_apply() {
    echo ""
    echo -e "  ${RED}${BOLD}  ── APPLY ──────────────────────────────────────────${NC}"
    echo -e "  ${RED}     Real changes will be written to Grafana!${NC}"
}

# Appends _LDAP suffix if not already present
read_team() {
    read -rp "  Enter team name (e.g. SalesTeam): " team
    if [[ -z "$team" ]]; then
        echo -e "  ${RED}Team name cannot be empty!${NC}"
        return 1
    fi
    if [[ "$team" != *_LDAP ]]; then
        team="${team}_LDAP"
        echo -e "  ${DIM}(→ ${team})${NC}"
    fi
}

# ─── 1) User Sync ────────────────────────────────────────────────
menu_users() {
    banner
    echo -e "  ${BOLD}👤  User Sync${NC}"
    echo -e "  ${DIM}Add LDAP users to Grafana, or sync a specific group / user${NC}"

    section_preview
    echo -e "  ${YELLOW}1)${NC}  Show what syncing a group would do ${DIM}(who would be added)${NC}"
    echo -e "  ${YELLOW}2)${NC}  Show what adding a single user would do ${DIM}(would account be created?)${NC}"

    section_apply
    echo -e "  ${GREEN}3)${NC}  Sync a group"
    echo -e "  ${GREEN}4)${NC}  Add a single user"

    echo ""; hr
    echo -e "  ${RED}0)${NC}  Back"
    echo ""
    read -rp "  Choice: " c

    case $c in
        1) read -rp "  Group name (e.g. SalesTeam): " grp
           [[ -z "$grp" ]] && { echo -e "  ${RED}Cannot be empty!${NC}"; pause; menu_users; return; }
           run_cmd "python3 sync_users.py --config $CONFIG_FILE --group $grp --dry-run" ;;
        2) read -rp "  LDAP login (e.g. jdoe): " usr
           [[ -z "$usr" ]] && { echo -e "  ${RED}Cannot be empty!${NC}"; pause; menu_users; return; }
           run_cmd "python3 sync_users.py --config $CONFIG_FILE --user $usr --dry-run" ;;
        3) read -rp "  Group name (e.g. SalesTeam): " grp
           [[ -z "$grp" ]] && { echo -e "  ${RED}Cannot be empty!${NC}"; pause; menu_users; return; }
           confirm "Sync group '$grp'? This will create/update Grafana accounts." &&
           run_cmd "python3 sync_users.py --config $CONFIG_FILE --group $grp" ;;
        4) read -rp "  LDAP login (e.g. jdoe): " usr
           [[ -z "$usr" ]] && { echo -e "  ${RED}Cannot be empty!${NC}"; pause; menu_users; return; }
           confirm "Add user '$usr' to Grafana?" &&
           run_cmd "python3 sync_users.py --config $CONFIG_FILE --user $usr" ;;
        0) return ;;
        *) echo -e "  ${RED}Invalid choice!${NC}" ;;
    esac
    pause; menu_users
}

# ─── 2) Team Sync ────────────────────────────────────────────────
menu_teams() {
    banner
    echo -e "  ${BOLD}👥  Team Sync${NC}"
    echo -e "  ${DIM}Sync membership of Grafana teams ending with _LDAP against their LDAP groups${NC}"

    section_preview
    echo -e "  ${YELLOW}1)${NC}  Show what syncing all _LDAP teams would do ${DIM}(who would be added/removed)${NC}"
    echo -e "  ${YELLOW}2)${NC}  Show what syncing a specific team would do ${DIM}(who would be added/removed)${NC}"

    section_apply
    echo -e "  ${GREEN}3)${NC}  Sync all _LDAP teams"
    echo -e "  ${GREEN}4)${NC}  Sync a specific team"

    echo ""; hr
    echo -e "  ${RED}0)${NC}  Back"
    echo ""
    read -rp "  Choice: " c

    case $c in
        1) run_cmd "python3 sync_teams.py --config $CONFIG_FILE --dry-run" ;;
        2) read_team || { pause; menu_teams; return; }
           run_cmd "python3 sync_teams.py --config $CONFIG_FILE --team $team --dry-run" ;;
        3) confirm "Sync all _LDAP teams? Members will be added or removed." &&
           run_cmd "python3 sync_teams.py --config $CONFIG_FILE" ;;
        4) read_team || { pause; menu_teams; return; }
           confirm "Sync team '$team'?" &&
           run_cmd "python3 sync_teams.py --config $CONFIG_FILE --team $team" ;;
        0) return ;;
        *) echo -e "  ${RED}Invalid choice!${NC}" ;;
    esac
    pause; menu_teams
}

# ─── 3) Full Sync ────────────────────────────────────────────────
menu_full_sync() {
    banner
    echo -e "  ${BOLD}🔄  Full Sync${NC}"
    echo -e "  ${DIM}Refresh info for all existing Grafana users + verify all team assignments${NC}"

    section_preview
    echo -e "  ${YELLOW}1)${NC}  Show what a full sync would do ${DIM}(what would update, who would be added/removed)${NC}"

    section_apply
    echo -e "  ${GREEN}2)${NC}  Run full sync"

    echo ""; hr
    echo -e "  ${RED}0)${NC}  Back"
    echo ""
    read -rp "  Choice: " c

    case $c in
        1)  echo -e "\n  ${CYAN}── Step 1/2: User Info Preview ──${NC}"
            run_cmd "python3 sync_users.py --config $CONFIG_FILE --refresh-existing --dry-run"
            echo -e "  ${CYAN}── Step 2/2: Team Assignments Preview ──${NC}"
            run_cmd "python3 sync_teams.py --config $CONFIG_FILE --dry-run" ;;
        2)  confirm "Update all user info and verify all team assignments?" && {
                echo -e "\n  ${CYAN}── Step 1/2: Refreshing User Info ──${NC}"
                run_cmd "python3 sync_users.py --config $CONFIG_FILE --refresh-existing"
                echo -e "  ${CYAN}── Step 2/2: Syncing Team Assignments ──${NC}"
                run_cmd "python3 sync_teams.py --config $CONFIG_FILE"
                echo -e "\n  ${GREEN}${BOLD}✔ Done!${NC}"
            } ;;
        0) return ;;
        *) echo -e "  ${RED}Invalid choice!${NC}" ;;
    esac
    pause; menu_full_sync
}

# ─── 4) System Info ──────────────────────────────────────────────
menu_info() {
    banner
    echo -e "  ${BOLD}ℹ️   System Info${NC}\n"
    hr

    local info
    info=$(python3 -c "
import yaml
c = yaml.safe_load(open('$CONFIG_FILE'))['config']
g, l = c['grafana'], c['ldap']
print(g.get('protocol','http'))
print(g.get('url','?'))
print(g.get('user',''))
print(g.get('password',''))
print(l.get('url','?'))
print(l.get('port','?'))
" 2>/dev/null) || { echo -e "  ${RED}Failed to read config!${NC}"; pause; return; }

    local g_proto g_url g_user g_pass l_url l_port
    { read -r g_proto; read -r g_url; read -r g_user; read -r g_pass; read -r l_url; read -r l_port; } <<< "$info"

    echo -e "  ${CYAN}Grafana:${NC}  ${g_proto}://${g_url}"
    echo -e "  ${CYAN}LDAP:${NC}     ${l_url}:${l_port}"
    hr; echo ""

    echo -ne "  Grafana connection... "
    if curl -sf -o /dev/null "${g_proto}://${g_url}/api/health" 2>/dev/null; then
        echo -e "${GREEN}✔ Reachable${NC}"
    else
        echo -e "${RED}✘ Unreachable${NC}"; pause; return
    fi

    local stats
    stats=$(curl -sf -u "${g_user}:${g_pass}" "${g_proto}://${g_url}/api/admin/stats" 2>/dev/null) || stats="{}"
    local user_count
    user_count=$(echo "$stats" | python3 -c "import sys,json; print(json.load(sys.stdin).get('users','?'))" 2>/dev/null || echo "?")
    echo -e "  ${CYAN}User count:${NC} ${user_count}"

    local team_info
    team_info=$(curl -sf -u "${g_user}:${g_pass}" "${g_proto}://${g_url}/api/teams/search?perpage=1000" 2>/dev/null | python3 -c "
import sys, json
data = json.load(sys.stdin)
teams = data.get('teams', [])
ldap = sorted(t['name'] for t in teams if t['name'].endswith('_LDAP'))
print(f'{len(teams)} total, {len(ldap)} _LDAP teams')
for t in ldap:
    print(f'    • {t}')
" 2>/dev/null || echo "?")
    echo -e "  ${CYAN}Teams:${NC} ${team_info}"

    pause
}

# ─── Main Menu ────────────────────────────────────────────────────
main_menu() {
    banner
    echo -e "  ${BOLD}What would you like to do?${NC}\n"
    echo -e "  ${GREEN}1)${NC}  👤  User Sync"
    echo -e "  ${GREEN}2)${NC}  👥  Team Sync"
    echo -e "  ${GREEN}3)${NC}  🔄  Full Sync"
    echo -e "  ${GREEN}4)${NC}  ℹ️   System Info"
    echo ""; hr
    echo -e "  ${RED}0)${NC}  Exit"
    echo ""
    read -rp "  Choice: " c

    case $c in
        1) menu_users;     main_menu ;;
        2) menu_teams;     main_menu ;;
        3) menu_full_sync; main_menu ;;
        4) menu_info;      main_menu ;;
        0) echo -e "\n  ${GREEN}Goodbye!${NC}\n"; exit 0 ;;
        *) echo -e "  ${RED}Invalid choice!${NC}"; pause; main_menu ;;
    esac
}

main_menu
