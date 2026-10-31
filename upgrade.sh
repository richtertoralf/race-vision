#!/usr/bin/env bash
# Aktualisiert eine vorhandene Race-Vision-Installation (docs/INSTALLATION.md).
#
#   sudo race-vision --upgrade                   # Branch der Installation (BUILD) von GitHub
#   sudo race-vision --upgrade --source PFAD     # aus einem lokalen Checkout
#
# Baut die neue Laufzeit neben der alten, prüft sie mit der vorhandenen
# Konfiguration, tauscht erst dann aus und stellt bei einem Fehler die alte
# Laufzeit wieder her. /etc/race-vision und /var/lib/race-vision werden nicht
# verändert. MediaMTX wird nicht angefasst.
set -Eeuo pipefail

SELF_DIR=$(CDPATH='' cd -- "$(dirname -- "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd -P)
SOURCE_DIR=""
REMOTE_CLONE_DIR=""
STAGING_DIR=""
BACKUP_DIR=""
UNIT_BACKUP=""
UNIT_EXISTED=false
UPGRADE_ORIGIN=""
SWAP_STARTED=false
UPGRADE_SUCCEEDED=false
WAS_ENABLED=disabled
WAS_ACTIVE=inactive

# Zielpfade aus der Bibliothek der installierten Laufzeit (so weiß das Skript,
# wo es selbst liegt); die neue Laufzeit bringt ihre eigene Fassung mit.
# shellcheck source=tools/install-lib.sh
source "$SELF_DIR/tools/install-lib.sh"

restore_service_state() {
  if [ "$WAS_ENABLED" = enabled ]; then rv_system systemctl enable "$UNIT"; fi
  if [ "$WAS_ACTIVE" = active ]; then rv_system systemctl start "$UNIT"; fi
}

rollback() {
  local problems=()
  printf '\nRollback: stelle die vorherige Laufzeit wieder her.\n' >&2
  set +e
  rv_system systemctl stop "$UNIT"
  if [ -d "$BACKUP_DIR" ]; then
    rm -rf -- "$INSTALL_DIR"
    mv -- "$BACKUP_DIR" "$INSTALL_DIR"
  fi
  if [ "$UNIT_EXISTED" = true ]; then
    install -m 0644 "$UNIT_BACKUP" "$SERVICE_DIR/$UNIT"
  else
    rm -f -- "$SERVICE_DIR/$UNIT"
  fi
  rv_system systemctl daemon-reload
  restore_service_state
  # Prüfen, ob der vorherige Stand tatsächlich wiederhergestellt ist.
  [ ! -e "$BACKUP_DIR" ] && [ "$(cat "$INSTALL_DIR/VERSION" 2>/dev/null)" = "$installed" ] || \
    problems+=("Laufzeit $INSTALL_DIR")
  if [ "$UNIT_EXISTED" = true ] && ! cmp -s "$UNIT_BACKUP" "$SERVICE_DIR/$UNIT"; then
    problems+=("systemd-Unit $SERVICE_DIR/$UNIT")
  fi
  if [ "$RV_SYSTEMD" = 1 ]; then
    if [ "$WAS_ACTIVE" = active ] && ! systemctl is-active --quiet "$UNIT"; then problems+=("Dienst nicht aktiv"); fi
    if [ "$WAS_ENABLED" = enabled ] && ! systemctl is-enabled --quiet "$UNIT"; then problems+=("Autostart nicht aktiv"); fi
  fi
  set -e
  if [ "${#problems[@]}" -gt 0 ]; then
    printf 'ROLLBACK FEHLGESCHLAGEN: %s. Installation in unklarem Zustand; prüfen mit race-vision --status und systemctl status %s.\n' \
      "$(IFS=,; printf '%s' "${problems[*]}")" "$UNIT" >&2
  else
    printf 'Rollback abgeschlossen: %s wiederhergestellt.\n' "$installed" >&2
  fi
}

cleanup() {
  local status=$?
  if [ "$status" -ne 0 ] && [ "$SWAP_STARTED" = true ] && [ "$UPGRADE_SUCCEEDED" = false ]; then
    rollback
  fi
  [ -n "$STAGING_DIR" ] && [ -d "$STAGING_DIR" ] && rm -rf -- "$STAGING_DIR"
  [ -n "$UNIT_BACKUP" ] && rm -f -- "$UNIT_BACKUP"
  [ -n "$REMOTE_CLONE_DIR" ] && [ -d "$REMOTE_CLONE_DIR" ] && rm -rf -- "$REMOTE_CLONE_DIR"
  exit "$status"
}
trap cleanup EXIT

