import { describe, expect, it } from 'vitest';
import type { Aircraft } from '#lib/replay/event-view.js';
import { MapTrack } from '#lib/replay/map-track.js';
import { Track, type TrackPoint } from '#lib/replay/track.js';
import { closestApproachFeatures, frameFeatures, trackFeatures } from './replay-layers';

const T0 = Date.parse('2026-11-29T01:58:00Z');

function point(seconds: number, lat: number): TrackPoint {
	return { time_utc: T0 + seconds * 1000, lat, lon: -81, baro_altitude_ft: 6000 };
}

function aircraft(address: string, role: Aircraft['role']): Aircraft {
	return { address, role, callsign: null, aircraftType: null, clipped: true };
}

const tracks = new Map([
	['a71aa5', new MapTrack(new Track([point(0, 35), point(10, 35.01)]), 30)],
	['a0b1c2', new MapTrack(new Track([point(0, 35.1), point(10, 35.11)]), 30)],
	['abc123', new MapTrack(new Track([point(5, 35.2)]), 30)]
]);
const view = {
	aircraft: [
		aircraft('a71aa5', 'advisory'),
		aircraft('a0b1c2', 'threat'),
		aircraft('abc123', 'nearby')
	]
};

describe('trackFeatures', () => {
	it('splits each track at the moment shown, labelled by role and part', () => {
		const { features } = trackFeatures(view, tracks, T0 + 5000);
		const summary = features.map((each) => [
			each.properties.role,
			each.properties.part,
			each.geometry.type
		]);

		expect(summary).toEqual([
			['nearby', 'flown', 'Point'],
			['threat', 'ahead', 'LineString'],
			['threat', 'flown', 'LineString'],
			['advisory', 'ahead', 'LineString'],
			['advisory', 'flown', 'LineString']
		]);
	});

	it('skips an aircraft with no clipped track', () => {
		const withMissing = { aircraft: [...view.aircraft, aircraft('ffffff', 'nearby')] };

		expect(trackFeatures(withMissing, tracks, T0).features).toHaveLength(
			trackFeatures(view, tracks, T0).features.length
		);
	});
});

describe('closestApproachFeatures', () => {
	it('draws the line with a point at each end', () => {
		const { features } = closestApproachFeatures([
			[-81, 35],
			[-80.99, 35.01]
		]);

		expect(features.map((each) => each.geometry)).toEqual([
			{
				type: 'LineString',
				coordinates: [
					[-81, 35],
					[-80.99, 35.01]
				]
			},
			{ type: 'Point', coordinates: [-81, 35] },
			{ type: 'Point', coordinates: [-80.99, 35.01] }
		]);
	});

	it('draws nothing without a closest approach', () => {
		expect(closestApproachFeatures(null).features).toEqual([]);
	});
});

describe('frameFeatures', () => {
	it('outlines the bounds as a closed ring', () => {
		const { features } = frameFeatures([
			[-81, 35],
			[-80, 36]
		]);

		expect(features[0]?.geometry).toEqual({
			type: 'Polygon',
			coordinates: [
				[
					[-81, 35],
					[-80, 35],
					[-80, 36],
					[-81, 36],
					[-81, 35]
				]
			]
		});
	});
});
