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
	followedAddress,
	followedMarker,
	followedPosition,
	metresPerPixel,
	pointAhead,
	screenHeadingDeg,
	trendArrow,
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

describe('followedPosition', () => {
	it('follows the advisory aircraft or the threat its closest approach names', () => {
		expect(followedPosition(view, mapTracks, cpa, 'advisory')).toEqual(
			mapTracks.get(event.address)?.markerAt(cpa)?.position
		);
		expect(followedPosition(view, mapTracks, cpa, 'threat')).toEqual(
			mapTracks.get(event.cpa_threat_address ?? '')?.markerAt(cpa)?.position
		);
	});

	it('holds still, with no position, when the followed aircraft is not drawn', () => {
		const ownOnly = new Map([[event.address, mapTracks.get(event.address) as MapTrack]]);

		expect(followedPosition(view, ownOnly, cpa, 'threat')).toBeNull();
		expect(followedPosition(view, mapTracks, cpa - 3_600_000, 'advisory')).toBeNull();
	});

	it('has no threat to follow for an event that reports none', () => {
		const alone = { ...view, event: { ...event, cpa_threat_address: null }, aircraft: [] };

		expect(followedAddress(alone, 'threat')).toBeUndefined();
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

	it('raises each end to the altitude of its aircraft, the published height apart', () => {
		const line = closestApproachLine(view, tracks);
		if (line === null) throw new Error('the fixture event must have a closest approach');

		expect(Math.abs(line[0][2] - line[1][2])).toBeCloseTo(event.cpa_vertical_ft ?? NaN, -1);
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
	it('shows the altitude to the nearest 25 feet', () => {
		expect(altitudeLabel({ altitudeFt: 6262.4 })).toBe('6,250 ft');
		expect(altitudeLabel({ altitudeFt: 6263 })).toBe('6,275 ft');
	});
});

describe('trendArrow', () => {
	it('shows a climb or descent as an arrow, and level or no trend as nothing', () => {
		expect(trendArrow({ trend: 'climbing' })).toBe('↑');
		expect(trendArrow({ trend: 'descending' })).toBe('↓');
		expect(trendArrow({ trend: 'level' })).toBe('');
		expect(trendArrow({ trend: null })).toBe('');
	});
});

describe('closestApproachLabel', () => {
	const flat = [
		{ x: 100, y: 200 },
		{ x: 160, y: 200 }
	] as const;
	const size = { width: 120, height: 30 };

	it('goes below the middle of the line when nothing is there', () => {
		expect(closestApproachLabel(flat, size, [], 16)).toEqual({
			box: { left: 70, top: 216, right: 190, bottom: 246 },
			place: 0
		});
	});

	it('goes above when something sits below the line', () => {
		const below = { left: 120, top: 210, right: 140, bottom: 240 };

		expect(closestApproachLabel(flat, size, [below], 16).box).toMatchObject({
			top: 154,
			bottom: 184
		});
	});

	it('steps further out when both nearest places are taken', () => {
		const near = [
			{ left: 0, top: 210, right: 300, bottom: 240 },
			{ left: 0, top: 160, right: 300, bottom: 190 }
		];

		expect(closestApproachLabel(flat, size, near, 16).box).toMatchObject({ top: 248 });
	});

	it('clears aircraft labels when the two aircraft are almost on top of each other', () => {
		const ends = [
			{ x: 400, y: 300 },
			{ x: 401, y: 303 }
		] as const;
		const labels = [
			{ left: 300, top: 260, right: 390, bottom: 293 },
			{ left: 410, top: 262, right: 500, bottom: 295 }
		];

		const { box } = closestApproachLabel(ends, size, labels, 16);

		expect(box.top).toBeGreaterThan(301);
	});

	it('stays where it was while that place is clear, even when a nearer one is', () => {
		const choice = closestApproachLabel(flat, size, [], 16, 1);

		expect(choice).toMatchObject({ place: 1, box: { top: 154 } });
	});

	it('leaves the place it was in once something covers it', () => {
		const above = { left: 120, top: 150, right: 140, bottom: 180 };

		expect(closestApproachLabel(flat, size, [above], 16, 1).place).toBe(0);
	});

	it('takes the place overlapping least when none is clear', () => {
		const everywhere = { left: 0, top: 0, right: 1000, bottom: 1000 };
		const lessBelow = { left: 0, top: 216, right: 1000, bottom: 230 };

		const { box } = closestApproachLabel(flat, size, [everywhere, lessBelow], 16);

		expect(box.top).toBeLessThan(200);
	});
});

describe('followedMarker', () => {
	it('gives the altitude of the followed aircraft with its position', () => {
		const marker = followedMarker(view, mapTracks, cpa, 'advisory');

		expect(marker?.position).toEqual(followedPosition(view, mapTracks, cpa, 'advisory'));
		expect(marker?.altitudeFt).toBeGreaterThan(0);
	});
});

describe('metresPerPixel', () => {
	it('undoes zoomForScale', () => {
		expect(metresPerPixel(zoomForScale(0.0215, 35), 35)).toBeCloseTo(0.0215 * 1852, 9);
	});
});

describe('pointAhead', () => {
	it('steps the given distance along the heading', () => {
		const [lon, lat] = pointAhead([-81, 35], 0, 1852);

		expect(lon).toBe(-81);
		expect((lat - 35) * 60).toBeCloseTo(1, 2);
	});
});

describe('screenHeadingDeg', () => {
	it('measures clockwise from straight up the screen', () => {
		expect(screenHeadingDeg({ x: 0, y: 0 }, { x: 0, y: -10 })).toBeCloseTo(0, 9);
		expect(screenHeadingDeg({ x: 0, y: 0 }, { x: 10, y: 0 })).toBeCloseTo(90, 9);
		expect(screenHeadingDeg({ x: 0, y: 0 }, { x: 0, y: 10 })).toBeCloseTo(180, 9);
		expect(screenHeadingDeg({ x: 0, y: 0 }, { x: -10, y: 0 })).toBeCloseTo(270, 9);
	});
});
