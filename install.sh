#!/usr/bin/env bash
# Installs the RG Spare ERP (Frappe 16 + ERPNext 16 + this app) on Ubuntu 24.04, also inside Windows 11 WSL2.
#
#   git clone https://github.com/btw20debnil/vibeerp-sarkarneel531-erp.git
#   cd vibeerp-sarkarneel531-erp && bash install.sh
#
# Makes the bench in ~/rgspare-bench and an empty site, rgspare.localhost. Run it as your normal user (not root).
# Every step checks first whether it is already done, so if anything stops part-way, run the script again.
# Afterwards: ~/rgspare-bench/start.sh, open http://localhost:8000, finish the setup wizard, then Upload items.
set -Eeuo pipefail
trap 'printf "\nSomething failed (line %s). Log: %s\nFix it and run the script again.\n" "$LINENO" "${LOG:-none}" >&2' ERR

APP_REPO="https://github.com/btw20debnil/vibeerp-sarkarneel531-erp"
APP_BRANCH="main"
FRAPPE_REF="v16.62.0"; ERPNEXT_REF="v16.61.0"; FALLBACK="version-16"
BENCH="$HOME/rgspare-bench"
SITE="rgspare.localhost"
PORT="${RGSPARE_PORT:-8000}"
CONF="$HOME/.config/rgspare"
LOG="$HOME/rgspare-install-$(date +%Y%m%d-%H%M%S).log"
export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a

if [ -t 1 ]; then B=$'\e[1m'; G=$'\e[32m'; R=$'\e[31m'; N=$'\e[0m'; else B=; G=; R=; N=; fi
STEP=0; TOTAL=9
step() { STEP=$((STEP + 1)); printf '\n%s[%d/%d] %s%s\n' "$B" "$STEP" "$TOTAL" "$1" "$N"; echo "== $1" >>"$LOG"; }
ok()   { printf '   %sdone%s\n' "$G" "$N"; }
skip() { printf '   %salready done%s\n' "$G" "$N"; }
die()  { printf '\n%s%s%s\n' "$R" "$*" "$N" >&2; exit 1; }
run()  { local w="$1"; shift; printf '   %s ...\n' "$w"; "$@" >>"$LOG" 2>&1 || { echo "   FAILED: $w (see $LOG)" >&2; tail -n 12 "$LOG" >&2; exit 1; }; }
env_prefix='export NVM_DIR="$HOME/.nvm"; [ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"; export PATH="$HOME/.local/bin:$PATH"; '
inenv() { bash -c "$env_prefix$*"; }

[ "$(id -u)" -ne 0 ] || die "Run this as your normal user, not root:  bash install.sh"
. /etc/os-release
[ "${ID:-}" = ubuntu ] && [ "${VERSION_ID:-}" = "24.04" ] || die "This is for Ubuntu 24.04 (this is ${PRETTY_NAME:-unknown})."
command -v sudo >/dev/null || die "sudo is needed."
[ "$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)" -ge 3500 ] || printf '%sOnly a little memory: the build may fail. 4 GB or more is advised.%s\n' "$R" "$N"
[ "$(df -BG --output=avail "$HOME" | tail -1 | tr -dc 0-9)" -ge 8 ] || die "Needs about 8 GB of free disk."
printf '%sRG Spare installer%s  (log: %s)\n' "$B" "$N" "$LOG"
sudo -n true 2>/dev/null || sudo -v
mkdir -p "$CONF"; chmod 700 "$CONF"

step "System packages"
run "apt update" sudo apt-get update
run "installing packages" sudo apt-get install -y git curl ca-certificates gnupg cron build-essential pkg-config \
  python3-dev python3-venv redis-server xvfb libfontconfig1 wkhtmltopdf libffi-dev libssl-dev file
ok

step "MariaDB 11.8"
if command -v mariadbd >/dev/null 2>&1 && mariadbd --version 2>/dev/null | grep -q "11\.8"; then skip; else
  run "adding the MariaDB repository" bash -c "curl -LsS https://r.mariadb.com/downloads/mariadb_repo_setup | sudo bash -s -- --mariadb-server-version=mariadb-11.8"
  run "installing MariaDB" sudo apt-get install -y mariadb-server mariadb-client libmariadb-dev
  ok
