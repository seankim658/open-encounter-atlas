/**
 * Where the map's basemap lives, and the record that names its tiles.
 *
 * The basemap sits under basemap/ in the public bucket, beside a record
 * naming the current tiles file and the credit it needs. A local review of
 * staging can read it from the live bucket instead, since it is never
 * staged.
 */

import * as v from 'valibot';
import type { Fetcher } from '#lib/data/fetch-file.js';
import { dataBaseUrl } from '#lib/data/source.js';

export const BASEMAP_URL_SETTING = 'PUBLIC_BASEMAP_URL';
const RECORD_NAME = 'basemap.json';

export class BasemapError extends Error {
	override name = 'BasemapError';
}

export interface Basemap {
	tilesUrl: URL;
	attribution: string;
}

const RecordSchema = v.object({
	tiles: v.pipe(
		v.string('must be a string'),
		v.regex(/^[A-Za-z0-9][A-Za-z0-9._-]*$/, 'must be a file name')
	),
	attribution: v.pipe(v.string('must be a string'), v.nonEmpty('must not be empty'))
});

/**
 * Read the basemap setting as a folder URL, or the basemap/ folder under the
 * data address DATA_BASE when the setting is empty.
 */
export function basemapBaseUrl(setting: string | undefined, dataBase: URL): URL {
	if (setting === undefined || setting.trim() === '') {
		return new URL('basemap/', dataBase);
	}
	return dataBaseUrl(setting, BASEMAP_URL_SETTING);
}

/** Check TEXT, the record fetched from URL, and return the basemap it names under BASE. */
export function parseBasemapRecord(text: string, base: URL, url: URL): Basemap {
	let document: unknown;
	try {
		document = JSON.parse(text);
	} catch (error) {
		throw new BasemapError(`${url.href} must be JSON, but it does not parse`, { cause: error });
	}
	const result = v.safeParse(RecordSchema, document);
	if (!result.success) {
		const problems = result.issues.map((issue) => describeIssue(issue)).join('; ');
		throw new BasemapError(`${url.href} is not a usable basemap record: ${problems}`);
	}
	const record = result.output;
	return {
		tilesUrl: new URL(record.tiles, base),
		attribution: record.attribution
	};
}

/** Fetch the basemap record under BASE and return the basemap it names. */
export async function fetchBasemap(fetcher: Fetcher, base: URL): Promise<Basemap> {
	const url = new URL(RECORD_NAME, base);
	let response: Response;
	try {
		response = await fetcher(url);
	} catch (error) {
		throw new BasemapError(`cannot reach the basemap record at ${url.href}`, { cause: error });
	}
	if (!response.ok) {
		throw new BasemapError(
			`the basemap record at ${url.href} must exist, but the server answered ${String(response.status)}`
		);
	}
	return parseBasemapRecord(await response.text(), base, url);
}

function describeIssue(issue: v.BaseIssue<unknown>): string {
	const where = v.getDotPath(issue) ?? 'the record';
	if (issue.input === undefined) {
		return `${where} is missing`;
	}
	return `${where} ${issue.message}, got ${JSON.stringify(issue.input)}`;
}
