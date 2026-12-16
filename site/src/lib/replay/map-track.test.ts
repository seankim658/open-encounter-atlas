import { describe, expect, it } from 'vitest';
import { MapTrack } from './map-track';
import { Track, type TrackPoint } from './track';

const T0 = Date.parse('2026-11-29T01:58:00Z');
const GAP_LIMIT_S = 30;

function point(seconds: number, altitude: number | null, lat: number, lon: number): TrackPoint {
	return { time_utc: T0 + seconds * 1000, lat, lon, baro_altitude_ft: altitude };
}

function at(seconds: number): number {
	return T0 + seconds * 1000;
}

// Flying due north along 81° W, a hundredth of a degree every 10 s, descending.
const northbound = new MapTrack(
	new Track([point(0, 6000, 35.0, -81), point(10, 5900, 35.01, -81), point(20, 5800, 35.02, -81)]),
	GAP_LIMIT_S
);

describe('MapTrack.linesAt', () => {
	it('splits a run at the moment shown, both halves meeting at the aircraft', () => {
		const { flown, ahead } = northbound.linesAt(at(15));

		expect(flown.lines).toHaveLength(1);
		expect(ahead.lines).toHaveLength(1);
		const [lon, lat] = flown.lines[0]?.at(-1) ?? [];
		expect(lon).toBe(-81);
		expect(lat).toBeCloseTo(35.015, 12);
		expect(ahead.lines[0]?.[0]).toEqual(flown.lines[0]?.at(-1));
		expect(ahead.lines[0]?.slice(1)).toEqual([[-81, 35.02]]);
	});

	it('meets at a track point without repeating it', () => {
		const { flown, ahead } = northbound.linesAt(at(10));

		expect(flown.lines).toEqual([
			[
				[-81, 35.0],
				[-81, 35.01]
			]
		]);
		expect(ahead.lines).toEqual([
			[
				[-81, 35.01],
				[-81, 35.02]
			]
		]);
	});

	it('leaves the whole run still to fly before it starts, and flown after it ends', () => {
		expect(northbound.linesAt(at(-5)).flown.lines).toEqual([]);
		expect(northbound.linesAt(at(-5)).ahead.lines).toHaveLength(1);
		expect(northbound.linesAt(at(20)).flown.lines).toHaveLength(1);
		expect(northbound.linesAt(at(20)).ahead.lines).toEqual([]);
	});

	it('breaks the line across a gap over the limit and across points without altitude', () => {
		const broken = new MapTrack(
			new Track([
				point(0, 6000, 35.0, -81),
				point(10, 5900, 35.01, -81),
				point(50, 5500, 35.05, -81),
				point(60, null, 35.06, -81),
				point(70, 5300, 35.07, -81),
				point(80, 5200, 35.08, -81)
			]),
			GAP_LIMIT_S
		);

		const { flown, ahead } = broken.linesAt(at(100));

		expect(ahead.lines).toEqual([]);
		expect(flown.lines).toEqual([
			[
				[-81, 35.0],
				[-81, 35.01]
			],
			[
				[-81, 35.07],
				[-81, 35.08]
			]
		]);
		expect(flown.dots).toEqual([[-81, 35.05]]);
	});

	it('draws a lone point as a dot, flown once its time has passed', () => {
		const lone = new MapTrack(
			new Track([point(0, 6000, 35.0, -81), point(60, 5000, 35.1, -81)]),
			GAP_LIMIT_S
		);

		const midway = lone.linesAt(at(30));

		expect(midway.flown).toEqual({ lines: [], dots: [[-81, 35.0]] });
		expect(midway.ahead).toEqual({ lines: [], dots: [[-81, 35.1]] });
	});
});

describe('MapTrack.pathsAt', () => {
	it('splits a run at the moment shown, each position carrying its altitude', () => {
		const { flown, ahead } = northbound.pathsAt(at(15));

		expect(flown.lines).toHaveLength(1);
		const [lon, lat, altitude] = flown.lines[0]?.at(-1) ?? [];
		expect(lon).toBe(-81);
		expect(lat).toBeCloseTo(35.015, 12);
		expect(altitude).toBeCloseTo(5850, 9);
		expect(ahead.lines[0]?.[0]).toEqual(flown.lines[0]?.at(-1));
		expect(ahead.lines[0]?.slice(1)).toEqual([[-81, 35.02, 5800]]);
	});

	it('draws the same lines as the flat map, with their altitudes', () => {
		const flat = northbound.linesAt(at(10));
		const raised = northbound.pathsAt(at(10));

		expect(raised.flown.lines.map((line) => line.map(([lon, lat]) => [lon, lat]))).toEqual(
			flat.flown.lines
		);
		expect(raised.flown.lines[0]?.map(([, , altitude]) => altitude)).toEqual([6000, 5900]);
	});

	it('keeps a lone point as a dot at its altitude', () => {
		const lone = new MapTrack(new Track([point(0, 4000, 35, -81)]), GAP_LIMIT_S);

		expect(lone.pathsAt(at(5)).flown.dots).toEqual([[-81, 35, 4000]]);
	});
});

