#!/usr/bin/env bash
# Erstinstallation von Race Vision als Dienst (docs/INSTALLATION.md).
#
#   git clone … race-vision && cd race-vision && sudo ./install.sh
#
# Legt an: /opt/race-vision (Programm und Python-Umgebung),
# /etc/race-vision/race-vision.yml (Betreiberkonfiguration, nur wenn nicht
# vorhanden), /var/lib/race-vision (Laufdaten, Modell-Cache), den Dienst
# race-vision.service (nicht gestartet), das Kommando /usr/local/bin/race-vision
# und das Dienstkonto racevision.
#
# MediaMTX und mediamtx-monitor sind gemeinsame Infrastruktur: dieses Skript
# installiert, ändert und startet sie nicht. Race Vision braucht MediaMTX nicht
# auf diesem Rechner.
set -Eeuo pipefail

SOURCE_DIR=$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
readonly SOURCE_DIR
# shellcheck source=tools/install-lib.sh
source "$SOURCE_DIR/tools/install-lib.sh"

TESTED_UBUNTU=(26.04)
# libgl1: libGL.so.1 for opencv-python, which docTR requires (headless servers lack it).
PACKAGES=(ca-certificates curl git python3 python3-venv ffmpeg fonts-dejavu-core libgl1)
CREATED=()

cleanup() {
  local status=$? path
  if [ "$status" -ne 0 ] && [ "${#CREATED[@]}" -gt 0 ]; then
    printf '\nAbbruch: entferne die in diesem Lauf angelegten Dateien.\n' >&2
    for path in "${CREATED[@]}"; do
      rm -rf -- "$path"
    done
  fi
  exit "$status"
}
trap cleanup EXIT

rv_require_root ./install.sh
[ "$#" -eq 0 ] || rv_fail "install.sh akzeptiert keine Argumente."
[ -e "$SOURCE_DIR/.git" ] || rv_fail "install.sh muss aus einem Git-Checkout von Race Vision gestartet werden."
rv_check_source "$SOURCE_DIR"

# --- Zielsystem ------------------------------------------------------------------
if [ "$RV_TEST_MODE" != 1 ]; then
  [ -r /etc/os-release ] || rv_fail "/etc/os-release fehlt; Zielsystem nicht erkennbar"
  # shellcheck disable=SC1091
  . /etc/os-release
  [ "${ID:-}" = ubuntu ] || rv_fail "unterstützt wird Ubuntu, gefunden: ${PRETTY_NAME:-unbekannt}"
  if [[ " ${TESTED_UBUNTU[*]} " == *" ${VERSION_ID:-} "* ]]; then
    rv_info "Ubuntu ${VERSION_ID} erkannt - getestete Plattform"
  else
    rv_info "WARNUNG: Ubuntu ${VERSION_ID:-unbekannt} ist mit Race Vision nicht getestet (getestet: ${TESTED_UBUNTU[*]})."
  fi
fi

# --- Python: passt das System-Python zu den gepinnten Rädern? -----------------------
# Before any change to the system. Without python3 yet, apt installs it and
# rv_build_venv checks it; the cleanup below removes this run's paths.
if command -v python3 >/dev/null; then
  rv_check_python "$SOURCE_DIR"
fi

# --- Vorhandene Installation: nichts überschreiben ---------------------------------
for target in "$INSTALL_DIR" "$CLI_LINK" "$SERVICE_DIR/$UNIT"; do
  if [ -e "$target" ] || [ -L "$target" ]; then
    rv_fail "Ziel existiert bereits: $target. Für eine vorhandene Installation: sudo race-vision --upgrade"
  fi
done
if [ -e "$CONFIG_DIR" ] && [ ! -f "$CONFIG_MARKER" ]; then
  rv_fail "$CONFIG_DIR existiert, gehört aber nicht zu einer Race-Vision-Installation; nichts verändert."
fi

# --- Systempakete ------------------------------------------------------------------
rv_progress "Installiere Systempakete"
if [ "$RV_TEST_MODE" = 1 ]; then
  rv_info "[test] apt-get install ${PACKAGES[*]}"
else
  export DEBIAN_FRONTEND=noninteractive
  apt-get update
  apt-get install -y --no-install-recommends "${PACKAGES[@]}"
fi
rv_mediamtx_note

