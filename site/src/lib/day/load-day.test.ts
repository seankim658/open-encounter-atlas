import { describe, expect, it } from 'vitest';
import { PublishedData } from '#lib/data/published-data.js';
import { parsePublishIndex } from '#lib/data/publish-index.js';
import {
	EVENT_DATE,
	FAILED_DATE,
	FIXTURE_BASE,
	fixtureFetcher,
	MISSING_DATE,
	QUIET_DATE,
	readFixtureIndex
} from '#lib/testing/fixtures.js';
import { DayNotFoundError, loadDay, loadLatestDay, neighboursOf } from './load-day';

function data(overrides: Parameters<typeof fixtureFetcher>[0] = {}): PublishedData {
	return new PublishedData(FIXTURE_BASE, fixtureFetcher(overrides));
}

describe('loadDay', () => {
	it('loads the events of a date with files', async () => {
		const day = await loadDay(data(), EVENT_DATE);

		if (day.status !== 'ok') throw new Error(`${EVENT_DATE} must have data`);
		expect(day.events).toHaveLength(3);
		expect(day.neighbours).toEqual({ previous: QUIET_DATE, next: MISSING_DATE });
		expect(day.dictionaryPath).toBe('data-dictionary.md');
	});

	it('loads a complete date without events as having data', async () => {
		const day = await loadDay(data(), QUIET_DATE);

		if (day.status !== 'ok') throw new Error(`${QUIET_DATE} must have data`);
		expect(day.events).toEqual([]);
	});

	it('reports a failed or missing date as having no data', async () => {
		const failed = await loadDay(data(), FAILED_DATE);
		const missing = await loadDay(data(), MISSING_DATE);

		expect([failed.status, failed.entry.source_status]).toEqual(['no-data', 'failed']);
		expect([missing.status, missing.entry.source_status]).toEqual(['no-data', 'missing']);
		expect(missing.neighbours).toEqual({ previous: EVENT_DATE, next: null });
	});

	it('cannot find a date the index does not list', async () => {
		await expect(loadDay(data(), '2026-11-26')).rejects.toThrow(DayNotFoundError);
	});
});

describe('loadLatestDay', () => {
	it('loads the latest date with files and lists the dates after it', async () => {
		const latest = await loadLatestDay(data());

		expect(latest.day?.date).toBe(EVENT_DATE);
		expect(latest.later.map((entry) => entry.date)).toEqual([MISSING_DATE]);
	});

	it('loads no date when none has files', async () => {
		const index = (await readFixtureIndex()) as { entries: { source_status: string }[] };
		index.entries = index.entries.filter((entry) => entry.source_status !== 'ok');
		const bytes = new TextEncoder().encode(JSON.stringify(index));

		const latest = await loadLatestDay(data({ 'index.json': bytes }));

		expect(latest.day).toBeNull();
		expect(latest.later.map((entry) => entry.date)).toEqual([MISSING_DATE, FAILED_DATE]);
	});
});

describe('neighboursOf', () => {
	it('finds the nearest listed dates, even for a date the index does not list', async () => {
		const index = parsePublishIndex(await readFixtureIndex());

		expect(neighboursOf(index, FAILED_DATE)).toEqual({ previous: null, next: QUIET_DATE });
		expect(neighboursOf(index, '2026-12-05')).toEqual({ previous: MISSING_DATE, next: null });
	});
});
