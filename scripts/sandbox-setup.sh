#!/usr/bin/env bash
# Set up a disposable Linux sandbox to build and test this repository.
#
# Install the uv version the root pyproject requires, a Python matching
# .python-version, and every workspace package from uv.lock without changing it.
# With --check, run scripts/check.sh afterwards with every argument after
# --check. It replaces system files, so run it only as root in a throwaway
# sandbox, never on a workstation. Running it again is safe.
set -euo pipefail

cd "$(dirname "$0")/.."

fail() {
    echo "sandbox-setup: $1" >&2
    exit 1
}

require_disposable_linux() {
    if [[ "$EUID" -ne 0 ]]; then
        fail "the setup replaces system files, so it runs as root, not as user $EUID"
    fi
    if [[ "$(uname -s)" != "Linux" ]]; then
        fail "the setup is for a Linux sandbox, and this system is $(uname -s)"
    fi
}

# Install uv from PyPI at the version [tool.uv] required-version allows, and make
# it the uv first on PATH. pip does nothing when the installed uv already fits.
install_toolchain() {
    local required installed on_path
    required="$(python3 -c 'import tomllib
with open("pyproject.toml", "rb") as file:
    print(tomllib.load(file)["tool"]["uv"]["required-version"])')"
    python3 -m pip install --quiet --root-user-action=ignore --break-system-packages \
        "uv${required}"
    installed="$(python3 -c 'import uv; print(uv.find_uv_bin())')"
    on_path="$(command -v uv || true)"
    [[ -n "$on_path" ]] || fail "pip installed uv at $installed, which is not on PATH ($PATH)"
    if [[ "$(readlink -f "$on_path")" != "$(readlink -f "$installed")" ]]; then
        ln -sf "$installed" "$on_path"
    fi
    echo "uv: $(uv --version), meeting required-version $required"
}

# Use an installed Python that matches .python-version, and download one only
# when none is installed.
install_python() {
    local wanted
    wanted="$(<.python-version)"
    if ! uv python find "$wanted" >/dev/null 2>&1; then
        uv python install "$wanted" ||
            fail "no Python $wanted is installed and uv could not download one"
    fi
    echo "python: $(uv python find "$wanted"), matching .python-version $wanted"
}

install_dependencies() {
    [[ -f uv.lock ]] || fail "uv.lock is missing, so there is no locked set of dependencies to install"
    uv sync --locked --all-packages --quiet
    echo "dependencies: every workspace package synced from uv.lock"
}

check=0
check_arguments=()
while (($# > 0)); do
    case "$1" in
    --check)
        check=1
        shift
        check_arguments=("$@")
        break
        ;;
    *) fail "unknown option $1, the only option is --check [ARGS]" ;;
    esac
done

require_disposable_linux
install_toolchain
install_python
install_dependencies
if ((check == 1)); then
    echo
    exec bash scripts/check.sh ${check_arguments[@]+"${check_arguments[@]}"}
fi
echo
echo "Run every check in one command with"
echo "  bash scripts/sandbox-setup.sh --check"
