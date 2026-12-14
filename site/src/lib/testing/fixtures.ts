/**
 * Serve the published fixture files to the site's tests.
 *
 * The fixtures are the files the pipeline publishes for 2026-11-27 to
 * 2026-11-30, so tests read exactly what the live site would.
 */

import { readFile } from 'node:fs/promises';
import path from 'node:path';
import type { Fetcher } from '#lib/data/fetch-file.js';
import type { OkEntry, PublishIndex } from '#lib/data/publish-index.js';

export const FIXTURE_BASE = new URL('https://data.example.test/');
export const PUBLISHED_FIXTURES = path.resolve(import.meta.dirname, '../../../fixtures/published');

/** The fixture date with advisory events, the Charlotte encounter's date. */
export const EVENT_DATE = '2026-11-29';
/** A fixture date whose release held no advisory events. */
export const QUIET_DATE = '2026-11-28';
/** A fixture date whose release could not be used. */
export const FAILED_DATE = '2026-11-27';
/** A fixture date with no release. */
export const MISSING_DATE = '2026-11-30';

/** Return the entry INDEX lists for DATE, failing unless the date has files. */
export function okEntryOf(index: PublishIndex, date: string = EVENT_DATE): OkEntry {
	const entry = index.entries.find((each) => each.date === date);
	if (entry?.source_status !== 'ok') {
		throw new Error(`the fixture index must list ${date} with files`);
	}
	return entry;
}

/** Read PATH, a published path such as index.json, from the fixtures. */
export async function readFixture(publishedPath: string): Promise<Uint8Array<ArrayBuffer>> {
	const bytes = await readFile(path.join(PUBLISHED_FIXTURES, publishedPath));
	return new Uint8Array(bytes);
}

/** Read the fixture index as parsed JSON. */
export async function readFixtureIndex(): Promise<unknown> {
	const bytes = await readFixture('index.json');
	return JSON.parse(new TextDecoder().decode(bytes)) as unknown;
}

/**
 * Return a fetcher that serves the fixtures under FIXTURE_BASE, answering 404
 * for anything else. OVERRIDES replaces the bytes of the paths it names.
 */
export function fixtureFetcher(overrides: Record<string, Uint8Array<ArrayBuffer>> = {}): Fetcher {
	return async (input: URL) => {
		if (!input.href.startsWith(FIXTURE_BASE.href)) {
			return new Response(null, { status: 404, statusText: 'Not Found' });
		}
		const publishedPath = input.href.slice(FIXTURE_BASE.href.length);
		const override = overrides[publishedPath];
		if (override !== undefined) {
			return new Response(override);
		}
		try {
			return new Response(await readFixture(publishedPath));
		} catch {
			return new Response(null, { status: 404, statusText: 'Not Found' });
		}
	};
}
