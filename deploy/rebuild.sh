#!/usr/bin/env bash
# Rebuild named dates with extract, then ra, then publish, as the nightly run
# builds dates: as the atlas user, with each stage's own settings and limits.
# Run it as root once install.sh has installed the checkout's code. Each date
# is YYYY-MM-DD or an inclusive range START..END. The stages run in the
# background, so the rebuild carries on after you log out, and each one runs
# whether the one before it succeeded or not, since it builds only the dates
# the one before it has built.
#
# --from ra or --from publish starts the chain at that stage, for a change
# that leaves the stages before it as they are. Those stages' files must
# already be built for the dates.
set -euo pipefail

CONFIG_DIR=/etc/open-encounter-atlas
DATES_FILE="$CONFIG_DIR/rebuild.env"
UNIT_DIR=/etc/systemd/system
STAGES=(extract ra publish)
UNITS=(atlas-rebuild-extract.service atlas-rebuild-ra.service atlas-rebuild-publish.service)
DATE='[0-9]{4}-[0-9]{2}-[0-9]{2}'

fail() {
  echo "rebuild.sh: $1" >&2
  exit 1
}

# The index in STAGES of the stage named after --from, or 0 without it.
first_stage() {
  local index
  for index in "${!STAGES[@]}"; do
    if [[ ${STAGES[index]} == "$1" ]]; then
      echo "$index"
      return
    fi
  done
  fail "--from must name extract, ra or publish, got '$1'."
}

check_dates() {
  (($# > 0)) || fail "name the dates to rebuild, such as 2026-11-27..2026-12-12 or 2026-11-29 2026-12-06."
  local argument
  for argument in "$@"; do
    [[ $argument =~ ^$DATE(\.\.$DATE)?$ ]] ||
      fail "each date must be YYYY-MM-DD or START..END, got '$argument'."
  done
}

check_host() {
  [[ $EUID -eq 0 ]] || fail "run it as root, such as with sudo."
  local unit
  for unit in "${UNITS[@]}"; do
    [[ -f $UNIT_DIR/$unit ]] || fail "$unit is not installed. Run deploy/install.sh first."
    if is_running "$unit"; then
      fail "a rebuild is still running, as $unit is. Wait for it to finish, or stop it."
    fi
  done
}

# A oneshot unit is activating while it runs, and a unit waiting its turn in
# the chain has a start job queued but is still inactive.
is_running() {
  local state
  state=$(systemctl show --property=ActiveState --value "$1")
  [[ $state == active || $state == activating || $state == deactivating ]] ||
    [[ -n $(systemctl list-jobs --no-legend "$1") ]]
}

write_dates() {
  (
    umask 077
    {
      echo "# Written by deploy/rebuild.sh for the rebuild it last started."
      echo "ATLAS_REBUILD_DATES=\"$*\""
    } >"$DATES_FILE"
  )
}

FIRST=0
if [[ ${1-} == --from ]]; then
  (($# >= 2)) || fail "--from must name extract, ra or publish."
  FIRST=$(first_stage "$2")
  shift 2
fi
check_dates "$@"
check_host
write_dates "$@"
systemctl start --no-block "${UNITS[FIRST]}"
echo "Started rebuilding $* from ${STAGES[FIRST]}."
echo "Follow it with: journalctl -u 'atlas-rebuild-*' -f"
echo "Check it with: systemctl status ${UNITS[*]} --no-pager"
