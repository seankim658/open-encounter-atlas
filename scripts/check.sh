#!/usr/bin/env bash
# Run every check on the whole repository, or on chosen packages. Run with --help
# for usage.
# Step functions run through run_step, which shellcheck cannot follow.
# shellcheck disable=SC2329
set -uo pipefail

# ---- settings ---------------------------------------------------------------
# Name used for the log folder.
readonly PROJECT="atlas"
# Each package is a folder holding one of these manifests. The package's name is
# its folder's name.
readonly MANIFEST_GLOB="packages/*/*/pyproject.toml"
# The site, checked with its own tools, and the name --packages calls it by.
readonly SITE_DIR="site"
readonly SITE_NAME="site"
# Lines of a failed step's log shown in the terminal.
readonly TAIL_LINES=60
# -----------------------------------------------------------------------------

usage() {
    cat <<'EOF'
usage: bash scripts/check.sh [--parallel] [--packages a,b] [--help]

Run every check on the whole repository, or with --packages on chosen packages,
and print one line per step with the time it took. The steps are lint, format,
mypy, deps (declared versus imported dependencies), imports (architecture
rules), licenses (runtime dependencies only) and tests, then the site's
site-tools (Node and pnpm at the versions the site names), site-deps
(dependencies installed from its lock file), site-lint, site-types, site-tests,
site-build and site-licenses (packages the site ships only).

Every step runs even after one fails. A failed step prints the last lines of its
output, and every step's full output stays in the log folder named at the end.
Dependencies are used in locked mode, so a check never rewrites uv.lock or
site/pnpm-lock.yaml, and a stale lock fails the check. The site steps need Node
at the version site/.node-version names or later, and the pnpm version
site/package.json pins. The script exits 1 if any step failed and 2 on a
usage error. A local pass is never release evidence. Only CI's run counts.

options
  --parallel        run the tests with one worker per CPU
  --packages a,b    check only these packages, each named by its folder, such as
                    atlas-fetch, or site for the site. Lint, format, mypy, deps
                    and tests are narrowed to them. Imports and licenses still
                    run on everything. The site steps run only when site is
                    named. The tests of scripts/checks do not run. Packages that depend on
                    the named ones are not added, so a change to a shared package
                    can break a dependent that a scoped run never checks. A
                    scoped run is never a full check.
  -h, --help        show this help and exit
EOF
}

usage_error() {
    echo "check.sh: $1 Run bash scripts/check.sh --help for usage." >&2
    exit 2
}

