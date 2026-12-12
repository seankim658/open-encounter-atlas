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

/** Read the data address, an absolute http or https URL, as a folder URL ending in a slash. */
export function dataBaseUrl(setting: string | undefined): URL {
	const value = setting?.trim() ?? '';
	if (value === '') {
		throw new DataSourceError(`${DATA_URL_SETTING} must name the data address, but it is empty`);
	}
	let url: URL;
	try {
		url = new URL(value);
	} catch {
		throw new DataSourceError(`${DATA_URL_SETTING} must be an absolute URL, got ${value}`);
	}
	if (url.protocol !== 'https:' && url.protocol !== 'http:') {
		throw new DataSourceError(`${DATA_URL_SETTING} must use http or https, got ${value}`);
	}
	if (url.search !== '' || url.hash !== '') {
		throw new DataSourceError(
			`${DATA_URL_SETTING} must not carry a query or fragment, got ${value}`
		);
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
