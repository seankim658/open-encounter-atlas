/**
 * The separation a replay computes at an event's published closest approach
 * must match the published values within their rounding. The browser
 * interpolates the published tracks on its own, so agreement checks both it
 * and the advisory stage.
 */

import { describe, expect, it } from 'vitest';
import { parseDetectionConfig } from '#lib/data/detection-config.js';
import { readParquetRows } from '#lib/data/parquet-rows.js';
import { CLIP_COLUMNS, EVENT_COLUMNS, type EventRow } from '#lib/data/published-columns.js';
import { parsePublishIndex } from '#lib/data/publish-index.js';
import { okEntryOf, readFixture, readFixtureIndex } from '#lib/testing/fixtures.js';
import { separationAt, tracksByAddress } from './track';

const EVENTS_PATH = 'ra/events/2026-11-29.parquet';

// The stage measured at its exact time, but cpa_utc is published to the
// microsecond. Half a microsecond at 1,000 knots of closing speed moves the
// aircraft 1.4e-7 nm apart, so horizontal distances agree to 6 decimals.
const HORIZONTAL_DECIMALS = 6;
const CLIPS_PATH = 'ra/clips/2026-11-29.parquet';

async function fixtureEvents(): Promise<EventRow[]> {
	const bytes = (await readFixture(EVENTS_PATH)).buffer;
	return readParquetRows(bytes, EVENT_COLUMNS, { path: EVENTS_PATH });
}

async function fixtureGapLimit(): Promise<number> {
	const entry = okEntryOf(parsePublishIndex(await readFixtureIndex()));
	const path = `config/${entry.config_sha256}.toml`;
	const config = parseDetectionConfig((await readFixture(path)).buffer, path);
	return config.ra.cpa_max_gap_seconds;
}

async function eventTracks(eventKey: string): Promise<ReturnType<typeof tracksByAddress>> {
	const bytes = (await readFixture(CLIPS_PATH)).buffer;
	const rows = await readParquetRows(bytes, CLIP_COLUMNS, {
		path: CLIPS_PATH,
		filter: { event_key: { $eq: eventKey } }
	});
	return tracksByAddress(rows);
}

const events = await fixtureEvents();
const measured = events.filter((event) => event.cpa_method !== null);

describe('the replay separation at each published closest approach', () => {
	it('is checked on every fixture event that has one', () => {
		expect(measured.map((event) => event.address)).toEqual(['a71aa5', 'a8c6e8']);
	});

	it.each(measured.map((event) => [event.event_key, event] as const))(
		'matches the published values of %s',
		async (eventKey, event) => {
			const tracks = await eventTracks(eventKey);
			const own = tracks.get(event.address);
			const threat = tracks.get(event.cpa_threat_address ?? '');
			if (own === undefined || threat === undefined || event.cpa_utc === null) {
				throw new Error(`${eventKey} must have clips of both aircraft and a closest approach time`);
			}

			const result = separationAt(own, threat, event.cpa_utc);

			expect(result).not.toBeNull();
			expect(result?.horizontalNm).toBeCloseTo(event.cpa_horizontal_nm ?? NaN, HORIZONTAL_DECIMALS);
			expect(Math.round(result?.verticalFt ?? NaN)).toBe(event.cpa_vertical_ft);
			expect(Math.round(result?.slantFt ?? NaN)).toBe(event.cpa_slant_ft);
			expect(Math.ceil(result?.maxGapS ?? NaN)).toBe(event.cpa_max_gap_s);
			expect(result?.maxGapS).toBeLessThanOrEqual(await fixtureGapLimit());
		}
	);
});
