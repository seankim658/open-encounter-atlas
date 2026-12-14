import { describe, expect, it } from 'vitest';
import { trackEdges } from './track-edges';
import { Track } from './track';

const T0 = Date.parse('2026-12-12T20:46:37Z');
const CLIP = { start: T0, end: T0 + 600_000 };
const TOLERANCE = 30_000;

function track(fromSeconds: number, toSeconds: number): Track {
	return new Track(
		[fromSeconds, (fromSeconds + toSeconds) / 2, toSeconds].map((seconds, index) => ({
			time_utc: T0 + seconds * 1000,
			lat: 35 + index / 100,
			lon: -118,
			baro_altitude_ft: 16_000 + index * 100
		}))
	);
}

describe('trackEdges', () => {
	it('marks a track that begins well after the clip, where its data begins', () => {
		const edges = trackEdges(new Map([['a7300d', track(295, 600)]]), CLIP, TOLERANCE);

		expect(edges).toEqual([
			{
				address: 'a7300d',
				side: 'start',
				time: T0 + 295_000,
				lat: 35,
				lon: -118,
				altitudeFt: 16_000
			}
		]);
	});

	it('marks a track that ends well before the clip', () => {
		const edges = trackEdges(new Map([['ae0021', track(0, 400)]]), CLIP, TOLERANCE);

		expect(edges.map((edge) => [edge.side, edge.time - T0])).toEqual([['end', 400_000]]);
	});

	it('marks nothing within the tolerance of the clip edges', () => {
		const edges = trackEdges(new Map([['a71aa5', track(30, 570)]]), CLIP, TOLERANCE);

		expect(edges).toEqual([]);
	});

	it('marks both ends of a track that covers only the middle of the clip', () => {
		const edges = trackEdges(new Map([['aa0fac', track(100, 500)]]), CLIP, TOLERANCE);

		expect(edges.map((edge) => edge.side)).toEqual(['start', 'end']);
	});

	it('marks nothing for a track with no altitude to draw', () => {
		const empty = new Track([
			{ time_utc: T0 + 300_000, lat: 35, lon: -118, baro_altitude_ft: null }
		]);

		expect(trackEdges(new Map([['a12345', empty]]), CLIP, TOLERANCE)).toEqual([]);
	});
});
