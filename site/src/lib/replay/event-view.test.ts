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
import { advisoryChanges, eventView, headline, summary, type Segment } from './event-view';

const CHARLOTTE = '2026-11-29:a71aa5:01:58:34.2';
const UNPAIRED = '2026-11-29:a2c205:20:19:37.7';

async function rows<S extends Parameters<typeof readParquetRows>[1]>(path: string, columns: S) {
	return readParquetRows((await readFixture(path)).buffer, columns, { path });
}

const events = (await rows('ra/events/2026-11-29.parquet', EVENT_COLUMNS)) as EventRow[];
const messages = (await rows('ra/messages/2026-11-29.parquet', MESSAGE_COLUMNS)) as MessageRow[];
const clips = (await rows('ra/clips/2026-11-29.parquet', CLIP_COLUMNS)) as ClipRow[];

function eventOf(key: string): EventRow {
	const event = events.find((each) => each.event_key === key);
	if (event === undefined) throw new Error(`the fixture has no event ${key}`);
	return event;
}

function viewOf(key: string, extraClips: ClipRow[] = []) {
	const ownClips = clips.filter((clip) => clip.event_key === key);
	return eventView(eventOf(key), { events, messages }, [...ownClips, ...extraClips]);
}

function text(segments: Segment[]): string {
	return segments.map((segment) => segment.text).join('');
}

describe('eventView', () => {
	it('gives the paired Charlotte event its threat and partner', () => {
		const view = viewOf(CHARLOTTE);

		expect(view.partner?.address).toBe('a8c6e8');
		expect(view.aircraft.map((each) => [each.address, each.role, each.callsign])).toEqual([
			['a71aa5', 'advisory', 'JIA5599'],
			['a8c6e8', 'threat', 'PDT5829']
		]);
	});

	it('lists each change of advisory of both aircraft, in time order', () => {
		const view = viewOf(CHARLOTTE);

		expect(view.advisories.map((each) => [each.address, each.advisory])).toEqual([
			['a71aa5', 'Climb; Crossing Climb'],
			['a8c6e8', 'Descend; Crossing Descend'],
			['a71aa5', 'Climb'],
			['a8c6e8', 'Descend'],
			['a8c6e8', 'Clear of Conflict'],
			['a71aa5', 'Clear of Conflict'],
			['a8c6e8', 'Descend']
		]);
	});

	it('marks clipped aircraft other than the threats as nearby, never as threats', () => {
		const stranger = { ...clips[0], address: 'abc123' } as ClipRow;

		const view = viewOf(UNPAIRED, [stranger]);

		expect(view.aircraft.map((each) => [each.address, each.role])).toEqual([
			['a2c205', 'advisory'],
			['abc123', 'nearby']
		]);
	});
});

describe('advisoryChanges', () => {
	it('keeps a repeated advisory once', () => {
		const repeated = messages.filter((each) => each.event_key === CHARLOTTE);

		const kept = advisoryChanges(repeated);

		expect(kept.length).toBeLessThan(repeated.length);
		expect(kept.map((each) => each.advisory)).toEqual([
			'Climb; Crossing Climb',
			'Climb',
			'Clear of Conflict'
		]);
	});
});

describe('headline and summary', () => {
	it('say who broadcast what, whom it named and when they were closest', () => {
		const view = viewOf(CHARLOTTE);

		expect(headline(view)).toBe('JIA5599 broadcast “Climb; Crossing Climb” at 01:58:34 UTC');
		expect(text(summary(view))).toBe(
			'The CRJ9 a71aa5 named PDT5829 (E145) as its threat. PDT5829 broadcast its own advisory 0.3 s later. The two were closest at 01:59:03 UTC.'
		);
	});

	it('set the advisory aircraft’s address in the code font', () => {
		expect(summary(viewOf(CHARLOTTE))).toContainEqual({ text: 'a71aa5', code: true });
	});

	it('say plainly when an advisory named no aircraft', () => {
		expect(text(summary(viewOf(UNPAIRED)))).toBe('Its advisory named no other aircraft.');
	});
});
