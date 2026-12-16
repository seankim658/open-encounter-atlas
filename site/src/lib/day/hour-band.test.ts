import { describe, expect, it } from 'vitest';
import type { EventRow } from '#lib/data/published-columns.js';
import { PublishedData } from '#lib/data/published-data.js';
import { EVENT_DATE, FIXTURE_BASE, fixtureFetcher } from '#lib/testing/fixtures.js';
import { bandMarks, dayFraction, hourCounts, placeBandLabels, type BandMark } from './hour-band';
import { loadDay } from './load-day';

async function fixtureEvents(): Promise<EventRow[]> {
	const day = await loadDay(new PublishedData(FIXTURE_BASE, fixtureFetcher()), EVENT_DATE);
	if (day.status !== 'ok') throw new Error(`${EVENT_DATE} must have data`);
	return day.events;
}

describe('bandMarks', () => {
	it('marks an encounter once and each other event alone, earliest first', async () => {
		const marks = bandMarks(await fixtureEvents(), EVENT_DATE);

		expect(marks.map((mark) => [mark.kind, mark.label])).toEqual([
			['encounter', '01:58 · 2'],
			['no-threat', '20:19']
		]);
	});

	it('places each mark by its first message across the UTC day', async () => {
		const [encounter] = bandMarks(await fixtureEvents(), EVENT_DATE);

		expect(encounter?.at).toBeCloseTo((1 * 3600 + 58 * 60 + 34) / 86_400, 4);
	});

	it('marks an event that named a threat apart from one that did not', async () => {
		const events = await fixtureEvents();
		const alone = events.filter((event) => event.callsign !== 'PDT5829');
		const withoutPair = alone.map((event) => ({ ...event, encounter_key: null }));

		expect(bandMarks(withoutPair, EVENT_DATE).map((mark) => mark.kind)).toEqual([
			'threat-named',
			'no-threat'
		]);
	});

	it('marks nothing on a date without events', () => {
		expect(bandMarks([], EVENT_DATE)).toEqual([]);
	});
});

function mark(at: number, label = '12:00'): BandMark {
	return { key: String(at), at, kind: 'no-threat', label };
}

describe('placeBandLabels', () => {
	it('puts a label right of its mark', () => {
		expect(placeBandLabels([mark(0.5)], 1000)).toEqual([{ x: 514, anchor: 'start' }]);
	});

	it('puts a label left of a mark near the right end', () => {
		expect(placeBandLabels([mark(0.98)], 1000)).toEqual([{ x: 966, anchor: 'end' }]);
	});

	it('moves a label left, or leaves it out, to clear the ones before it', () => {
		const placed = placeBandLabels([mark(0.5), mark(0.51), mark(0.52)], 1000);

		expect(placed.map((label) => label?.anchor)).toEqual(['start', 'end', undefined]);
	});
});

describe('hourCounts', () => {
	it('counts each event in the UTC hour of its first message', async () => {
		const counts = hourCounts(await fixtureEvents(), EVENT_DATE);

		expect(counts).toHaveLength(24);
		expect([counts[1], counts[20]]).toEqual([2, 1]);
		expect(counts.reduce((sum, count) => sum + count, 0)).toBe(3);
	});
});

describe('dayFraction', () => {
	it('places a time across its UTC day, keeping a time outside it at the nearer end', () => {
		expect(dayFraction(Date.parse('2026-11-29T06:00:00Z'), EVENT_DATE)).toBe(0.25);
		expect(dayFraction(Date.parse('2026-11-30T01:00:00Z'), EVENT_DATE)).toBe(1);
		expect(dayFraction(Date.parse('2026-11-28T23:00:00Z'), EVENT_DATE)).toBe(0);
	});
});
