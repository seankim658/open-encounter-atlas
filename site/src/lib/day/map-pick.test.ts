import { describe, expect, it } from 'vitest';
import type { MapMark } from './day-map';
import { insideMap, pickMarks, placePanel, ringAround, type DrawnMap } from './map-pick';

const MAP: DrawnMap = { width: 1000, height: 600, busy: false };
const BUSY: DrawnMap = { ...MAP, busy: true };
const PANEL = { width: 320, height: 240 };

/** A mark whose middle is X, Y in pixels on the map. */
function mark(x: number, y: number, kind: MapMark['kind'] = 'threat-named'): MapMark {
	const key = `${String(x)},${String(y)}`;
	return { key, x: x / MAP.width, y: y / MAP.height, kind, label: key, events: [] };
}

function keys(marks: readonly MapMark[]): string[] {
	return marks.map((each) => each.key);
}

describe('pickMarks', () => {
	it('picks a lone mark from just outside its edge, and nothing further away', () => {
		const marks = [mark(500, 300)];

		expect(keys(pickMarks(marks, { x: 512, y: 300 }, MAP))).toEqual(['500,300']);
		expect(pickMarks(marks, { x: 514, y: 300 }, MAP)).toEqual([]);
	});

	it('picks the marks touching the nearest one, but not those touching only them', () => {
		const marks = [mark(500, 300), mark(511, 300), mark(522, 300)];

		expect(keys(pickMarks(marks, { x: 498, y: 300 }, MAP))).toEqual(['500,300', '511,300']);
		expect(pickMarks(marks, { x: 511, y: 300 }, MAP)).toHaveLength(3);
	});

	it('counts marks as touching by the size they are drawn at', () => {
		const marks = [mark(500, 300), mark(511, 300)];

		expect(pickMarks(marks, { x: 500, y: 300 }, MAP)).toHaveLength(2);
		expect(pickMarks(marks, { x: 500, y: 300 }, BUSY)).toHaveLength(1);
	});

	it('picks nothing on a map without marks', () => {
		expect(pickMarks([], { x: 500, y: 300 }, MAP)).toEqual([]);
	});
});

describe('ringAround', () => {
	it('encloses every mark, including a wider encounter', () => {
		expect(ringAround([mark(500, 300)], MAP)).toEqual({ x: 500, y: 300, radius: 10 });
		expect(ringAround([mark(500, 300), mark(510, 300, 'encounter')], MAP)).toEqual({
			x: 505,
			y: 300,
			radius: 19
		});
	});
});

describe('placePanel', () => {
	it('sits right of the ring, else left of it near the right edge', () => {
		expect(placePanel({ x: 500, y: 300, radius: 10 }, PANEL, MAP)).toEqual({ x: 520, y: 210 });
		expect(placePanel({ x: 900, y: 300, radius: 10 }, PANEL, MAP)).toEqual({ x: 560, y: 210 });
	});

	it('stays inside the map near its top and bottom', () => {
		expect(placePanel({ x: 500, y: 20, radius: 10 }, PANEL, MAP).y).toBe(8);
		expect(placePanel({ x: 500, y: 590, radius: 10 }, PANEL, MAP).y).toBe(352);
	});
});

describe('insideMap', () => {
	it('keeps the start of a panel longer than the map in view', () => {
		expect(insideMap(100, 700, 600)).toBe(8);
	});
});
