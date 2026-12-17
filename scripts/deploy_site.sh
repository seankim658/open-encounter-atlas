#!/usr/bin/env bash
#
# Deploy the website to Cloudflare from a clean checkout of main.
#
# The site is built from the commit main points at, in a fresh copy of the
# repository. Local settings such as site/.env and any file git does not track
# never reach the live site. The site's checks run in that copy, the build reads
# the public bucket, and wrangler uploads only once both have passed. A failure
# at any step uploads nothing, so the live site stays as it was.
#
# Sign in to Cloudflare once before the first deploy.
#   pnpm --dir site exec wrangler login
#
# Usage
#   bash scripts/deploy_site.sh            check, build and deploy
#   bash scripts/deploy_site.sh --dry-run  check and build, then stop before uploading

set -euo pipefail

DATA_URL="https://data.openencounteratlas.com/"
BRANCH="main"

refuse() {
	echo "deploy_site: $1" >&2
	exit 1
}

step() {
	printf '\n==> %s\n' "$1"
}

parse_args() {
	DRY_RUN=0
	while (($#)); do
		case "$1" in
		--dry-run) DRY_RUN=1 ;;
		-h | --help)
			sed -n '3,17p' "$0" | sed 's/^# \{0,1\}//'
			exit 0
			;;
		*) refuse "unknown option '$1', try --help" ;;
		esac
		shift
	done
}

# Refuse a checkout on another branch or with changes no commit holds, since
# the deploy would not be the code the person running it is looking at.
check_checkout() {
	local branch
	branch=$(git -C "$ROOT" symbolic-ref --short -q HEAD || true)
	[[ "$branch" == "$BRANCH" ]] ||
		refuse "the site deploys only from $BRANCH, but the checkout is on ${branch:-a detached HEAD}"
	[[ -z "$(git -C "$ROOT" status --porcelain)" ]] ||
		refuse "the checkout has changes no commit holds, so commit or stash them first"
}

make_copy() {
	COPY=$(mktemp -d)
	trap remove_copy EXIT
	git -C "$ROOT" worktree add --detach --quiet "$COPY" HEAD
}

remove_copy() {
	git -C "$ROOT" worktree remove --force "$COPY" 2>/dev/null || rm -rf "$COPY"
}

check_and_build() {
	cd "$COPY/site"
	step "Installing the site's packages from the lock file"
	pnpm install --frozen-lockfile
	step "Running the site's checks"
	pnpm run lint
	pnpm run check
	pnpm test
	step "Building against $DATA_URL"
	env -u ATLAS_LOCAL_DATA PUBLIC_DATA_URL="$DATA_URL" PUBLIC_BASEMAP_URL="" pnpm build
	[[ -f build/index.html ]] || refuse "the build wrote no build/index.html"
	grep -rqF "$DATA_URL" build/_app ||
		refuse "the build does not read $DATA_URL, so it would show no data"
}

deploy() {
	local commit="$1"
	local -a flags=(--message "$BRANCH at $commit")
	((DRY_RUN)) && flags+=(--dry-run)
	step "Deploying $BRANCH at $commit"
	WRANGLER_SEND_METRICS=false pnpm exec wrangler deploy "${flags[@]}"
}

main() {
	parse_args "$@"
	ROOT=$(git rev-parse --show-toplevel)
	check_checkout
	local commit
	commit=$(git -C "$ROOT" rev-parse --short HEAD)
	make_copy
	check_and_build
	deploy "$commit"
	if ((DRY_RUN)); then
		printf '\nChecked and built %s at %s. Nothing was uploaded.\n' "$BRANCH" "$commit"
	else
		printf '\nDeployed %s at %s to https://openencounteratlas.com\n' "$BRANCH" "$commit"
	fi
}

main "$@"