describe('MapTrack.fixesEvery', () => {
	it('places the aircraft at each whole step of the clock along its drawn lines', () => {
		const fixes = northbound.fixesEvery(5_000);

		expect(fixes.map((fix) => (fix.time - T0) / 1000)).toEqual([0, 5, 10, 15, 20]);
		expect(fixes[1]?.position[2]).toBeCloseTo(5950, 9);
	});

	it('places none inside a gap', () => {
		const broken = new MapTrack(
			new Track([
				point(0, 6000, 35, -81),
				point(5, 6000, 35.005, -81),
				point(60, 5000, 35.06, -81)
			]),
			GAP_LIMIT_S
		);

		expect(broken.fixesEvery(10_000).map((fix) => (fix.time - T0) / 1000)).toEqual([0, 60]);
	});
});

describe('MapTrack.markerAt', () => {
	it('places the aircraft with the heading and trend of the line it is on', () => {
		const marker = northbound.markerAt(at(15));

		expect(marker?.position[0]).toBe(-81);
		expect(marker?.position[1]).toBeCloseTo(35.015, 12);
		expect(marker?.altitudeFt).toBeCloseTo(5850, 9);
		expect(marker?.headingDeg).toBeCloseTo(0, 9);
		expect(marker?.trend).toBe('descending');
	});

	it('takes the heading of the line ahead at a track point, and of the line behind at the end', () => {
		const turning = new MapTrack(
			new Track([
				point(0, 6000, 0, -81),
				point(10, 6000, 0.01, -81),
				point(20, 6100, 0.01, -80.99)
			]),
			GAP_LIMIT_S
		);

		expect(turning.markerAt(at(10))?.headingDeg).toBeCloseTo(90, 5);
		expect(turning.markerAt(at(20))?.headingDeg).toBeCloseTo(90, 5);
	});

	it('takes the trend over ten seconds about the moment, so single steps do not flicker it', () => {
		// Holding about 33,000 ft, each report a 25 ft step up or down from the one before.
		const wobbling = new MapTrack(
			new Track(
				Array.from({ length: 31 }, (_, second) =>
					point(second, 33_000 + (second % 2) * 25, 35 + second / 10_000, -81)
				)
			),
			GAP_LIMIT_S
		);

		const trends = Array.from(
			{ length: 21 },
			(_, second) => wobbling.markerAt(at(second + 5))?.trend
		);

		expect(new Set(trends)).toEqual(new Set(['level']));
	});

	it('reads a steady climb or descent beyond 300 ft/min as such', () => {
		const climbing = new MapTrack(
			new Track([
				point(0, 6000, 35, -81),
				point(10, 6100, 35.01, -81),
				point(20, 6200, 35.02, -81)
			]),
			GAP_LIMIT_S
		);

		expect(climbing.markerAt(at(10))?.trend).toBe('climbing');
		expect(northbound.markerAt(at(10))?.trend).toBe('descending');
	});

	it('gives no trend where the run is too short to measure one', () => {
		const brief = new MapTrack(
			new Track([point(0, 6000, 35, -81), point(1, 6100, 35.001, -81)]),
			GAP_LIMIT_S
		);

		expect(brief.markerAt(at(0.5))?.trend).toBeNull();
	});

	it('shows no aircraft inside a gap or outside the track', () => {
		const gapped = new MapTrack(
			new Track([point(0, 6000, 35.0, -81), point(60, 5000, 35.1, -81)]),
			GAP_LIMIT_S
		);

		expect(gapped.markerAt(at(30))).toBeNull();
		expect(northbound.markerAt(at(-1))).toBeNull();
		expect(northbound.markerAt(at(21))).toBeNull();
	});

	it('gives a lone point no heading or trend', () => {
		const lone = new MapTrack(new Track([point(0, 6000, 35.0, -81)]), GAP_LIMIT_S);

		expect(lone.markerAt(at(0))).toEqual({
			position: [-81, 35.0],
			altitudeFt: 6000,
			headingDeg: null,
			trend: null
		});
	});
});

describe('MapTrack.bounds', () => {
	it('spans every drawn point', () => {
		const wide = new MapTrack(
			new Track([
				point(0, 6000, 35.2, -81.5),
				point(10, null, 36, -79),
				point(20, 5800, 34.9, -80.7)
			]),
			GAP_LIMIT_S
		);

		expect(wide.bounds).toEqual([
			[-81.5, 34.9],
			[-80.7, 35.2]
		]);
	});

	it('is null for a track with nothing drawn', () => {
		expect(new MapTrack(new Track([point(0, null, 35, -81)]), GAP_LIMIT_S).bounds).toBeNull();
	});
});
