import { describe, expect, it } from 'vitest';
import type { EventRow, MessageRow } from '#lib/data/published-columns.js';
import type { EventView } from './event-view';
import {
	adjacentMark,
	advance,
	gapsOf,
	jumpsOf,
	keyAction,
	markNear,
	marksOf,
	relativeLabel,
	followWindow,
	initialWindow,
	type Span
} from './timeline';
import { Track, type TrackPoint } from './track';

const T0 = Date.parse('2026-11-29T01:58:34.240Z');
const CPA = T0 + 29_340;
const CLIP: Span = { start: T0 - 296_000, end: T0 + 356_000 };

function message(seconds: number, eventKey: string, advisory: string): MessageRow {
	return {
		time_utc: T0 + seconds * 1000,
		event_key: eventKey,
		advisory,
		address: eventKey.slice(11, 17)
	} as MessageRow;
}

function view(overrides: Partial<EventRow> = {}): EventView {
	const event = { event_key: 'k:a71aa5:x', start_utc: T0, cpa_utc: CPA, ...overrides } as EventRow;
	return {
		event,
		partner: null,
		aircraft: [],
		advisories: [
			message(0, 'k:a71aa5:x', 'Climb; Crossing Climb'),
			message(0.3, 'k:a8c6e8:y', 'Descend; Crossing Descend'),
			message(21, 'k:a71aa5:x', 'Climb'),
			message(36.5, 'k:a71aa5:x', 'Clear of Conflict')
		]
	};
}

function point(seconds: number, altitude: number | null): TrackPoint {
	return { time_utc: T0 + seconds * 1000, lat: 35, lon: -81, baro_altitude_ft: altitude };
}

/** A clip long enough that windows near its middle never meet its ends. */
const LONG_CLIP: Span = { start: T0 - 1_000_000, end: T0 + 1_000_000 };

describe('initialWindow', () => {
	it('spans four minutes about the centre by default', () => {
		const window = initialWindow(T0, 'focus', CLIP, CPA);

		expect([window.start, window.end]).toEqual([CPA - 120_000, CPA + 120_000]);
	});

	it('moves to show a start the default window leaves out, a little in from its edge', () => {
		const late = CPA + 200_000;

		const window = initialWindow(late, 'focus', LONG_CLIP, CPA);

		expect(window.start).toBe(late - 24_000);
		expect(window.end - window.start).toBe(240_000);
	});

	it('starts a little before a moment earlier than the default window, to play forward into', () => {
		const early = CPA - 300_000;

		const window = initialWindow(early, 'focus', LONG_CLIP, CPA);

		expect(window.start).toBe(early - 24_000);
		expect(window.end - window.start).toBe(240_000);
	});

	it('never reaches past the clip', () => {
		expect(initialWindow(CLIP.end, 'focus', CLIP, CPA).end).toBe(CLIP.end);
		expect(initialWindow(CLIP.start, 'focus', CLIP, CLIP.start).start).toBe(CLIP.start);
	});

	it('spans the whole clip when asked, or when the clip is shorter than the window', () => {
		expect(initialWindow(T0, 'clip', CLIP, CPA)).toEqual(CLIP);
		const short = { start: T0, end: T0 + 60_000 };
		expect(initialWindow(T0, 'focus', short, T0)).toEqual(short);
	});
});

describe('followWindow', () => {
	const current: Span = { start: T0 - 100_000, end: T0 + 140_000 };

	it('stays put while the moment is inside it, so a drag moves only the thumb', () => {
		expect(followWindow(current, current.start, CLIP)).toBe(current);
		expect(followWindow(current, T0, CLIP)).toBe(current);
		expect(followWindow(current, current.end, CLIP)).toBe(current);
	});

	it('pages forward when the moment passes its end, landing near the start', () => {
		const window = followWindow(current, current.end + 1, LONG_CLIP);

		expect(window).toEqual({ start: current.end + 1 - 24_000, end: current.end + 1 + 216_000 });
	});

	it('pages back when the moment passes its start, landing near the end', () => {
		const window = followWindow(current, current.start - 1, LONG_CLIP);

		expect(window.end).toBe(current.start - 1 + 24_000);
		expect(window.end - window.start).toBe(240_000);
	});

	it('never reaches past the clip', () => {
		expect(followWindow(current, CLIP.end, CLIP).end).toBe(CLIP.end);
		expect(followWindow(current, CLIP.start, CLIP).start).toBe(CLIP.start);
	});
});

