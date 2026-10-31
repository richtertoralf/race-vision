# shellcheck shell=bash
# shellcheck disable=SC2034  # the variables are used by the scripts that source this file
# Gemeinsame Bausteine von install.sh, upgrade.sh und uninstall.sh (docs/INSTALLATION.md).
# Wird per "source" eingebunden, nie direkt ausgeführt.
#
# Nur für automatische Tests (racevision/test_install.py), nie im Betrieb:
#   RACE_VISION_PREFIX      alle Zielpfade unterhalb dieses Verzeichnisses
#   RACE_VISION_TEST_MODE=1 kein root, kein apt, keine Benutzer, kein systemd,
#                           keine Modell-Downloads; die Python-Umgebung ist ein
#                           Verweis auf RACE_VISION_TEST_VENV
#   RACE_VISION_TEST_SYSTEMD=1      im Testmodus systemctl aus PATH aufrufen (Fake)
#   RACE_VISION_TEST_HEALTH_SECONDS Wartezeit des Health-Checks (sonst 90 s)
#   RACE_VISION_REPOSITORY_URL      anderes Repository für --upgrade (lokales Test-Repo)

RV_PREFIX="${RACE_VISION_PREFIX:-}"
RV_TEST_MODE="${RACE_VISION_TEST_MODE:-0}"
RV_SYSTEMD=1
[ "$RV_TEST_MODE" != 1 ] || [ "${RACE_VISION_TEST_SYSTEMD:-0}" = 1 ] || RV_SYSTEMD=0

INSTALL_DIR="$RV_PREFIX/opt/race-vision"
CONFIG_DIR="$RV_PREFIX/etc/race-vision"
CONFIG_FILE="$CONFIG_DIR/race-vision.yml"
CONFIG_MARKER="$CONFIG_DIR/.managed-by-race-vision"
STATE_DIR="$RV_PREFIX/var/lib/race-vision"
CLI_LINK="$RV_PREFIX/usr/local/bin/race-vision"
SERVICE_DIR="$RV_PREFIX/etc/systemd/system"
UNIT=race-vision.service
SERVICE_USER=racevision
SERVICE_GROUP=racevision
RELEASE_REPOSITORY_URL="${RACE_VISION_REPOSITORY_URL:-https://github.com/richtertoralf/race-vision.git}"
RELEASE_BRANCH=main
TORCH_INDEX=https://download.pytorch.org/whl/cpu
# The torch and torchvision pins live only in requirements.txt and
# requirements-ocr.txt (rv_torch_packages). Supported interpreters: the pinned
# CPU wheels exist for Python 3.10-3.14, numpy and scipy need >= 3.12.
# Tested: 3.14 (Ubuntu 26.04).
PYTHON_MIN=3.12
PYTHON_MAX=3.14
MEDIAMTX_BIN=/usr/local/bin/mediamtx
MIN_MEDIAMTX_VERSION=1.21.0     # wie live-production-engine und mediamtx-monitor
RUNTIME_ITEMS=(racevision race-vision upgrade.sh uninstall.sh VERSION requirements.txt
               requirements-ocr.txt config systemd tools README.md THIRD_PARTY.md)

rv_fail() {
  printf 'Abbruch: %s\n' "$*" >&2
  exit 1
}

rv_progress() {
  printf '\n==> %s\n' "$*"
}

rv_info() {
  printf '%s\n' "$*"
}

# Systemeingriffe: im Testmodus nur protokolliert (außer mit systemctl-Fake).
rv_system() {
  if [ "$RV_SYSTEMD" != 1 ]; then
    printf '[test] %s\n' "$*"
  else
    "$@"
  fi
}

rv_require_root() {
  [ "$RV_TEST_MODE" = 1 ] && return 0
  [ "${EUID:-$(id -u)}" -eq 0 ] || rv_fail "Root-Rechte sind erforderlich. Aufruf: sudo $1"
}