fi
CNF=/etc/mysql/mariadb.conf.d/99-frappe.cnf
if [ ! -f "$CNF" ]; then
  printf '[mysqld]\ncharacter-set-client-handshake = FALSE\ncharacter-set-server = utf8mb4\ncollation-server = utf8mb4_unicode_ci\n\n[mysql]\ndefault-character-set = utf8mb4\n' | sudo tee "$CNF" >/dev/null
fi
sudo service mariadb restart >>"$LOG" 2>&1 || sudo systemctl restart mariadb >>"$LOG" 2>&1
for _ in $(seq 1 30); do sudo mariadb -e 'select 1' >/dev/null 2>&1 && break; sleep 1; done
sudo mariadb -e 'select 1' >/dev/null 2>&1 || die "MariaDB did not start."

step "Database password"
PWF="$CONF/db_root_password"
if [ -f "$PWF" ]; then skip; else
  umask 077; head -c 24 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 24 >"$PWF"
  sudo mariadb -e "ALTER USER 'root'@'localhost' IDENTIFIED BY '$(cat "$PWF")'; FLUSH PRIVILEGES;"
  ok; printf '   Saved in %s (only you can read it).\n' "$PWF"
fi
DBPW="$(cat "$PWF")"

step "Python 3.14 and bench"
inenv "command -v uv" >/dev/null 2>&1 || run "installing uv" bash -c "curl -LsSf https://astral.sh/uv/install.sh | sh"
run "installing Python 3.14" inenv "uv python install 3.14"
inenv "command -v bench" >/dev/null 2>&1 || run "installing bench" inenv "uv tool install frappe-bench"
PYBIN="$(inenv "uv python find 3.14")"; [ -x "$PYBIN" ] || die "Python 3.14 not found."
ok

step "Node 24 and Yarn"
if inenv "node -v 2>/dev/null | grep -q '^v24'"; then skip; else
  [ -s "$HOME/.nvm/nvm.sh" ] || run "installing nvm" bash -c "curl -fsSL https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash"
  run "installing Node 24" inenv "nvm install 24 && nvm alias default 24"
  ok
fi
inenv "command -v yarn" >/dev/null 2>&1 || run "installing Yarn" inenv "npm install -g yarn"

step "Frappe bench"
if [ -f "$BENCH/Procfile" ] && [ -d "$BENCH/apps/frappe" ]; then skip; else
  rm -rf "$BENCH"
  if ! inenv "cd '$HOME' && bench init --frappe-branch $FRAPPE_REF --python '$PYBIN' --skip-assets rgspare-bench" >>"$LOG" 2>&1; then
    rm -rf "$BENCH"
    run "bench init ($FALLBACK)" inenv "cd '$HOME' && bench init --frappe-branch $FALLBACK --python '$PYBIN' --skip-assets rgspare-bench"
  fi
  ok
fi
inenv "cd '$BENCH' && bench set-config -g webserver_port $PORT" >>"$LOG" 2>&1 || true

step "Apps: ERPNext and the RG Spare app"
if [ ! -d "$BENCH/apps/erpnext" ]; then
  if ! inenv "cd '$BENCH' && bench get-app --branch $ERPNEXT_REF erpnext --skip-assets" >>"$LOG" 2>&1; then
    rm -rf "$BENCH/apps/erpnext"
    run "bench get-app erpnext ($FALLBACK)" inenv "cd '$BENCH' && bench get-app --branch $FALLBACK erpnext --skip-assets"
  fi
fi
[ -d "$BENCH/apps/sarkarneel531_erp" ] || run "bench get-app RG Spare" inenv "cd '$BENCH' && bench get-app '$APP_REPO' --branch $APP_BRANCH --skip-assets"
# an earlier run stopped before the site was made: take the latest copy of the app, as the old one may be why it stopped
if [ ! -f "$BENCH/sites/$SITE/.rgspare-ok" ]; then
  run "latest RG Spare app" bash -c "cd '$BENCH/apps/sarkarneel531_erp' && git fetch -q --depth 1 '$APP_REPO' '$APP_BRANCH' && git reset -q --hard FETCH_HEAD"
fi
ok

step "The site"
STARTED=()
for c in redis_cache redis_queue; do
  port="$(grep -E '^port ' "$BENCH/config/$c.conf" | awk '{print $2}')"
  redis-cli -p "$port" ping >/dev/null 2>&1 && continue
  run "starting $c" inenv "cd '$BENCH' && redis-server config/$c.conf --daemonize yes"; STARTED+=("$port")
