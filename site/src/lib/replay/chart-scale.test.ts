import { describe, expect, it } from 'vitest';
import {
	altitudeRange,
	altitudeTicks,
	drawnWidth,
	extentsOverlap,
	labelExtent,
	placeLabels,
	linear,
	runsPath,
	SCRUBBER_PAD,
	timeTicks,
	type LabelRequest
} from './chart-scale';
import type { TrackPoint } from './track';

const T0 = Date.parse('2026-11-29T01:58:00Z');
const WINDOW = { start: T0, end: T0 + 240_000 };

function point(seconds: number, altitude: number): TrackPoint {
	return { time_utc: T0 + seconds * 1000, lat: 35, lon: -81, baro_altitude_ft: altitude };
}

describe('linear', () => {
	it('maps a domain onto a range, either way up', () => {
		const y = linear([5000, 7000], [200, 0]);

		expect(y(5000)).toBe(200);
		expect(y(6000)).toBe(100);
	});
});

describe('altitudeRange', () => {
	it('pads the points’ extent and widens it to whole 500 ft', () => {
		expect(altitudeRange([[point(0, 5775), point(10, 6950)]], WINDOW)).toEqual([5500, 7500]);
	});

	it('counts only points inside the window', () => {
		expect(altitudeRange([[point(-10, 9000), point(10, 6000)]], WINDOW)).toEqual([5500, 6500]);
	});

	it('has no range without points in the window', () => {
		expect(altitudeRange([[point(-10, 9000)]], WINDOW)).toBeUndefined();
	});
});

describe('altitudeTicks', () => {
	it('ticks every 1,000 ft, or 2,000 ft over a wide range', () => {
		expect(altitudeTicks([5500, 7500]).map((tick) => tick.label)).toEqual(['6,000', '7,000']);
		expect(altitudeTicks([1000, 10_000]).map((tick) => tick.value)).toEqual([
			2000, 4000, 6000, 8000, 10_000
		]);
	});
});

describe('timeTicks', () => {
	it('ticks on whole 30 s when the chart is wide', () => {
		expect(
			timeTicks({ start: T0 + 5000, end: T0 + 70_000 }, 800).map((tick) => tick.label)
		).toEqual(['01:58:30', '01:59:00']);
	});

	it('spaces the ticks out on a narrow chart so their labels keep apart', () => {
		expect(timeTicks(WINDOW, 280).map((tick) => tick.label)).toEqual([
			'01:58:00',
			'01:59:00',
			'02:00:00',
			'02:01:00',
			'02:02:00'
		]);
	});

	it('ticks on whole minutes in a long window', () => {
		expect(timeTicks({ start: T0, end: T0 + 600_000 }, 400).map((tick) => tick.label)).toEqual([
			'01:58:00',
			'02:00:00',
			'02:02:00',
			'02:04:00',
			'02:06:00',
			'02:08:00'
		]);
	});
});

describe('runsPath', () => {
	const project = (each: TrackPoint): [number, number] => [
		(each.time_utc - T0) / 1000,
		each.baro_altitude_ft ?? 0
	];

	it('starts a new line for each run', () => {
		const path = runsPath([[point(0, 5000), point(10, 5100)], [point(50, 5200)]], WINDOW, project);

		expect(path).toBe('M0,5000 L10,5100 M50,5200');
	});

	it('leaves out points outside the window', () => {
		expect(runsPath([[point(-5, 5000), point(5, 5100)]], WINDOW, project)).toBe('M5,5100');
	});
});

describe('labelExtent and extentsOverlap', () => {
	it('places a label by its anchor', () => {
		expect(labelExtent(100, 'abcd', 'start', 6)).toEqual([100, 124]);
		expect(labelExtent(100, 'abcd', 'end', 6)).toEqual([76, 100]);
		expect(labelExtent(100, 'abcd', 'middle', 6)).toEqual([88, 112]);
	});

	it('finds labels that touch or overlap, with room to spare', () => {
		expect(extentsOverlap([0, 50], [52, 90])).toBe(true);
		expect(extentsOverlap([0, 50], [60, 90])).toBe(false);
	});
});

describe('placeLabels', () => {
	const BOUNDS: [number, number] = [0, 400];
	const advisory = (x: number, text: string, anchor: 'start' | 'end'): LabelRequest => ({
		x,
		text,
		charWidth: 6,
		options: [
			{ row: 0, anchor },
			{ row: 0, anchor: anchor === 'start' ? 'end' : 'start' },
			{ row: 1, anchor },
			{ row: 1, anchor: anchor === 'start' ? 'end' : 'start' }
		]
	});

	it('gives each label its first choice when nothing is in the way', () => {
		const placed = placeLabels(
			[advisory(100, 'First advisory', 'end'), advisory(300, 'Clear', 'start')],
			BOUNDS
		);

		expect(placed).toEqual([
			{ x: 96, row: 0, anchor: 'end' },
			{ x: 304, row: 0, anchor: 'start' }
		]);
	});

	it('moves a label that would cover an earlier one to its next choice', () => {
		const placed = placeLabels(
			[advisory(200, 'First advisory', 'start'), advisory(210, 'Clear of Conflict', 'start')],
			BOUNDS
		);

		expect(placed[0]).toEqual({ x: 204, row: 0, anchor: 'start' });
		expect(placed[1]?.row).toBe(1);
	});

	it('keeps labels inside the bounds', () => {
		const placed = placeLabels([advisory(390, 'Clear of Conflict', 'start')], BOUNDS);

		expect(placed).toEqual([{ x: 386, row: 0, anchor: 'end' }]);
	});

	it('leaves out a label with no room anywhere', () => {
		const crowded = [100, 102, 104, 106, 108].map((x) => advisory(x, 'Clear of Conflict', 'start'));

		expect(placeLabels(crowded, BOUNDS).at(-1)).toBeUndefined();
	});
});

describe('drawnWidth', () => {
	it('draws at the measured width', () => {
		expect(drawnWidth(640)).toBe(640);
	});

	it('keeps a hidden drawing wider than its margins', () => {
		expect(drawnWidth(0)).toBeGreaterThan(2 * SCRUBBER_PAD);
	});
});
