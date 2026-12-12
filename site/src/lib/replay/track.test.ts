import { describe, expect, it } from 'vitest';
import type { ClipRow } from '#lib/data/published-columns.js';
import { separationAt, Track, tracksByAddress, type TrackPoint } from './track';

const T0 = Date.parse('2026-11-29T01:58:00Z');

function point(seconds: number, altitude: number | null, lat = 35, lon = -81): TrackPoint {
	return { time_utc: T0 + seconds * 1000, lat, lon, baro_altitude_ft: altitude };
}

function times(run: readonly TrackPoint[]): number[] {
	return run.map((each) => (each.time_utc - T0) / 1000);
}

describe('Track.fixAt', () => {
	const track = new Track([point(0, 5000, 35, -81), point(10, 6000, 35.1, -80.8)]);

	it('places the aircraft at a point exactly, with no gap', () => {
		expect(track.fixAt(T0)).toEqual({ lat: 35, lon: -81, altitudeFt: 5000, gapS: 0 });
	});

	it('interpolates between points in a straight line, giving the gap between them', () => {
		const fix = track.fixAt(T0 + 2500);

		expect(fix?.lat).toBeCloseTo(35.025, 12);
		expect(fix?.lon).toBeCloseTo(-80.95, 12);
		expect(fix?.altitudeFt).toBeCloseTo(5250, 9);
		expect(fix?.gapS).toBe(10);
	});

	it('has no position before the first point or after the last', () => {
		expect(track.fixAt(T0 - 1)).toBeNull();
		expect(track.fixAt(T0 + 10_001)).toBeNull();
	});

	it('interpolates across a point without an altitude, over the longer gap', () => {
		const withHole = new Track([point(0, 5000), point(5, null), point(20, 7000)]);

		expect(withHole.fixAt(T0 + 5000)).toMatchObject({ altitudeFt: 5500, gapS: 20 });
	});
});

describe('Track start and end', () => {
	it('span the points with an altitude', () => {
		const track = new Track([point(0, null), point(3, 5000), point(9, 5100), point(12, null)]);

		expect([track.start, track.end]).toEqual([T0 + 3000, T0 + 9000]);
	});

	it('are null for a track with no altitude at all', () => {
		const track = new Track([point(0, null)]);

		expect([track.start, track.end]).toEqual([null, null]);
		expect(track.fixAt(T0)).toBeNull();
	});
});

describe('Track.runs', () => {
	it('breaks the line across a gap longer than the limit', () => {
		const track = new Track([point(0, 5000), point(10, 5000), point(41, 5000), point(50, 5000)]);

		expect(track.runs(30).map(times)).toEqual([
			[0, 10],
			[41, 50]
		]);
	});

	it('keeps a gap exactly at the limit joined', () => {
		const track = new Track([point(0, 5000), point(30, 5000)]);

		expect(track.runs(30).map(times)).toEqual([[0, 30]]);
	});

	it('breaks the line across points without an altitude, however short the gap', () => {
		const track = new Track([point(0, 5000), point(1, null), point(2, null), point(3, 5000)]);

		expect(track.runs(30).map(times)).toEqual([[0], [3]]);
	});

	it('draws nothing for a track with no altitude', () => {
		expect(new Track([point(0, null), point(1, null)]).runs(30)).toEqual([]);
	});
});

describe('Track.drawnFixAt', () => {
	it('places the aircraft where its line is drawn', () => {
		const track = new Track([point(0, 5000), point(10, 6000)]);

		expect(track.drawnFixAt(T0 + 5000, 30)?.altitudeFt).toBe(5500);
	});

	it('has no position inside a gap longer than the limit', () => {
		const track = new Track([point(0, 5000), point(40, 6000)]);

		expect(track.fixAt(T0 + 20_000)).not.toBeNull();
		expect(track.drawnFixAt(T0 + 20_000, 30)).toBeNull();
	});

	it('has no position across a point without an altitude', () => {
		const track = new Track([point(0, 5000), point(5, null), point(10, 6000)]);

		expect(track.drawnFixAt(T0 + 5000, 30)).toBeNull();
	});
});

describe('Track', () => {
	it('refuses points out of time order', () => {
		expect(() => new Track([point(5, 5000), point(4, 5000)])).toThrow(
			/must be in time order, but point 1/
		);
	});
});

describe('tracksByAddress', () => {
	it('gives each aircraft its own track', () => {
		const rows = [
			{ address: 'a71aa5', ...point(0, 5000) },
			{ address: 'a71aa5', ...point(10, 5100) },
			{ address: 'a8c6e8', ...point(0, 5300) }
		] as ClipRow[];

		const tracks = tracksByAddress(rows);

		expect([...tracks.keys()]).toEqual(['a71aa5', 'a8c6e8']);
		expect(tracks.get('a71aa5')?.end).toBe(T0 + 10_000);
	});
});

describe('separationAt', () => {
	it('has no value when either aircraft has no position', () => {
		const early = new Track([point(0, 5000), point(10, 5000)]);
		const late = new Track([point(20, 5000), point(30, 5000)]);

		expect(separationAt(early, late, T0 + 5000)).toBeNull();
	});
});
