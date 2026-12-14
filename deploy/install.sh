#!/usr/bin/env bash
# Install or update Open Encounter Atlas's nightly jobs from the checkout at
# /opt/open-encounter-atlas. Run it as root after every update of the checkout,
# which may belong to root or to the user who cloned it. The jobs run as the
# atlas user, which can read the code but not change it.
set -euo pipefail

INSTALL_DIR=/opt/open-encounter-atlas
CONFIG_DIR=/etc/open-encounter-atlas
INSTALL_ENV_FILE="$CONFIG_DIR/install.env"
STATE_DIR=/var/lib/open-encounter-atlas
SCRATCH_DIR=/var/cache/open-encounter-atlas
# The settings install.env holds, which a stage's own settings file leaves out.
INSTALL_SETTINGS='^(ATLAS_GIT_COMMIT|ATLAS_SCRATCH_DIR|ATLAS_BATCH_LOCK_FILE)='
SERVICE_USER=atlas
UNIT_DIR=/etc/systemd/system
STAGES=(fetch extract ra publish)
UNITS=(
  atlas-fetch.service atlas-fetch.timer atlas-extract.service atlas-ra.service
  atlas-publish.service atlas-rebuild-extract.service atlas-rebuild-ra.service
  atlas-rebuild-publish.service
)
TIMERS=(atlas-fetch.timer)

fail() {
  echo "install.sh: $1" >&2
  exit 1
}

# Git refuses to work as root in a checkout another user owns unless told to
# trust it, so every git command here trusts this checkout alone.
repo_git() {
  git -c safe.directory="$REPO" -C "$REPO" "$@"
}

check_host() {
  [[ $EUID -eq 0 ]] || fail "run it as root, such as with sudo."
  [[ $REPO == "$INSTALL_DIR" ]] || fail "run it from the checkout at $INSTALL_DIR, not $REPO."
  command -v uv >/dev/null ||
    fail "root cannot find uv. Install it where root can run it, as deploy/README.md describes."
  local changes
  changes=$(repo_git status --porcelain) || fail "git cannot read the checkout at $REPO."
  [[ -z $changes ]] ||
    fail "the checkout has uncommitted changes, so no commit describes the code. Commit them first."
}

ensure_user() {
  if ! id -u "$SERVICE_USER" >/dev/null 2>&1; then
    useradd --system --no-create-home --home-dir /nonexistent \
      --shell /usr/sbin/nologin "$SERVICE_USER"
    echo "Created the $SERVICE_USER user."
  fi
}

# Give each stage a settings file of its own, readable by root only. systemd
# reads it before the stage starts as the atlas user.
ensure_env_files() {
  install -d -m 0700 "$CONFIG_DIR"
  local stage file
  local created=()
  for stage in "${STAGES[@]}"; do
    file="$CONFIG_DIR/$stage.env"
    [[ -f $file ]] && continue
    (
      umask 077
      sed -E "s/$INSTALL_SETTINGS/# Set by install.env. &/" "$REPO/.env.example" >"$file"
    )
    created+=("$file")
  done
  if ((${#created[@]} > 0)); then
    fail "wrote ${created[*]} from .env.example. Fill in the settings, then run this again."
  fi
}

sync_environment() {
  # Use only a Python uv keeps under the checkout, where the atlas user can
  # read it, never one in root's home folder.
  UV_PYTHON_INSTALL_DIR="$REPO/.python" \
    uv sync --project "$REPO" --locked --all-packages --no-dev --managed-python
}

write_install_settings() {
  # Read after each stage's settings file, so these always win.
  local commit
  commit=$(repo_git rev-parse HEAD)
  (
    umask 077
    {
      echo "# Written by deploy/install.sh. Edit a stage's own .env file instead."
      echo "ATLAS_GIT_COMMIT=$commit"
      echo "ATLAS_SCRATCH_DIR=$SCRATCH_DIR"
      echo "ATLAS_BATCH_LOCK_FILE=$STATE_DIR/batch.lock"
    } >"$INSTALL_ENV_FILE"
  )
  echo "Recorded commit $commit."
}

install_units() {
  local unit
  for unit in "${UNITS[@]}"; do
    install -m 0644 "$REPO/deploy/systemd/$unit" "$UNIT_DIR/$unit"
  done
  systemctl daemon-reload
  systemctl enable --now "${TIMERS[@]}"
  systemctl list-timers --no-pager "${TIMERS[@]}"
}

REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
check_host
ensure_user
ensure_env_files
sync_environment
write_install_settings
install_units