# --- Dienstkonto und Verzeichnisse -------------------------------------------------
rv_progress "Lege Dienstkonto und Verzeichnisse an"
if [ "$RV_TEST_MODE" != 1 ]; then
  getent group "$SERVICE_GROUP" >/dev/null || groupadd --system "$SERVICE_GROUP"
  getent passwd "$SERVICE_USER" >/dev/null || \
    useradd --system --gid "$SERVICE_GROUP" --no-create-home --home-dir "$STATE_DIR" \
            --shell /usr/sbin/nologin "$SERVICE_USER"
fi
if [ ! -d "$CONFIG_DIR" ]; then
  install -d -m 0750 "$CONFIG_DIR"
  CREATED+=("$CONFIG_DIR")
  install -m 0640 "$SOURCE_DIR/config/race-vision.yml" "$CONFIG_FILE"
  install -m 0640 /dev/null "$CONFIG_MARKER"
  rv_system chown -R "root:$SERVICE_GROUP" "$CONFIG_DIR"
  rv_info "Konfiguration angelegt: $CONFIG_FILE"
else
  rv_info "Vorhandene Konfiguration bleibt unverändert: $CONFIG_FILE"
fi
if [ ! -d "$STATE_DIR" ]; then
  CREATED+=("$STATE_DIR")
fi
install -d -m 0750 "$STATE_DIR" "$STATE_DIR/runs" "$STATE_DIR/cache"
rv_system chown -R "$SERVICE_USER:$SERVICE_GROUP" "$STATE_DIR"

# --- Programm und Python-Umgebung ---------------------------------------------------
rv_progress "Installiere Programm nach $INSTALL_DIR"
CREATED+=("$INSTALL_DIR")
rv_copy_runtime "$SOURCE_DIR" "$INSTALL_DIR" install.sh
rv_progress "Baue Python-Umgebung (torch CPU, docTR) - das dauert einige Minuten"
rv_build_venv "$INSTALL_DIR" "$INSTALL_DIR"
rv_verify_runtime "$INSTALL_DIR"

# --- Modelle vorab laden (Dienst startet dann ohne Internet) -------------------------
if [ "$RV_TEST_MODE" != 1 ]; then
  rv_progress "Lade Modellgewichte in $STATE_DIR/cache"
  if ! runuser -u "$SERVICE_USER" -- env HF_HOME="$STATE_DIR/cache/huggingface" \
       DOCTR_CACHE_DIR="$STATE_DIR/cache/doctr" PYTHONPATH="$INSTALL_DIR" \
       "$INSTALL_DIR/.venv/bin/python" -c \
       'from racevision.live import build_extractor, default_tracking; default_tracking("cpu", 0); build_extractor("doctr")'; then
    rv_info "WARNUNG: Modelle konnten nicht geladen werden; der Dienst lädt sie beim ersten Start."
  fi
fi

# --- Kommando und Dienst ------------------------------------------------------------
rv_progress "Installiere Kommando und Dienst"
install -d -m 0755 "$(dirname "$CLI_LINK")" "$SERVICE_DIR"
ln -s "$INSTALL_DIR/race-vision" "$CLI_LINK"
CREATED+=("$CLI_LINK")
install -m 0644 "$SOURCE_DIR/systemd/$UNIT" "$SERVICE_DIR/$UNIT"
CREATED+=("$SERVICE_DIR/$UNIT")
rv_system systemctl daemon-reload
CREATED=()

cat <<HINWEIS

Race Vision installiert: $("$CLI_LINK" --version)

======================================================================
WICHTIG: DIENST UND AUTOSTART SIND NOCH NICHT AKTIVIERT
======================================================================
Nach einem Rechnerneustart startet Race Vision noch NICHT automatisch.
Der Dienst ist weder aktiviert noch gestartet. Nächste Schritte:
  1. Quelle und Monitoring-Ziel eintragen:  sudo editor $CONFIG_FILE
  2. Konfiguration prüfen (wie nginx -t):    sudo race-vision check
  3. Dienst einmal aktivieren und starten:   sudo systemctl enable --now $UNIT
     (startet danach bei jedem Systemstart)
  4. Kontrolle:                              race-vision --status
                                             systemctl status $UNIT
                                             journalctl -u $UNIT -f
                                             curl http://127.0.0.1:8780/api/v1/status
Erwarteter Status nach Schritt 3:
  Dienst: active (running)
  Autostart: enabled
Ohne Schritt 3 bleibt der Autostart deaktiviert.

Nach späteren Änderungen an der Konfiguration:
  sudo race-vision check && sudo systemctl restart $UNIT
HINWEIS