parallel=0
scoped=0
packages_option=""
while (($# > 0)); do
    case "$1" in
    -h | --help)
        usage
        exit 0
        ;;
    --parallel)
        parallel=1
        ;;
    --packages | --packages=*)
        ((scoped == 0)) || usage_error "--packages is given twice."
        scoped=1
        if [[ "$1" == --packages=* ]]; then
            packages_option="${1#--packages=}"
        else
            (($# > 1)) || usage_error "--packages needs a comma-separated list of packages."
            packages_option="$2"
            shift
        fi
        ;;
    *)
        usage_error "unknown option $1."
        ;;
    esac
    shift
done

cd "$(dirname "$0")/.." || exit 1

# ---- discovery --------------------------------------------------------------
# workspace_folders holds each package's path at the same index as its name.
workspace_packages=()
workspace_folders=()
for manifest in $MANIFEST_GLOB; do
    [[ -f "$manifest" ]] || continue
    folder="${manifest%/*}"
    workspace_packages+=("${folder##*/}")
    workspace_folders+=("$folder")
done
has_site=0
[[ -f "$SITE_DIR/package.json" ]] && has_site=1

package_folder() {
    local index
    for index in "${!workspace_packages[@]}"; do
        if [[ "${workspace_packages[$index]}" == "$1" ]]; then
            echo "${workspace_folders[$index]}"
            return 0
        fi
    done
    return 1
}

contains() {
    local wanted="$1" candidate
    shift
    for candidate in "$@"; do
        [[ "$candidate" == "$wanted" ]] && return 0
    done
    return 1
}

# join_comma A B... prints its arguments separated by a comma and a space.
join_comma() {
    local IFS=","
    local text="$*"
    echo "${text//,/, }"
}

refuse_packages() {
    local names=(${workspace_packages[@]+"${workspace_packages[@]}"})
    ((has_site == 1)) && names+=("$SITE_NAME")
    usage_error "$1 Packages: $(join_comma ${names[@]+"${names[@]}"})."
}

# choose_packages reads --packages into chosen, in the order given, with repeats
# dropped. It refuses an empty list, an empty name and an unknown name.
choose_packages() {
    local name names
    chosen=()
    [[ -n "$packages_option" ]] || refuse_packages "--packages needs at least one package."
    IFS="," read -r -a names <<<"$packages_option"
    for name in ${names[@]+"${names[@]}"}; do
        [[ -n "$name" ]] || refuse_packages "--packages $packages_option holds an empty name."
        if [[ "$name" == "$SITE_NAME" ]] && ((has_site == 1)); then
            contains "$name" ${chosen[@]+"${chosen[@]}"} || chosen+=("$name")
            continue
        fi
        contains "$name" ${workspace_packages[@]+"${workspace_packages[@]}"} ||
            refuse_packages "$name is not a package."
        contains "$name" ${chosen[@]+"${chosen[@]}"} || chosen+=("$name")
    done
    ((${#chosen[@]} > 0)) || refuse_packages "--packages needs at least one package."
}

has_test_files() {
    [[ -n "$(find "$1" -name 'test_*.py' -not -path '*/__pycache__/*' | head -n 1)" ]]
}

chosen=()
skipped=()
package_paths=()
test_paths=()
check_site=$has_site
if ((scoped == 1)); then
    choose_packages
    contains "$SITE_NAME" "${chosen[@]}" || check_site=0
    for name in "${chosen[@]}"; do
        [[ "$name" == "$SITE_NAME" ]] && continue
        folder="$(package_folder "$name")"
        package_paths+=("$folder")
        has_test_files "$folder" && test_paths+=("$folder")
    done
    for name in ${workspace_packages[@]+"${workspace_packages[@]}"}; do
        contains "$name" "${chosen[@]}" || skipped+=("$name")
    done
    ((has_site == 1 && check_site == 0)) && skipped+=("$SITE_NAME")
fi

# ---- step runner ------------------------------------------------------------
# bash's time keyword reports elapsed seconds to two decimals, even in bash 3.2.
TIMEFORMAT='%2R'
# macOS sets TMPDIR with a trailing slash, so drop it before adding the name.
temp_root="${TMPDIR:-/tmp}"
log_dir="$(mktemp -d "${temp_root%/}/$PROJECT-check.XXXXXX")"
failed=()

# A scoped run marks every step line, so its output can never pass for a full run.
narrowed_note=""
whole_note=""
if ((scoped == 1)); then
    narrowed_note="[packages: $(join_comma "${chosen[@]}")]"
    whole_note="(whole workspace)"
fi

# run_step NAME NOTE COMMAND... runs COMMAND, logging its output to NAME.log and its
# elapsed time to NAME.time. A NOTE that is not empty ends the step's line.
run_step() {
    local name="$1"
    local note="$2"
    shift 2
    local log="$log_dir/$name.log"
    local timing="$log_dir/$name.time"
    local status elapsed
    { time "$@" >"$log" 2>&1; } 2>"$timing"
    status=$?
    elapsed="$(<"$timing")"
    if ((status == 0)); then
        echo "PASS  $name  $elapsed s${note:+  $note}"
        return 0
    fi
    echo "FAIL  $name  $elapsed s${note:+  $note}"
    tail -n "$TAIL_LINES" "$log" | sed 's/^/      /'
    failed+=("$name")
    return 1
}

# ---- steps ------------------------------------------------------------------
# Each step function takes the paths to check. A full run passes ".", except to
# a tool that works one package at a time, which gets every package folder. Every
# tool runs through uv in locked mode with every workspace package installed.

in_env() { uv run --locked --all-packages "$@"; }

lint() { in_env ruff check --output-format concise "$@"; }
format_check() { in_env ruff format --check "$@"; }

# A full run passes ".", which means "use the configured paths".
type_check() {
    if [[ "$*" == "." ]]; then in_env mypy; else in_env mypy "$@"; fi
}

# deptry reads the pyproject.toml in its working directory, so it runs inside
# each package and checks that package against its own dependencies.
dependency_check() {
    local status=0 package
    for package in "$@"; do
        echo "== $package"
        (cd "$package" && in_env deptry src --extend-exclude '.*/tests/') || status=1
    done
    return "$status"
}

import_contracts() {
    local contracts="$log_dir/importlinter.ini"
    in_env python scripts/checks/import_contracts.py "$contracts" &&
        in_env lint-imports --no-logo --no-cache "$contracts"
}

# Only runtime dependencies ship, so dependency groups are left out.
licenses() {
    uv export --locked --all-packages --no-default-groups --no-emit-workspace \
        --no-hashes --no-header --no-annotate |
        in_env python scripts/checks/license_check.py
}

run_test_command() { in_env pytest "$@"; }

test_options=(-q -rs)
if ((parallel == 1)); then
    test_options+=(-n auto --dist loadscope)
fi

# ---- site steps -------------------------------------------------------------
# The site's tools run through pnpm from inside its folder, where corepack finds
# the pnpm version package.json pins. Installing from the lock file first fails
# on a stale lock and never rewrites it.

in_site() { (cd "$SITE_DIR" && pnpm "$@"); }

# pnpm is itself a Node program, so without Node on PATH it fails with only
# "env: node: No such file or directory". Naming each missing tool here says
# what to install before any pnpm command runs.
site_tools() {
    local wanted_node have_node wanted_pnpm have_pnpm
    wanted_node="$(<"$SITE_DIR/.node-version")"
    if ! command -v node >/dev/null; then
        echo "the site needs Node $wanted_node or later on PATH, and no node command was found."
        echo "Install Node, or add the folder that holds it to PATH in this shell."
        return 1
    fi
    have_node="$(node --version)"
    have_node="${have_node#v}"
    if ((${have_node%%.*} < wanted_node)); then
        echo "the site needs Node $wanted_node or later, and node is $have_node"
        return 1
    fi
    wanted_pnpm="$(site_pnpm_pin)" || return 1
    if ! command -v pnpm >/dev/null; then
        echo "the site needs pnpm $wanted_pnpm on PATH, and no pnpm command was found."
        echo "Install pnpm $wanted_pnpm, or enable it through corepack where Node includes it."
        return 1
    fi
    have_pnpm="$(in_site --version)" || return 1
    if [[ "$have_pnpm" != "$wanted_pnpm" ]]; then
        echo "the site's lock file is written by pnpm $wanted_pnpm, the version site/package.json pins, and pnpm is $have_pnpm"
        return 1
    fi
    echo "Node $have_node, pnpm $have_pnpm"
}

# Print the pnpm version the site's packageManager field pins, such as 10.33.4.
site_pnpm_pin() {
    local pin
    pin="$(sed -n 's/^[[:space:]]*"packageManager":[[:space:]]*"pnpm@\([^"+]*\).*/\1/p' "$SITE_DIR/package.json")"
    if [[ -z "$pin" ]]; then
        echo "site/package.json must pin pnpm in its packageManager field, as pnpm@10.33.4" >&2
        return 1
    fi
    echo "$pin"
}

site_dependencies() { in_site install --frozen-lockfile; }
site_lint() { in_site run lint; }
site_types() { in_site run check; }
site_tests() { in_site run test; }
# The site is built against one data address, so the build needs one. The
# check builds against the public data domain unless PUBLIC_DATA_URL names another.
site_build() { PUBLIC_DATA_URL="${PUBLIC_DATA_URL:-https://data.openencounteratlas.com/}" in_site run build; }

# Only the packages the site ships reach visitors, so build tools are left out.
site_licenses() {
    in_site licenses list --prod --no-optional --json |
        PYTHONPATH=scripts in_env python -m checks.site_license_check
}

run_site_steps() {
    local note=""
    ((scoped == 1)) && note="$narrowed_note"
    if ! run_step site-tools "$note" site_tools; then
        echo "SKIP  the other site steps, since the site's tools are missing"
        return
    fi
    if ! run_step site-deps "$note" site_dependencies; then
        echo "SKIP  the other site steps, since the site's dependencies did not install"
        return
    fi
    run_step site-lint "$note" site_lint
    run_step site-types "$note" site_types
    run_step site-tests "$note" site_tests
    run_step site-build "$note" site_build
    run_step site-licenses "$note" site_licenses
}

run_scoped_steps() {
    if ((${#package_paths[@]} == 0)); then
        echo "SKIP  lint, format, mypy and deps  no Python package was chosen  $narrowed_note"
        return
    fi
    run_step lint "$narrowed_note" lint "${package_paths[@]}"
    run_step format "$narrowed_note" format_check "${package_paths[@]}"
    run_step mypy "$narrowed_note" type_check "${package_paths[@]}"
    run_step deps "$narrowed_note" dependency_check "${package_paths[@]}"
}

run_full_steps() {
    run_step lint "" lint .
    run_step format "" format_check .
    run_step mypy "" type_check .
    run_step deps "" dependency_check ${workspace_folders[@]+"${workspace_folders[@]}"}
}

run_tests() {
    if ((scoped == 1 && ${#test_paths[@]} == 0)); then
        echo "SKIP  tests  none of the chosen packages has a test file  $narrowed_note"
    elif run_step tests "$narrowed_note" run_test_command \
        ${test_options[@]+"${test_options[@]}"} ${test_paths[@]+"${test_paths[@]}"}; then
        tail -n 1 "$log_dir/tests.log" | sed 's/^/      /'
        skip_reasons "$log_dir/tests.log"
    fi
}

# Print each reason tests skipped for, with its count, most first, so a missing
# fixture never hides inside a passing run. This reads pytest's -rs lines, which
# look like "SKIPPED [3] path: reason".
skip_reasons() {
    awk 'match($0, /^SKIPPED \[[0-9]+\] [^ ]+: /) {
        count[substr($0, RLENGTH + 1)] += substr($0, 10) + 0
    }
    END { for (reason in count) printf "%d\t%s\n", count[reason], reason }' "$1" |
        sort -t "$(printf '\t')" -k1,1nr -k2 |
        awk -F '\t' '{ printf "      %d skipped: %s\n", $1, $2 }'
}

run_steps() {
    if ((scoped == 1)); then
        run_scoped_steps
    else
        run_full_steps
    fi
    run_step imports "$whole_note" import_contracts
    run_step licenses "$whole_note" licenses
    run_tests
    ((check_site == 1)) && run_site_steps
    return 0
}

# ---- summary ----------------------------------------------------------------
# time reports on the group's standard error, which goes to total.time. The steps'
# own standard error is passed through on fd 3, so nothing they print is lost.
total_time="$log_dir/total.time"
{ time run_steps 2>&3; } 3>&2 2>"$total_time"

echo
echo "Total  $(<"$total_time") s"
echo "Logs: $log_dir"
status=0
if ((${#failed[@]} > 0)); then
    echo "Failed: ${failed[*]}"
    status=1
elif ((scoped == 1)); then
    echo "All checks in this scoped run passed"
else
    echo "All checks passed"
fi
if ((scoped == 1)); then
    echo "SCOPED RUN, not a full check"
    echo "  Covered: $(join_comma "${chosen[@]}")"
    if ((${#skipped[@]} > 0)); then
        echo "  Skipped: $(join_comma "${skipped[@]}")"
    else
        echo "  Skipped: none"
    fi
    echo "  Not run: tests of scripts/checks"
fi
exit "$status"
