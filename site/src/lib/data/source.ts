/**
 * Where the site reads published data from.
 *
 * The site is built against one data address, the public bucket's domain
 * for the live site or a local copy of staging for review, so the same
 * pages replay either.
 */

export const DATA_URL_SETTING = 'PUBLIC_DATA_URL';

export class DataSourceError extends Error {
	override name = 'DataSourceError';
}

/**
 * Read an address setting, an absolute http or https URL, as a folder URL
 * ending in a slash. NAME is the setting's name, for its error messages.
 */
export function dataBaseUrl(setting: string | undefined, name = DATA_URL_SETTING): URL {
	const value = setting?.trim() ?? '';
	if (value === '') {
		throw new DataSourceError(`${name} must name the data address, but it is empty`);
	}
	let url: URL;
	try {
		url = new URL(value);
	} catch {
		throw new DataSourceError(`${name} must be an absolute URL, got ${value}`);
	}
	if (url.protocol !== 'https:' && url.protocol !== 'http:') {
		throw new DataSourceError(`${name} must use http or https, got ${value}`);
	}
	if (url.search !== '' || url.hash !== '') {
		throw new DataSourceError(`${name} must not carry a query or fragment, got ${value}`);
	}
	if (!url.pathname.endsWith('/')) {
		url.pathname += '/';
	}
	return url;
}

/** Return the URL of PATH, a published path such as index.json, under the data address BASE. */
export function dataFileUrl(base: URL, path: string): URL {
	if (path === '' || path.startsWith('/') || path.split('/').includes('..')) {
		throw new DataSourceError(
			`a published path must be relative and stay under the data address, got ${path}`
		);
	}
	return new URL(path, base);
}
