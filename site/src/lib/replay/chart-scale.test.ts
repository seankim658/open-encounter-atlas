import { describe, expect, it } from 'vitest';
import {
	altitudeRange,
	altitudeTicks,
	extentsOverlap,
	labelExtent,
	linear,
	runsPath,
	timeTicks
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
	it('ticks on whole 30 s in a short window', () => {
		expect(timeTicks({ start: T0 + 5000, end: T0 + 70_000 }).map((tick) => tick.label)).toEqual([
			'01:58:30',
			'01:59:00'
		]);
	});

	it('ticks on whole minutes in a long window', () => {
		expect(timeTicks({ start: T0, end: T0 + 600_000 }).map((tick) => tick.label)).toEqual([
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