rv_require_root "race-vision --upgrade"
[ -d "$INSTALL_DIR" ] || rv_fail "Keine Installation unter $INSTALL_DIR; zuerst install.sh ausführen."
[ -r "$INSTALL_DIR/VERSION" ] || rv_fail "Die vorhandene Installation ist unvollständig (VERSION fehlt)."
[ -f "$CONFIG_MARKER" ] || rv_fail "$CONFIG_DIR gehört nicht eindeutig zu dieser Installation; abgebrochen."

if [ "$#" -eq 0 ]; then
  command -v git >/dev/null || rv_fail "git fehlt; ohne git nur: race-vision --upgrade --source PFAD"
  # Dem Branch der Installation folgen, nie still wechseln; ohne Angabe main.
  branch=$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1])).get("branch") or "")' \
             "$INSTALL_DIR/BUILD" 2>/dev/null || true)
  if [ -z "$branch" ]; then
    branch=$RELEASE_BRANCH
    rv_info "Branch der Installation unbekannt; verwende $branch."
  fi
  [[ "$branch" =~ ^[A-Za-z0-9][A-Za-z0-9._/-]*$ ]] || rv_fail "Ungültiger Branch in $INSTALL_DIR/BUILD: $branch"
  # Git nutzt vorhandene Zugangsdaten und fragt am Terminal nach Benutzername
  # und Token; ohne Terminal bleibt die Abfrage aus. Gespeichert wird nichts.
  if ! { true </dev/tty; } 2>/dev/null; then
    export GIT_TERMINAL_PROMPT=0
    access="Ohne Terminal keine Anmeldung möglich: interaktiv starten oder GitHub-Zugangsdaten für root hinterlegen."
  else
    access="Fehlt der Branch auf GitHub oder der Zugang? Benutzername und Personal Access Token mit Lesezugriff prüfen."
  fi
  REMOTE_CLONE_DIR=$(mktemp -d /tmp/race-vision.remote-XXXXXX)
  rv_progress "Lade Branch $branch aus $RELEASE_REPOSITORY_URL"
  # Große Laufdaten liegen in Git LFS und werden für die Laufzeit nicht gebraucht.
  GIT_LFS_SKIP_SMUDGE=1 git clone --quiet --depth 1 --branch "$branch" -- \
    "$RELEASE_REPOSITORY_URL" "$REMOTE_CLONE_DIR/source" || \
    rv_fail "git clone von Branch $branch ist fehlgeschlagen; die Installation wurde nicht verändert. $access Anderer Branch oder ohne Netz: sudo race-vision --upgrade --source PFAD"
  SOURCE_DIR="$REMOTE_CLONE_DIR/source"
  UPGRADE_ORIGIN="github $branch"
elif [ "$#" -eq 2 ] && [ "$1" = --source ]; then
  [ -d "$2" ] || rv_fail "Upgrade-Quelle ist kein Verzeichnis: $2"
  SOURCE_DIR=$(CDPATH='' cd -- "$2" && pwd -P)
  UPGRADE_ORIGIN="upgrade.sh --source $SOURCE_DIR"
else
  rv_fail "Aufruf: sudo race-vision --upgrade [--source /pfad/zum/checkout]"
