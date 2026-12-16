import { describe, expect, it } from 'vitest';
import type { EventRow } from '#lib/data/published-columns.js';
import { PublishedData } from '#lib/data/published-data.js';
import { EVENT_DATE, FIXTURE_BASE, fixtureFetcher } from '#lib/testing/fixtures.js';
import { DAY_MAP, mapMarks, placeMapLabels, type MapMark } from './day-map';
import { loadDay } from './load-day';

async function fixtureEvents(): Promise<EventRow[]> {
	const day = await loadDay(new PublishedData(FIXTURE_BASE, fixtureFetcher()), EVENT_DATE);
	if (day.status !== 'ok') throw new Error(`${EVENT_DATE} must have data`);
	return day.events;
}

describe('DAY_MAP', () => {
	it('is wider than it is tall, as the contiguous US is', () => {
		expect(DAY_MAP.height).toBeGreaterThan(DAY_MAP.width * 0.5);
		expect(DAY_MAP.height).toBeLessThan(DAY_MAP.width * 0.75);
	});

	it('places the corners of the region near the corners of the map', () => {
		const [seattleX, seattleY] = DAY_MAP.place(-122.3, 47.6);
		const [miamiX, miamiY] = DAY_MAP.place(-80.2, 25.8);

		expect(seattleX).toBeLessThan(0.15);
		expect(seattleY).toBeLessThan(0.2);
		expect(miamiX).toBeGreaterThan(0.75);
		expect(miamiY).toBeGreaterThan(0.85);
	});
});

describe('mapMarks', () => {
	it('marks an encounter once and each other event alone, at its first position', async () => {
		const marks = mapMarks(await fixtureEvents());

		expect(marks.map((mark) => [mark.kind, mark.label])).toEqual([
			['encounter', '01:58 · encounter'],
			['no-threat', '20:19 · no threat named']
		]);
		// Charlotte lies south of Delaware Bay.
		const [charlotte, delaware] = marks;
		expect(charlotte?.y).toBeGreaterThan(delaware?.y ?? 0);
	});
});

function mark(x: number, y: number, label = '12:00'): MapMark {
	return { key: `${String(x)},${String(y)}`, x, y, kind: 'no-threat', label };
}

describe('placeMapLabels', () => {
	it('puts a label right of its mark, else left of it near the right edge', () => {
		expect(placeMapLabels([mark(0.5, 0.5), mark(0.98, 0.2)], 1000, 600)).toEqual([
			{ x: 514, y: 300, anchor: 'start' },
			{ x: 966, y: 120, anchor: 'end' }
		]);
	});

	it('keeps labels on different rows apart only where they meet', () => {
		const placed = placeMapLabels([mark(0.5, 0.5), mark(0.5, 0.6), mark(0.51, 0.5)], 1000, 600);

		expect(placed.map((label) => label?.anchor)).toEqual(['start', 'start', 'end']);
	});
});
