import { describe, expect, it } from 'vitest';
import {
	EVENT_DATE,
	FAILED_DATE,
	MISSING_DATE,
	okEntryOf,
	QUIET_DATE,
	readFixtureIndex
} from '#lib/testing/fixtures.js';
import { PublishedDataError } from './errors';
import { fileOfKind, latestDateWithFiles, parsePublishIndex } from './publish-index';

async function fixtureIndex(): Promise<Record<string, unknown>> {
	return (await readFixtureIndex()) as Record<string, unknown>;
}

/** Return the fixture index listing only the date with events, as its first entry. */
async function eventDateIndex(): Promise<Record<string, unknown>> {
	const raw = await fixtureIndex();
	raw.entries = (raw.entries as { date: string }[]).filter((entry) => entry.date === EVENT_DATE);
	return raw;
}

function missingEntry(date: string): Record<string, unknown> {
	return {
		date,
		layer: 'ra',
		source_status: 'missing',
		source_repository: null,
		source_release: null,
		config_sha256: null,
		pipeline_version: null,
		files: []
	};
}

describe('parsePublishIndex', () => {
	it('reads the published fixture index', async () => {
		const index = parsePublishIndex(await fixtureIndex());

		expect(index.generated_at.toISOString()).toBe('2026-12-01T06:17:00.000Z');
		expect(index.data_dictionary).toBe('data-dictionary.md');
		expect(index.entries.map((entry) => [entry.date, entry.source_status])).toEqual([
			[FAILED_DATE, 'failed'],
			[QUIET_DATE, 'ok'],
			[EVENT_DATE, 'ok'],
			[MISSING_DATE, 'missing']
		]);
		const entry = okEntryOf(index);
		expect(entry.files.map((file) => file.kind)).toEqual([
			'events',
			'messages',
			'clips',
			'aircraft'
		]);
	});

	it('reads a date without source data as having no files', async () => {
		const index = parsePublishIndex(await fixtureIndex());

		const entry = index.entries.find((each) => each.date === MISSING_DATE);

		expect(entry?.source_status).toBe('missing');
		expect(entry?.source_release).toBeNull();
		expect(entry?.files).toEqual([]);
	});

	it('drops fields it does not know', async () => {
		const raw = await fixtureIndex();
		raw.added_later = 'anything';

		expect(parsePublishIndex(raw)).not.toHaveProperty('added_later');
	});

	it('refuses another schema version, naming the field and value', async () => {
		const raw = await fixtureIndex();
		raw.schema_version = 2;

		expect(() => parsePublishIndex(raw)).toThrow('schema_version must be 1, got 2');
	});

	it('names a field that is missing', async () => {
		const raw = await fixtureIndex();
		delete raw.notice;

		expect(() => parsePublishIndex(raw)).toThrow('notice is missing');
	});

	it('refuses a status it does not know', async () => {
		const raw = await fixtureIndex();
		raw.entries = [{ ...missingEntry('2026-11-28'), source_status: 'gone' }];

		expect(() => parsePublishIndex(raw)).toThrow(
			'entries.0.source_status must be ok, missing or failed, got "gone"'
		);
	});

	it('refuses an ok date that names no files', async () => {
		const raw = await eventDateIndex();
		const [entry] = raw.entries as Record<string, unknown>[];
		if (entry !== undefined) entry.files = [];

		expect(() => parsePublishIndex(raw)).toThrow('entries.0.files must name at least one file');
	});

	it('refuses a missing date that names files', async () => {
		const raw = await eventDateIndex();
		const [okEntry] = raw.entries as Record<string, unknown>[];
		raw.entries = [{ ...missingEntry('2026-11-28'), files: okEntry?.files }];

		expect(() => parsePublishIndex(raw)).toThrow(
			'entries.0.files must be empty for a date without data'
		);
	});

	it('refuses a digest that is not lowercase hex', async () => {
		const raw = await eventDateIndex();
		const [entry] = raw.entries as { files: Record<string, unknown>[] }[];
		const [file] = entry?.files ?? [];
		if (file !== undefined) file.sha256 = 'ABC';

		expect(() => parsePublishIndex(raw)).toThrow(
			'entries.0.files.0.sha256 must be 64 lowercase hex digits, got "ABC"'
		);
	});

	it('names a file without its footer length', async () => {
		const raw = await eventDateIndex();
		const [entry] = raw.entries as { files: Record<string, unknown>[] }[];
		delete entry?.files[0]?.footer_bytes;

		expect(() => parsePublishIndex(raw)).toThrow('entries.0.files.0.footer_bytes is missing');
	});

	it('refuses a footer that does not fit in its file', async () => {
		const raw = await eventDateIndex();
		const [entry] = raw.entries as { files: Record<string, unknown>[] }[];
		const [file] = entry?.files ?? [];
		if (file !== undefined) file.footer_bytes = Number(file.bytes) - 3;

		expect(() => parsePublishIndex(raw)).toThrow(
			'entries.0.files.0.footer_bytes must fit in the file after its leading magic bytes'
		);
	});

	it('refuses a date that is not on the calendar', async () => {
		const raw = await fixtureIndex();
		raw.entries = [missingEntry('2026-02-30')];

		expect(() => parsePublishIndex(raw)).toThrow('entries.0.date must be a real calendar date');
	});

	it('refuses a value that is not an index', () => {
		expect(() => parsePublishIndex([])).toThrow(PublishedDataError);
	});
});

describe('latestDateWithFiles', () => {
	it('passes over later dates without source data', async () => {
		const index = parsePublishIndex(await fixtureIndex());

		expect(latestDateWithFiles(index, 'ra')).toBe(EVENT_DATE);
	});

	it('finds nothing in a layer with no dates', async () => {
		const index = parsePublishIndex(await fixtureIndex());

		expect(latestDateWithFiles(index, 'approaches')).toBeUndefined();
	});
});

describe('fileOfKind', () => {
	it('finds the entry file of a kind', async () => {
		const entry = okEntryOf(parsePublishIndex(await fixtureIndex()));

		expect(fileOfKind(entry, 'messages').path).toBe('ra/messages/2026-11-29.parquet');
	});

	it('refuses a kind the entry does not list', async () => {
		const entry = okEntryOf(parsePublishIndex(await fixtureIndex()));

		expect(() => fileOfKind(entry, 'approaches')).toThrow(
			'the ra entry of 2026-11-29 must list one approaches file, but lists 0'
		);
	});
});
