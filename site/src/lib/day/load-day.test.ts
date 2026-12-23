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
import { DayNotFoundError, loadDay, loadLatestDay, stripAround, windowStart } from './load-day';

function data(overrides: Parameters<typeof fixtureFetcher>[0] = {}): PublishedData {
	return new PublishedData(FIXTURE_BASE, fixtureFetcher(overrides));
}

describe('loadDay', () => {
	it('loads the events and aircraft records of a date with files', async () => {
		const day = await loadDay(data(), EVENT_DATE);

		if (day.status !== 'ok') throw new Error(`${EVENT_DATE} must have data`);
		expect(day.events).toHaveLength(3);
		expect(day.aircraft.map((record) => record.address)).toEqual(['a71aa5', 'a8c6e8']);
		expect(day.strip).toEqual([
			{ date: FAILED_DATE, events: null },
			{ date: QUIET_DATE, events: 0 },
			{ date: EVENT_DATE, events: 3 },
			{ date: MISSING_DATE, events: null }
		]);
		expect(day.range).toEqual({ first: FAILED_DATE, last: MISSING_DATE });
		expect(day.latest).toBe(EVENT_DATE);
		expect(day.withData).toEqual([QUIET_DATE, EVENT_DATE]);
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
	});

	it('cannot find a date the index does not list', async () => {
		await expect(loadDay(data(), '2026-11-26')).rejects.toThrow(DayNotFoundError);
	});
});

describe('loadLatestDay', () => {
	it('loads the latest date with files, though a later date has no data', async () => {
		const latest = await loadLatestDay(data());

		expect(latest?.date).toBe(EVENT_DATE);
	});

	it('loads no date when none has files', async () => {
		const index = (await readFixtureIndex()) as { entries: { source_status: string }[] };
		index.entries = index.entries.filter((entry) => entry.source_status !== 'ok');
		const bytes = new TextEncoder().encode(JSON.stringify(index));

		expect(await loadLatestDay(data({ 'index.json': bytes }))).toBeNull();
	});
});

describe('stripAround', () => {
	it('lists each date with its event count, or null when it has no data', async () => {
		const entries = parsePublishIndex(await readFixtureIndex()).entries;

		expect(stripAround(entries, QUIET_DATE, 3)).toEqual([
			{ date: FAILED_DATE, events: null },
			{ date: QUIET_DATE, events: 0 },
			{ date: EVENT_DATE, events: 3 }
		]);
	});
});

describe('windowStart', () => {
	it('centres the window on the item where the list allows', () => {
		expect(windowStart(30, 15, 10)).toBe(11);
		expect(windowStart(30, 15, 5)).toBe(13);
	});

	it('runs the window up to the first item', () => {
		expect(windowStart(30, 1, 10)).toBe(0);
	});

	it('runs the window up to the last item', () => {
		expect(windowStart(30, 29, 10)).toBe(20);
	});

	it('starts at the first item when the list is shorter than the window', () => {
		expect(windowStart(4, 3, 10)).toBe(0);
	});
});
