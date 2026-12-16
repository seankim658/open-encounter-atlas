import { describe, expect, it } from 'vitest';
import type { Aircraft } from './event-view';
import { MapTrack } from './map-track';
import { HEIGHT_STRETCH, Scene3d, heightDrawnM } from './scene-3d';
import { Track, type TrackPoint } from './track';

const T0 = Date.parse('2026-11-29T01:58:00Z');
const GAP_LIMIT_S = 30;

function point(seconds: number, altitude: number, lat: number): TrackPoint {
	return { time_utc: T0 + seconds * 1000, lat, lon: -81, baro_altitude_ft: altitude };
}

function at(seconds: number): number {
	return T0 + seconds * 1000;
}

function aircraft(address: string, role: Aircraft['role']): Aircraft {
	return { address, role, callsign: null, aircraftType: null, clipped: true };
}

const tracks = new Map([
	['a71aa5', new MapTrack(new Track([point(0, 6000, 35), point(20, 5800, 35.02)]), GAP_LIMIT_S)],
	['a0b1c2', new MapTrack(new Track([point(0, 7000, 35.1), point(20, 7000, 35.12)]), GAP_LIMIT_S)],
	['abc123', new MapTrack(new Track([point(5, 4000, 35.2)]), GAP_LIMIT_S)]
]);
const view = {
	aircraft: [
		aircraft('a71aa5', 'advisory'),
		aircraft('a0b1c2', 'threat'),
		aircraft('abc123', 'nearby')
	]
};
const marks = {
	closest: [
		[-81, 35.01, 5900],
		[-81, 35.11, 7000]
	] as const,
	edges: [
		{
			address: 'a0b1c2',
			side: 'end' as const,
			time: at(20),
			lat: 35.12,
			lon: -81,
			altitudeFt: 7000
		}
	]
};
const scene = new Scene3d(view, tracks, marks);

describe('heightDrawnM', () => {
	it('draws an altitude in metres, stretched', () => {
		expect(heightDrawnM(1000)).toBeCloseTo(304.8 * HEIGHT_STRETCH, 9);
	});
});

describe('Scene3d.at', () => {
	it('raises each line to its stretched altitude, split at the moment shown', () => {
		const frame = scene.at(at(10));
		const flown = frame.paths.find((path) => path.role === 'advisory' && path.part === 'flown');

		expect(flown?.path).toEqual([
			[-81, 35, heightDrawnM(6000)],
			[-81, expect.closeTo(35.01, 12), expect.closeTo(heightDrawnM(5900), 9)]
		]);
	});

	it('draws nearby traffic first and the advisory aircraft last, so it lies on top', () => {
		const roles = scene.at(at(2)).paths.map((path) => path.role);

		expect(roles.indexOf('threat')).toBeLessThan(roles.indexOf('advisory'));
		expect(scene.at(at(2)).dots.map((dot) => dot.role)).toEqual(['nearby']);
	});

	it('lays a shadow of every whole line on the ground', () => {
		const shadows = scene.at(at(10)).shadows;

		expect(shadows).toHaveLength(2);
		expect(shadows.every((shadow) => shadow.path.every(([, , height]) => height === 0))).toBe(true);
		expect(shadows.find((shadow) => shadow.role === 'advisory')?.path).toHaveLength(2);
	});

	it('drops an upright to the ground every ten seconds, flown up to the moment shown', () => {
		const uprights = scene.at(at(10)).uprights.filter((upright) => upright.role === 'advisory');

		expect(uprights.map((upright) => upright.part)).toEqual(['flown', 'flown', 'ahead']);
		expect(uprights[1]?.top[2]).toBeCloseTo(heightDrawnM(5900), 9);
		expect(uprights[1]?.foot[2]).toBe(0);
	});
});

describe('Scene3d marks', () => {
	it('raises the closest approach line to both aircraft', () => {
		expect(scene.at(at(10)).closest).toEqual([
			[-81, 35.01, heightDrawnM(5900)],
			[-81, 35.11, heightDrawnM(7000)]
		]);
	});

	it('rings each place a track starts or stops at its altitude, in its aircraft colour', () => {
		expect(scene.at(at(10)).edges).toEqual([
			{ role: 'threat', position: [-81, 35.12, heightDrawnM(7000)] }
		]);
	});

	it('draws neither without them', () => {
		const bare = new Scene3d(view, tracks, { closest: null, edges: [] }).at(at(10));

		expect(bare.closest).toBeNull();
		expect(bare.edges).toEqual([]);
	});
});
