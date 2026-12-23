import { describe, expect, it } from 'vitest';
import type { EventRow } from '#lib/data/published-columns.js';
import { PublishedData } from '#lib/data/published-data.js';
import { EVENT_DATE, FIXTURE_BASE, fixtureFetcher } from '#lib/testing/fixtures.js';
import {
	AIRPORT_MARKS,
	DAY_MAP,
	mapMarks,
	placeAirportCodes,
	placeMapLabels,
	type AirportMark,
	type MapMark
} from './day-map';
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

	it('draws the lines between states as open lines inside the map', () => {
		const numbers = DAY_MAP.statesPath.match(/-?[\d.]+/g)?.map(Number) ?? [];

		expect(DAY_MAP.statesPath).toMatch(/^M/);
		expect(DAY_MAP.statesPath).not.toContain('Z');
		expect(Math.min(...numbers)).toBeGreaterThanOrEqual(0);
		expect(Math.max(...numbers)).toBeLessThanOrEqual(DAY_MAP.width);
	});
});

describe('AIRPORT_MARKS', () => {
	it('places each large hub inside the map, Atlanta south and east of Denver', () => {
		const atlanta = AIRPORT_MARKS.find((airport) => airport.code === 'ATL');
		const denver = AIRPORT_MARKS.find((airport) => airport.code === 'DEN');

		for (const airport of AIRPORT_MARKS) {
			expect([airport.x, airport.y].every((at) => at > 0 && at < 1)).toBe(true);
		}
		expect(atlanta?.x).toBeGreaterThan(denver?.x ?? 1);
		expect(atlanta?.y).toBeGreaterThan(denver?.y ?? 1);
	});
});

describe('mapMarks', () => {
	it('marks an encounter once and each other event alone, at its first position', async () => {
		const marks = mapMarks(await fixtureEvents());

		expect(marks.map((mark) => [mark.kind, mark.label])).toEqual([
			['encounter', '01:58 · encounter'],
			['no-threat', '20:19 · no threat named']
		]);
		expect(marks.map((mark) => mark.events.map((event) => event.address))).toEqual([
			['a71aa5', 'a8c6e8'],
			['a2c205']
		]);
		// Charlotte lies south of Delaware Bay.
		const [charlotte, delaware] = marks;
		expect(charlotte?.y).toBeGreaterThan(delaware?.y ?? 0);
	});
});

function mark(x: number, y: number, label = '12:00'): MapMark {
	return { key: `${String(x)},${String(y)}`, x, y, kind: 'no-threat', label, events: [] };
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

function airport(code: string, x: number, y: number): AirportMark {
	return { code, name: code, x, y };
}

const NO_EVENTS = { marks: [], labels: [] };

describe('placeAirportCodes', () => {
	it('puts a code right of its square, else left of it near the right edge', () => {
		const placed = placeAirportCodes(
			[airport('ATL', 0.5, 0.5), airport('BOS', 0.99, 0.2)],
			NO_EVENTS,
			{
				width: 1000,
				height: 600
			}
		);

		expect(placed).toEqual([
			{ x: 505, y: 300, anchor: 'start' },
			{ x: 985, y: 120, anchor: 'end' }
		]);
	});

	it('moves a code above its square when neighbours take both sides', () => {
		const placed = placeAirportCodes(
			[airport('EWR', 0.5, 0.5), airport('JFK', 0.52, 0.5), airport('LGA', 0.51, 0.5)],
			NO_EVENTS,
			{ width: 1000, height: 600 }
		);

		expect(placed[2]).toEqual({ x: 510, y: 290, anchor: 'middle' });
	});

	it('leaves out a code with no room, keeping clear of event labels', () => {
		const marks = [mark(0.5, 0.5, '01:58 · encounter')];
		const labels = placeMapLabels(marks, 1000, 600);
		const crowded = [
			airport('CLT', 0.52, 0.5),
			airport('X1', 0.52, 0.47),
			airport('X2', 0.52, 0.53)
		];

		const placed = placeAirportCodes(crowded, { marks, labels }, { width: 1000, height: 600 });

		expect(placed[0]).toBeUndefined();
	});
});