rv_read_version() {
  local version_file=$1 version
  [ -r "$version_file" ] || rv_fail "Versionsdatei fehlt oder ist nicht lesbar: $version_file"
  IFS= read -r version < "$version_file" || true
  [[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || \
    rv_fail "Ungültige Version in $version_file; erwartet wird MAJOR.MINOR.PATCH."
  printf '%s' "$version"
}

rv_version_is_newer() {
  local -a candidate reference
  local index
  IFS=. read -r -a candidate <<< "$1"
  IFS=. read -r -a reference <<< "$2"
  for index in 0 1 2; do
    [ "${candidate[index]}" -gt "${reference[index]}" ] && return 0
    [ "${candidate[index]}" -lt "${reference[index]}" ] && return 1
  done
  return 1
}

# Only a known, clean revision can make a same-version upgrade a no-op.
# Older BUILD files contain an abbreviated commit; new ones store the full SHA.
rv_same_revision() {
  python3 - "$1" "$2" <<'PY'
import json
import re
import subprocess
import sys
from pathlib import Path

try:
    build = json.loads((Path(sys.argv[1]) / "BUILD").read_text())
    commit = build.get("commit", "")
    source = sys.argv[2]
    head = subprocess.check_output(["git", "-C", source, "rev-parse", "HEAD"], stderr=subprocess.DEVNULL,
                                   text=True).strip()
    dirty = subprocess.check_output(["git", "-C", source, "status", "--porcelain", "--untracked-files=no"],
                                    stderr=subprocess.DEVNULL, text=True).strip()
    matches = (isinstance(commit, str) and re.fullmatch(r"[0-9a-f]{7,40}", commit)
               and head.startswith(commit) and build.get("dirty") is False and not dirty)
except (OSError, ValueError, subprocess.CalledProcessError, AttributeError, TypeError):
    matches = False
sys.exit(0 if matches else 1)
PY
}

rv_python_version() {
  "${1:-python3}" -c 'import sys; print("%d.%d" % sys.version_info[:2])'
}

# The system python3 must match the pinned wheels; otherwise pip fails only
# minutes later with "No matching distribution found for torch==...".
# DIR holds the requirements (used for the message only).
rv_check_python() {
  local dir=$1 version
  command -v python3 >/dev/null || rv_fail "python3 fehlt."
  version=$(rv_python_version) || rv_fail "python3 lässt sich nicht ausführen."
  if [ "$(printf '%s\n%s\n' "$PYTHON_MIN" "$version" | sort -V | head -n1)" != "$PYTHON_MIN" ] || \
     [ "$(printf '%s\n%s\n' "$PYTHON_MAX" "$version" | sort -V | tail -n1)" != "$PYTHON_MAX" ]; then
    rv_fail "Python $version ($(command -v python3)) wird nicht unterstützt; erwartet wird $PYTHON_MIN bis $PYTHON_MAX. Für die gepinnten Pakete ($(rv_torch_packages "$dir" 2>/dev/null | tr '\n' ' ')numpy, scipy) gibt es für diese Version keine passenden Räder."
  fi
  rv_info "Python $version (unterstützt: $PYTHON_MIN bis $PYTHON_MAX)"
}

# The torch and torchvision pins of DIR's requirements, installed from TORCH_INDEX.
rv_torch_packages() {
  local dir=$1 packages
  packages=$(grep -hoE '^(torch|torchvision)==[^[:space:]#]+' "$dir/requirements.txt" "$dir/requirements-ocr.txt") || true
  [ "$(printf '%s\n' "$packages" | grep -c .)" -eq 2 ] || \
    rv_fail "torch- und torchvision-Pin (==) in $dir/requirements*.txt nicht gefunden."
  printf '%s\n' "$packages"
}

rv_check_source() {
  local source_dir=$1 item
  for item in "${RUNTIME_ITEMS[@]}" config/race-vision.yml "systemd/$UNIT" tools/install-lib.sh; do
    [ -e "$source_dir/$item" ] || rv_fail "Quelle ist unvollständig, es fehlt: $item"
  done
}

# MediaMTX ist gemeinsame Infrastruktur: nur prüfen, nie installieren oder
# ändern. Race Vision braucht MediaMTX nicht auf diesem Rechner; die Prüfung der
# tatsächlich konfigurierten Quelle macht "race-vision check".
rv_mediamtx_note() {
  local version
  if [ ! -x "$MEDIAMTX_BIN" ]; then
    rv_info "MediaMTX: auf diesem Rechner nicht gefunden - in Ordnung, wenn Quelle und"
    rv_info "          Monitoring-Ziel auf einem anderen Rechner liegen (race-vision check)."
    return 0
  fi
  version=$("$MEDIAMTX_BIN" --version 2>/dev/null | grep -Eo '[0-9]+\.[0-9]+\.[0-9]+' | head -n1 || true)
  if [ -z "$version" ]; then
    rv_info "WARNUNG: MediaMTX-Version unter $MEDIAMTX_BIN nicht lesbar."
  elif [ "$(printf '%s\n%s\n' "$MIN_MEDIAMTX_VERSION" "$version" | sort -V | head -n1)" != "$MIN_MEDIAMTX_VERSION" ]; then
    rv_info "WARNUNG: lokales MediaMTX $version ist älter als $MIN_MEDIAMTX_VERSION."
    rv_info "         Race Vision aktualisiert MediaMTX nicht (gemeinsame Infrastruktur)."
  else
    rv_info "MediaMTX: lokal $version (Mindestversion $MIN_MEDIAMTX_VERSION erfüllt)"
  fi
}

# Laufzeitdateien aus einem Checkout in ein Zielverzeichnis kopieren, ohne
# Tests, Caches und Git-Daten; dazu BUILD mit der Herkunft.
rv_copy_runtime() {
  local source_dir=$1 target=$2 origin=$3 item commit branch dirty
  install -d -m 0755 "$target"
  for item in "${RUNTIME_ITEMS[@]}"; do
    tar --exclude='__pycache__' --exclude='*.pyc' --exclude='test_*.py' \
      -C "$source_dir" -cf - "$item" | tar -C "$target" -xf -
  done
  commit=$(git -C "$source_dir" rev-parse HEAD 2>/dev/null || true)
  branch=$(git -C "$source_dir" branch --show-current 2>/dev/null || true)
  dirty=false
  if [ -n "$(git -C "$source_dir" status --porcelain --untracked-files=no 2>/dev/null || true)" ]; then
    dirty=true
  fi
  printf '{"commit": "%s", "branch": "%s", "dirty": %s, "source": "%s", "installed_at": "%s"}\n' \
    "${commit:-unknown}" "$branch" "$dirty" "$origin" "$(date --iso-8601=seconds)" > "$target/BUILD"
  chmod 0755 "$target/race-vision" "$target/upgrade.sh" "$target/uninstall.sh"
  if [ "$RV_TEST_MODE" != 1 ]; then
    chown -R root:root "$target"
  fi
}

# Python-Umgebung unter TARGET/.venv. Ist REUSE_FROM angegeben und sind die
# Anforderungen unverändert, wird die bestehende Umgebung kopiert (torch neu zu
# laden kostet Minuten und rund 1 GB); sonst neu gebaut. Pfade in Skripten der
# Umgebung zeigen danach auf FINAL (das Ziel nach dem Austausch).
# An environment built for another python3 minor version (e.g. after a
# release upgrade of Ubuntu) is never reused: its packages are not importable.
rv_build_venv() {
  local target=$1 final=$2 reuse_from=${3:-} script venv_python
  local -a torch_packages
  rv_check_python "$target"
  if [ "$RV_TEST_MODE" = 1 ]; then
    [ -n "${RACE_VISION_TEST_VENV:-}" ] || rv_fail "RACE_VISION_TEST_VENV fehlt im Testmodus"
    ln -s "$RACE_VISION_TEST_VENV" "$target/.venv"
    return 0
  fi
  if [ -n "$reuse_from" ] && [ -f "$reuse_from/.venv/pyvenv.cfg" ]; then
    venv_python=$(sed -nE 's/^version(_info)? *= *([0-9]+\.[0-9]+).*/\2/p' "$reuse_from/.venv/pyvenv.cfg" | head -n1)
  fi
  if [ -n "$reuse_from" ] && [ -x "$reuse_from/.venv/bin/python" ] && \
     [ "${venv_python:-}" = "$(rv_python_version)" ] && \
     cmp -s "$reuse_from/requirements.txt" "$target/requirements.txt" && \
     cmp -s "$reuse_from/requirements-ocr.txt" "$target/requirements-ocr.txt"; then
    rv_info "Python-Anforderungen unverändert: bestehende Umgebung wird übernommen"
    cp -a -- "$reuse_from/.venv" "$target/.venv"
  else
    if [ -n "$reuse_from" ] && [ -n "${venv_python:-}" ] && [ "$venv_python" != "$(rv_python_version)" ]; then
      rv_info "Bestehende Umgebung gehört zu Python $venv_python, das System hat $(rv_python_version): wird neu gebaut"
    fi
    mapfile -t torch_packages < <(rv_torch_packages "$target")
    [ "${#torch_packages[@]}" -eq 2 ] || rv_fail "torch- und torchvision-Pin in $target/requirements*.txt nicht gefunden."
    python3 -m venv "$target/.venv"
    "$target/.venv/bin/python" -m pip install --disable-pip-version-check --quiet --upgrade pip
    "$target/.venv/bin/python" -m pip install --disable-pip-version-check \
      --index-url "$TORCH_INDEX" "${torch_packages[@]}"
    "$target/.venv/bin/python" -m pip install --disable-pip-version-check \
      -r "$target/requirements.txt" -r "$target/requirements-ocr.txt"
  fi
  "$target/.venv/bin/python" -m pip check
  if [ "$target" != "$final" ]; then
    while IFS= read -r script; do
      sed -i "s|$target|$final|g" "$script"
    done < <(grep -Il "$target" "$target"/.venv/bin/* 2>/dev/null || true)
  fi
  chown -R root:root "$target/.venv"
}

# Neue Laufzeit prüfen: Import und die vorhandene Betreiberkonfiguration mit
# dem neuen Code. Eine Konfiguration, die die neue Version nicht mehr versteht,
# wird gemeldet und nie still umgeschrieben.
rv_verify_runtime() {
  local target=$1
  PYTHONPATH="$target" "$target/.venv/bin/python" -c 'import racevision.live' || \
    rv_fail "Die neue Laufzeit lässt sich nicht importieren."
  # docTR is always installed (requirements-ocr.txt). Its opencv-python needs
  # libGL.so.1 from the apt package libgl1, which upgrade.sh does not install.
  PYTHONPATH="$target" "$target/.venv/bin/python" -c 'import doctr' || \
    rv_fail "docTR lässt sich in der neuen Laufzeit nicht importieren (Meldung oben). Fehlt libGL.so.1: sudo apt-get install libgl1, dann erneut starten."
  if [ -f "$CONFIG_FILE" ]; then
    PYTHONPATH="$target" "$target/.venv/bin/python" - "$CONFIG_FILE" <<'PY' || \
      rv_fail "Die vorhandene $CONFIG_FILE passt nicht zur neuen Version (siehe Meldung). Sie wurde nicht verändert; bitte anpassen (Vorlage: $target/config/race-vision.yml) und erneut starten."
import sys
from racevision.live_check import device_problem
from racevision.live_config import ConfigError, load
try:
    config = load(sys.argv[1])
except ConfigError as exc:
    print(f"Konfigurationsfehler: {exc}", file=sys.stderr)
    raise SystemExit(1)
problem = device_problem(config.analysis.device)
if problem:
    print(f"Konfigurationsfehler: analysis.device: {problem}", file=sys.stderr)
    raise SystemExit(1)
PY
  fi
}

# Status-URL der API aus der Betreiberkonfiguration (für die Prüfung nach dem
# Start); leer, wenn die API aus ist. Gebunden an eine bestimmte Adresse, wird
# genau diese gefragt, sonst die lokale.
rv_api_url() {
  PYTHONPATH="$INSTALL_DIR" "$INSTALL_DIR/.venv/bin/python" - "$CONFIG_FILE" <<'PY' 2>/dev/null || true
import sys
from racevision.live_config import api_status_url, load
print(api_status_url(load(sys.argv[1])))
PY
}
