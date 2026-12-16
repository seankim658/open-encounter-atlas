/**
 * Links to the adsb.lol archive a date was built from, on GitHub.
 *
 * A link loads nothing until a reader follows it, so the site still loads
 * only from its own host and the public bucket.
 */

const GITHUB = 'https://github.com/';
const REPOSITORY = /^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/;

export class UpstreamLinkError extends Error {
	override name = 'UpstreamLinkError';
}

/** Return the GitHub page of REPOSITORY, named as owner/name. */
export function repositoryUrl(repository: string): URL {
	if (!REPOSITORY.test(repository)) {
		throw new UpstreamLinkError(`a source repository must be owner/name, got ${repository}`);
	}
	return new URL(repository, GITHUB);
}

/** Return the GitHub page of RELEASE, a tag of REPOSITORY. */
export function releaseUrl(repository: string, release: string): URL {
	const url = repositoryUrl(repository);
	url.pathname += `/releases/tag/${encodeURIComponent(release)}`;
	return url;
}