done
stop_redis() { for p in "${STARTED[@]:-}"; do [ -n "$p" ] && redis-cli -p "$p" shutdown nosave >/dev/null 2>&1 || true; done; }
trap stop_redis EXIT
if [ -f "$BENCH/sites/$SITE/.rgspare-ok" ]; then skip; else
  ADMINPW="${RGSPARE_ADMIN_PASSWORD:-}"
  if [ -z "$ADMINPW" ] && [ -t 0 ]; then read -rsp "   Choose the Administrator password (you log in with it): " ADMINPW; echo; fi
  [ -n "$ADMINPW" ] || ADMINPW="$(head -c 18 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 16)"
  inenv "cd '$BENCH' && bench drop-site $SITE --force --db-root-password '$DBPW' --no-backup" >>"$LOG" 2>&1 || true
  run "creating the site" inenv "cd '$BENCH' && bench new-site $SITE --db-root-username root --db-root-password '$DBPW' --admin-password '$ADMINPW'"
  run "installing ERPNext" inenv "cd '$BENCH' && bench --site $SITE install-app erpnext"
  # one password for the three store logins; left empty, Administrator sets them later (User list)
  STOREPW="${RGSPARE_STORE_PASSWORD:-}"
  if [ -z "$STOREPW" ] && [ -t 0 ]; then read -rsp "   Choose a password for the Store A, B and C logins (Enter to skip): " STOREPW; echo; fi
  if [ -n "$STOREPW" ]; then STOREPW="$STOREPW" SITECONF="$BENCH/sites/$SITE/site_config.json" python3 -c 'import json,os;p=os.environ["SITECONF"];d=json.load(open(p));d["store_login_password"]=os.environ["STOREPW"];json.dump(d,open(p,"w"),indent=1)'; fi
  run "installing the RG Spare app" inenv "cd '$BENCH' && bench --site $SITE install-app sarkarneel531_erp"
  inenv "cd '$BENCH' && bench use $SITE" >>"$LOG" 2>&1
  # the logins are made: the password is not kept in the site's config
  SITECONF="$BENCH/sites/$SITE/site_config.json" python3 -c 'import json,os;p=os.environ["SITECONF"];d=json.load(open(p));d.pop("store_login_password",None);json.dump(d,open(p,"w"),indent=1)'
  touch "$BENCH/sites/$SITE/.rgspare-ok"
  ok
fi

step "First setup (the three companies, stores and settings)"
if [ -f "$BENCH/sites/$SITE/.rgspare-first" ]; then skip; else
  if inenv "cd '$BENCH' && bench --site $SITE execute sarkarneel531_erp.vibe_parts.first_setup.auto" >>"$LOG" 2>&1; then
    touch "$BENCH/sites/$SITE/.rgspare-first"; ok
  else
    printf '   %sNot finished%s (the install itself is fine). After it ends run:\n   cd %s && bench --site %s execute sarkarneel531_erp.vibe_parts.first_setup.run\n   and send the last lines of %s if it shows an error.\n' "$B" "$N" "$BENCH" "$SITE" "$LOG"
  fi
fi

step "Building the screens (a few minutes)"
if [ -f "$BENCH/sites/.rgspare-built" ]; then skip; else
  run "bench build" inenv "cd '$BENCH' && NODE_OPTIONS=--max-old-space-size=3072 bench build"
  touch "$BENCH/sites/.rgspare-built"; ok
fi
trap - EXIT; stop_redis

cat >"$BENCH/start.sh" <<EOF
#!/usr/bin/env bash
# Start the RG Spare ERP: http://localhost:$PORT  (Ctrl+C stops it)
sudo service mariadb start >/dev/null 2>&1 || true
export NVM_DIR="\$HOME/.nvm"; [ -s "\$NVM_DIR/nvm.sh" ] && . "\$NVM_DIR/nvm.sh"
export PATH="\$HOME/.local/bin:\$PATH"
cd "$BENCH" && exec bench start
EOF
chmod +x "$BENCH/start.sh"
printf '\n%sInstalled.%s\n  Start:  %s/start.sh\n  Open:   http://localhost:%s  (user Administrator)\n  The three companies are already made. Next: Item > Upload items.\n  Database password: %s\n' "$G$B" "$N" "$BENCH" "$PORT" "$PWF"
[ -n "${ADMINPW:-}" ] && [ -z "${RGSPARE_ADMIN_PASSWORD:-}" ] && [ ! -t 0 ] && printf '  Administrator password: %s\n' "$ADMINPW"
exit 0
