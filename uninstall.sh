#!/usr/bin/env bash
# Entfernt Race Vision (docs/INSTALLATION.md).
#
#   sudo race-vision --uninstall                  # Programm, Dienst, Kommando
#   sudo race-vision --uninstall --purge [--yes]  # zusätzlich Konfiguration, Laufdaten, Dienstkonto
#   (dasselbe: sudo /opt/race-vision/uninstall.sh … oder im Checkout sudo ./uninstall.sh …)
#
# Ohne --purge bleiben /etc/race-vision (Betreiberkonfiguration) und
# /var/lib/race-vision (Laufdaten, Modell-Cache) samt Dienstkonto erhalten; eine
# spätere install.sh übernimmt sie. MediaMTX und mediamtx-monitor werden nie
# angefasst.
set -Eeuo pipefail

SELF_DIR=$(CDPATH='' cd -- "$(dirname -- "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd -P)
# shellcheck source=tools/install-lib.sh
source "$SELF_DIR/tools/install-lib.sh"

PURGE=false
YES=false
for argument in "$@"; do
  case "$argument" in
    --purge) PURGE=true ;;
    --yes) YES=true ;;
    *) rv_fail "Aufruf: sudo race-vision --uninstall [--purge [--yes]]" ;;
  esac
done
rv_require_root "race-vision --uninstall"
[ -d "$INSTALL_DIR" ] || [ -f "$SERVICE_DIR/$UNIT" ] || rv_fail "Keine Race-Vision-Installation gefunden."
# --purge löscht Betreiberdaten: nur nach Rückfrage oder ausdrücklich mit --yes.
if [ "$PURGE" = true ] && [ "$YES" = false ]; then
  [ -t 0 ] || rv_fail "--purge löscht Konfiguration und Laufdaten; ohne Terminal zum Bestätigen --yes angeben."
  read -r -p "Konfiguration $CONFIG_DIR, Laufdaten $STATE_DIR und Dienstkonto löschen? [j/N] " answer || answer=""
  [[ "$answer" == [jJyY] ]] || rv_fail "Abgebrochen; nichts verändert."
fi

rv_progress "Stoppe und deaktiviere den Dienst"
if [ "$RV_TEST_MODE" != 1 ]; then
  systemctl is-active --quiet "$UNIT" && systemctl stop "$UNIT"
  systemctl is-enabled --quiet "$UNIT" 2>/dev/null && systemctl disable "$UNIT"
fi
rm -f -- "$SERVICE_DIR/$UNIT"
rv_system systemctl daemon-reload

rv_progress "Entferne Programm und Kommando"
if [ -L "$CLI_LINK" ] && [ "$(readlink -f "$CLI_LINK")" = "$INSTALL_DIR/race-vision" ]; then
  rm -f -- "$CLI_LINK"
fi
# Die Python-Umgebung des Tests ist ein Verweis; rm -rf folgt ihm nicht.
rm -rf -- "$INSTALL_DIR"

if [ "$PURGE" = true ]; then
  rv_progress "Entferne Konfiguration, Laufdaten und Dienstkonto (--purge)"
  if [ -d "$CONFIG_DIR" ]; then
    [ -f "$CONFIG_MARKER" ] || rv_fail "$CONFIG_DIR gehört nicht eindeutig zu Race Vision; nicht entfernt."
    rm -rf -- "$CONFIG_DIR"
  fi
  rm -rf -- "$STATE_DIR"
  if [ "$RV_TEST_MODE" != 1 ]; then
    getent passwd "$SERVICE_USER" >/dev/null && userdel "$SERVICE_USER"
    getent group "$SERVICE_GROUP" >/dev/null && groupdel "$SERVICE_GROUP"
  fi
  printf '\nRace Vision vollständig entfernt.\n'
else
  printf '\nRace Vision entfernt. Erhalten bleiben:\n'
  printf '  %s (Konfiguration)\n  %s (Laufdaten, Modell-Cache)\n  Dienstkonto %s\n' \
    "$CONFIG_DIR" "$STATE_DIR" "$SERVICE_USER"
  printf 'Das installierte Programm ist entfernt; später alles löschen: im Checkout sudo ./uninstall.sh --purge\n'
fi
printf 'MediaMTX wurde nicht verändert.\n'