fi
case "$SOURCE_DIR/" in
  "$INSTALL_DIR"/*) rv_fail "Die Upgrade-Quelle darf nicht in der aktiven Laufzeit liegen." ;;
esac
[ -f "$SOURCE_DIR/tools/install-lib.sh" ] || rv_fail "Upgrade-Quelle ist unvollständig: tools/install-lib.sh"
# Kopier- und Prüfregeln der neuen Version verwenden (sie kennt ihre eigenen Dateien).
# shellcheck source=tools/install-lib.sh
source "$SOURCE_DIR/tools/install-lib.sh"
rv_check_source "$SOURCE_DIR"

installed=$(rv_read_version "$INSTALL_DIR/VERSION")
target=$(rv_read_version "$SOURCE_DIR/VERSION")
printf 'Installiert: %s\nZiel:        %s\n' "$installed" "$target"
if [ "$installed" = "$target" ] && rv_same_revision "$INSTALL_DIR" "$SOURCE_DIR"; then
  printf 'Bereits aktuell: %s\n' "$installed"
  UPGRADE_SUCCEEDED=true
  exit 0
fi
if [ -n "$REMOTE_CLONE_DIR" ] && [ "$installed" != "$target" ] && ! rv_version_is_newer "$target" "$installed"; then
  rv_fail "Release-Stand $target ist nicht neuer als $installed; ein Remote-Downgrade wird nicht ausgeführt."
fi

rv_check_python "$SOURCE_DIR"

rv_progress "Baue und prüfe die neue Laufzeit"
STAGING_DIR=$(mktemp -d "$INSTALL_DIR.upgrade-XXXXXX")
chmod 0755 "$STAGING_DIR"
rv_copy_runtime "$SOURCE_DIR" "$STAGING_DIR" "$UPGRADE_ORIGIN"
rv_build_venv "$STAGING_DIR" "$INSTALL_DIR" "$INSTALL_DIR"
rv_verify_runtime "$STAGING_DIR"

rv_progress "Tausche die Laufzeit aus"
if [ "$RV_SYSTEMD" = 1 ]; then
  WAS_ENABLED=$(systemctl is-enabled "$UNIT" 2>/dev/null || true)
  WAS_ACTIVE=$(systemctl is-active "$UNIT" 2>/dev/null || true)
  [ "$WAS_ENABLED" = enabled ] || WAS_ENABLED=disabled
  [ "$WAS_ACTIVE" = active ] || WAS_ACTIVE=inactive
fi
printf 'Dienst vorher: %s, %s\n' "$WAS_ENABLED" "$WAS_ACTIVE"
UNIT_BACKUP=$(mktemp /tmp/race-vision.unit-XXXXXX)
if [ -f "$SERVICE_DIR/$UNIT" ]; then
  cp -a -- "$SERVICE_DIR/$UNIT" "$UNIT_BACKUP"
  UNIT_EXISTED=true
fi
BACKUP_DIR="$INSTALL_DIR.rollback.$$"
[ ! -e "$BACKUP_DIR" ] || rv_fail "Rollback-Ziel existiert bereits: $BACKUP_DIR"
[ "$WAS_ACTIVE" = active ] && rv_system systemctl stop "$UNIT"
SWAP_STARTED=true
mv -- "$INSTALL_DIR" "$BACKUP_DIR"
mv -- "$STAGING_DIR" "$INSTALL_DIR"
STAGING_DIR=""
install -m 0644 "$INSTALL_DIR/systemd/$UNIT" "$SERVICE_DIR/$UNIT"
rv_system systemctl daemon-reload
if [ "${RACE_VISION_TEST_FAIL_AFTER_SWAP:-0}" = 1 ]; then
  rv_fail "Absichtlich ausgelöster Fehler nach dem Austausch (Rollback-Test)."
fi
restore_service_state

# Ein vorher laufender Dienst muss wieder antworten (Modelle laden dauert).
if [ "$WAS_ACTIVE" = active ]; then
  status_url=$(rv_api_url)
  healthy=false
  for _ in $(seq 1 "${RACE_VISION_TEST_HEALTH_SECONDS:-90}"); do
    if [ -n "$status_url" ]; then
      curl -fsS "$status_url" >/dev/null 2>&1 && healthy=true && break
    else
      systemctl is-active --quiet "$UNIT" && healthy=true && break
    fi
    sleep 1
  done
  [ "$healthy" = true ] || rv_fail "Der Dienst antwortet nach dem Austausch nicht."
fi
[ "$(rv_read_version "$INSTALL_DIR/VERSION")" = "$target" ] || rv_fail "Installierte Version entspricht nicht dem Ziel."
UPGRADE_SUCCEEDED=true
rm -rf -- "$BACKUP_DIR"

printf '\nUpgrade erfolgreich: %s -> %s\n' "$installed" "$target"
"$INSTALL_DIR/race-vision" --version
printf 'Betreiberkonfiguration unverändert: %s\n' "$CONFIG_FILE"
printf 'Neue Vorlage zum Vergleich:        %s\n' "$INSTALL_DIR/config/race-vision.yml"
