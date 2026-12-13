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
import { apartAt, closestApproachValues, latestAdvisory } from './readouts';
import { marksOf } from './timeline';
import { tracksByAddress } from './track';

const CHARLOTTE = '2026-11-29:a71aa5:01:58:34.2';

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
const cpa = event.cpa_utc ?? NaN;

describe('closestApproachValues', () => {
	it('shows the published distances apart', () => {
		expect(closestApproachValues(event)).toBe('0.52 nm · 213 ft');
	});

	it('is null for an event without a closest approach', () => {
		expect(closestApproachValues({ ...event, cpa_utc: null })).toBeNull();
	});
});

describe('apartAt', () => {
	it('shows the published values at the closest approach', () => {
		expect(apartAt(view, tracks, cpa + 200, 30)).toBe('0.52 nm · 213 ft');
	});

	it('measures from the drawn tracks at other moments', () => {
		expect(apartAt(view, tracks, cpa - 20_000, 30)).toMatch(/^\d\.\d\d nm · [\d,]+0 ft$/);
	});

	it('says why it cannot measure where a track has no position', () => {
		expect(apartAt(view, tracks, (clips[0]?.time_utc ?? 0) - 60_000, 30)).toBe(
			'not available, as one track has no position here'
		);
	});
});

describe('latestAdvisory', () => {
	const marks = marksOf(view);

	it('gives the event’s own latest advisory', () => {
		expect(latestAdvisory(marks, cpa)).toBe('Climb');
	});

	it('gives nothing before the first advisory', () => {
		expect(latestAdvisory(marks, event.start_utc - 1)).toBeUndefined();
	});
});