describe('marksOf and jumpsOf', () => {
	it('marks each message, above the track for the event’s own aircraft', () => {
		expect(marksOf(view()).map((mark) => mark.own)).toEqual([true, false, true, true]);
	});

	it('offers the first advisory, the closest approach and Clear of Conflict, in time order', () => {
		expect(jumpsOf(view()).map((jump) => [jump.label, jump.time])).toEqual([
			['First advisory', T0],
			['Closest approach', CPA],
			['Clear of Conflict', T0 + 36_500]
		]);
	});

	it('offers no closest approach when none was measured', () => {
		expect(jumpsOf(view({ cpa_utc: null })).map((jump) => jump.label)).not.toContain(
			'Closest approach'
		);
	});
});

describe('adjacentMark', () => {
	const marks = marksOf(view());

	it('finds the next and previous mark', () => {
		expect(adjacentMark(marks, T0 + 5000, 1)).toBe(T0 + 21_000);
		expect(adjacentMark(marks, T0 + 5000, -1)).toBe(T0 + 300);
	});

	it('moves past a mark the replay is on', () => {
		expect(adjacentMark(marks, T0 + 21_000, 1)).toBe(T0 + 36_500);
	});

	it('finds nothing past either end', () => {
		expect(adjacentMark(marks, T0 + 60_000, 1)).toBeUndefined();
		expect(adjacentMark(marks, T0 - 1, -1)).toBeUndefined();
	});
});

describe('markNear', () => {
	const marks = marksOf(view());
	// One pixel for each 100 ms after T0.
	const toX = (time: number) => (time - T0) / 100;

	it('finds the mark nearest the pointer within reach', () => {
		expect(markNear(marks, 208, toX, 6)?.time).toBe(T0 + 21_000);
	});

	it('picks the closer of two marks inside reach', () => {
		expect(markNear(marks, 2, toX, 6)?.time).toBe(T0 + 300);
	});

	it('finds nothing beyond reach', () => {
		expect(markNear(marks, 100, toX, 6)).toBeUndefined();
	});

	it('finds nothing among no marks', () => {
		expect(markNear([], 0, toX, 6)).toBeUndefined();
	});
});

describe('keyAction', () => {
	it('follows the scrubber’s keyboard reference', () => {
		expect(keyAction('ArrowRight', false)).toEqual({ kind: 'step', seconds: 1 });
		expect(keyAction('ArrowLeft', true)).toEqual({ kind: 'step', seconds: -10 });
		expect(keyAction('PageDown', false)).toEqual({ kind: 'mark', direction: 1 });
		expect(keyAction('Home', false)).toEqual({ kind: 'edge', edge: 'start' });
		expect(keyAction(' ', false)).toEqual({ kind: 'toggle' });
	});

	it('leaves other keys to the browser', () => {
		expect(keyAction('Tab', false)).toBeUndefined();
	});
});

describe('advance', () => {
	it('moves time on at the chosen speed', () => {
		expect(advance(T0, 100, 4, CLIP)).toEqual({ now: T0 + 400, ended: false });
	});

	it('stops at the end of the clip', () => {
		expect(advance(CLIP.end - 10, 100, 16, CLIP)).toEqual({ now: CLIP.end, ended: true });
	});
});

describe('relativeLabel', () => {
	it('places the moment against the closest approach', () => {
		expect(relativeLabel(CPA - 12_000, view())).toBe('12 s before closest approach');
		expect(relativeLabel(CPA + 200, view())).toBe('at closest approach');
		expect(relativeLabel(CPA + 75_000, view())).toBe('1 min 15 s after closest approach');
	});

	it('places it against the first advisory when no closest approach was measured', () => {
		expect(relativeLabel(T0 + 3000, view({ cpa_utc: null }))).toBe('3 s after the first advisory');
	});
});

describe('gapsOf', () => {
	const window = { start: T0 - 100_000, end: T0 + 100_000 };

	it('finds a gap longer than the limit and a stretch without altitude', () => {
		const long = new Track([point(0, 5000), point(42, 5000)]);
		const missing = new Track([point(60, 5000), point(61, null), point(62, 5000)]);

		expect(gapsOf([long, missing], window, 30)).toEqual([
			{ start: T0, end: T0 + 42_000 },
			{ start: T0 + 60_000, end: T0 + 62_000 }
		]);
	});

	it('merges overlapping gaps of different aircraft', () => {
		const one = new Track([point(0, 5000), point(40, 5000)]);
		const other = new Track([point(20, 5000), point(60, 5000)]);

		expect(gapsOf([one, other], window, 30)).toEqual([{ start: T0, end: T0 + 60_000 }]);
	});

	it('finds nothing in a track drawn throughout', () => {
		expect(gapsOf([new Track([point(0, 5000), point(10, 5000)])], window, 30)).toEqual([]);
	});
});
