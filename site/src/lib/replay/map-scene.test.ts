import { describe, expect, it } from 'vitest';
import { readParquetRows } from '#lib/data/parquet-rows.js';
import {
	CLIP_COLUMNS,
	EVENT_COLUMNS,
	MESSAGE_COLUMNS,
	type ClipRow,
	type EventRow,
	type MessageRow
} from '#lib/data/published-columns.js';
import { readFixture } from '#lib/testing/fixtures.js';
import { eventView } from './event-view';
import { distanceNm } from './geometry';
import {
	altitudeLabel,
	closestApproachLabel,
	closestApproachLine,
	combinedBounds,
	followCentre,
	zoomForScale
} from './map-scene';
import { MapTrack } from './map-track';
import { tracksByAddress } from './track';

const CHARLOTTE = '2026-11-29:a71aa5:01:58:34.2';
const GAP_LIMIT_S = 30;

async function rows<S extends Parameters<typeof readParquetRows>[1]>(path: string, columns: S) {
	return readParquetRows((await readFixture(path)).buffer, columns, { path });
}

const events = (await rows('ra/events/2026-11-29.parquet', EVENT_COLUMNS)) as EventRow[];
const messages = (await rows('ra/messages/2026-11-29.parquet', MESSAGE_COLUMNS)) as MessageRow[];
const clips = ((await rows('ra/clips/2026-11-29.parquet', CLIP_COLUMNS)) as ClipRow[]).filter(
	(clip) => clip.event_key === CHARLOTTE
);
const event = events.find((each) => each.event_key === CHARLOTTE) as EventRow;
const view = eventView(event, { events, messages }, clips);
const tracks = tracksByAddress(clips);
const mapTracks = new Map(
	[...tracks].map(([address, track]) => [address, new MapTrack(track, GAP_LIMIT_S)])
);
const cpa = event.cpa_utc ?? NaN;

describe('zoomForScale', () => {
	it('matches MapLibre’s scale at the equator', () => {
		// log2(2π × 6,378,137 m ÷ 1,852 m/nm ÷ (512 px × 0.0215 nm/px))
		expect(zoomForScale(0.0215, 0)).toBeCloseTo(10.940851, 6);
	});

	it('zooms out further north, where the map stretches the ground', () => {
		expect(zoomForScale(0.0215, 35.2)).toBeCloseTo(10.649515, 6);
	});

	it('zooms in one step to halve the distance a pixel covers', () => {
		expect(zoomForScale(0.01075, 35.2) - zoomForScale(0.0215, 35.2)).toBeCloseTo(1, 12);
	});
});

describe('followCentre', () => {
	it('centres halfway between the advisory aircraft and its threat', () => {
		const centre = followCentre(view, mapTracks, cpa);
		const own = mapTracks.get(event.address)?.markerAt(cpa)?.position;
		const threat = mapTracks.get(event.cpa_threat_address ?? '')?.markerAt(cpa)?.position;
		if (!centre || !own || !threat) throw new Error('the fixture must place both aircraft');

		expect(distanceNm(own[1], own[0], centre[1], centre[0])).toBeCloseTo(
			distanceNm(centre[1], centre[0], threat[1], threat[0]),
			9
		);
	});

	it('centres on the advisory aircraft when its threat has no track', () => {
		const ownOnly = new Map([[event.address, mapTracks.get(event.address) as MapTrack]]);

		expect(followCentre(view, ownOnly, cpa)).toEqual(
			mapTracks.get(event.address)?.markerAt(cpa)?.position
		);
	});

	it('has no centre when neither aircraft is drawn', () => {
		expect(followCentre(view, mapTracks, cpa - 3_600_000)).toBeNull();
	});
});

describe('closestApproachLine', () => {
	it('joins the two aircraft at the closest approach, the published distance apart', () => {
		const line = closestApproachLine(view, tracks);
		if (line === null) throw new Error('the fixture event must have a closest approach');
		const [own, threat] = line;

		expect(distanceNm(own[1], own[0], threat[1], threat[0])).toBeCloseTo(
			event.cpa_horizontal_nm ?? NaN,
			6
		);
	});

	it('is null for an event without a closest approach', () => {
		const without = { ...view, event: { ...event, cpa_utc: null, cpa_threat_address: null } };

		expect(closestApproachLine(without, tracks)).toBeNull();
	});
});

describe('combinedBounds', () => {
	it('spans every bounds given, skipping empty ones', () => {
		expect(
			combinedBounds([
				[
					[-81, 35],
					[-80.5, 35.2]
				],
				null,
				[
					[-81.2, 35.1],
					[-80.9, 35.4]
				]
			])
		).toEqual([
			[-81.2, 35],
			[-80.5, 35.4]
		]);
	});

	it('is null with nothing to span', () => {
		expect(combinedBounds([null])).toBeNull();
	});
});

describe('altitudeLabel', () => {
	it('rounds to the nearest 25 ft and points the way the aircraft is going', () => {
		expect(altitudeLabel({ altitudeFt: 6262.4, trend: 'descending' })).toBe('6,250 ft ↓');
		expect(altitudeLabel({ altitudeFt: 6263, trend: 'climbing' })).toBe('6,275 ft ↑');
	});

	it('has no arrow on a level line or a lone point', () => {
		expect(altitudeLabel({ altitudeFt: 6000, trend: 'level' })).toBe('6,000 ft');
		expect(altitudeLabel({ altitudeFt: 6000, trend: null })).toBe('6,000 ft');
	});
});

describe('closestApproachLabel', () => {
	const flat = [
		{ x: 100, y: 200 },
		{ x: 160, y: 200 }
	] as const;

	it('goes below a level line when the aircraft are above it', () => {
		expect(closestApproachLabel(flat, [{ x: 130, y: 180 }], 30)).toEqual({
			x: 130,
			y: 230,
			anchor: 'middle',
			above: false
		});
	});

	it('goes above a level line when the aircraft are below it', () => {
		expect(closestApproachLabel(flat, [{ x: 130, y: 215 }], 30)).toEqual({
			x: 130,
			y: 170,
			anchor: 'middle',
			above: true
		});
	});

	it('goes beside an upright line, away from the aircraft', () => {
		const upright = [
			{ x: 100, y: 200 },
			{ x: 100, y: 260 }
		] as const;

		expect(closestApproachLabel(upright, [{ x: 80, y: 230 }], 30)).toMatchObject({
			x: 130,
			y: 230,
			anchor: 'start'
		});
		expect(closestApproachLabel(upright, [{ x: 120, y: 230 }], 30)).toMatchObject({
			x: 70,
			anchor: 'end'
		});
	});

	it('goes below when there is nothing to avoid or no line to square to', () => {
		const point = [
			{ x: 100, y: 200 },
			{ x: 100, y: 200 }
		] as const;

		expect(closestApproachLabel(point, [], 30)).toEqual({
			x: 100,
			y: 230,
			anchor: 'middle',
			above: false
		});
	});
});
