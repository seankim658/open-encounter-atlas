/**
 * What a date's hour band shows across the UTC day. A quiet day marks each
 * event, or both events of an encounter once, at its first message. A busy
 * day, whose marks would run together, counts its events by hour instead.
 */

import type { EventRow } from '#lib/data/published-columns.js';
import { utcClock } from '#lib/format.js';
import { extentsOverlap, labelExtent, type Anchor } from '#lib/replay/chart-scale.js';
import { DEFAULT_OPTIONS, listItems } from './event-list';

const MILLISECONDS_PER_DAY = 86_400_000;

/** A day with more marks than this shows its events by hour, since its marks would run together. */
export const MAX_MARKS = 12;

const HOURS = 24;

export type MarkKind = 'encounter' | 'threat-named' | 'no-threat';

export interface BandMark {
	key: string;
	/** Where the first message falls in the UTC day, from 0 at midnight to 1 at the next. */
	at: number;
	kind: MarkKind;
	/** The first message's time as HH:MM, UTC, with the encounter's event count. */
	label: string;
}

/** Count EVENTS, which all belong to DATE, by the UTC hour of their first message. */
export function hourCounts(events: readonly EventRow[], date: string): number[] {
	const counts = new Array<number>(HOURS).fill(0);
	for (const event of events) {
		const hour = Math.min(HOURS - 1, Math.floor(dayFraction(event.start_utc, date) * HOURS));
		counts[hour] = (counts[hour] ?? 0) + 1;
	}
	return counts;
}

/** Return the marks of EVENTS, which all belong to DATE, earliest first. */
export function bandMarks(events: readonly EventRow[], date: string): BandMark[] {
	return listItems(events, DEFAULT_OPTIONS).map((item) => {
		const first = item.kind === 'event' ? item.event : item.events[0];
		const at = dayFraction(first.start_utc, date);
		const time = utcClock(first.start_utc).slice(0, 5);
		if (item.kind === 'encounter') {
			return { key: item.encounterKey, at, kind: 'encounter', label: `${time} · 2` };
		}
		const kind = first.threat_addresses.length > 0 ? 'threat-named' : 'no-threat';
		return { key: first.event_key, at, kind, label: time };
	});
}

export interface PlacedBandLabel {
	/** Where the label's anchor sits, in pixels from the band's left edge. */
	x: number;
	anchor: Extract<Anchor, 'start' | 'end'>;
}

/** The width of one character of a label, in pixels, at the band's 12px monospace. */
const LABEL_CHAR_WIDTH = 7.3;

/** Space between a label and the middle of its mark, clear of the widest mark. */
const LABEL_GAP = 14;

/**
 * Place the label of each of MARKS on a band WIDTH pixels wide: right of its mark, else left,
 * inside the band and clear of the labels placed before it. A label with no room is left out
 * as undefined.
 */
export function placeBandLabels(
	marks: readonly BandMark[],
	width: number
): (PlacedBandLabel | undefined)[] {
	const taken: [number, number][] = [];
	return marks.map((mark) => {
		const middle = mark.at * width;
		const options: PlacedBandLabel[] = [
			{ x: middle + LABEL_GAP, anchor: 'start' },
			{ x: middle - LABEL_GAP, anchor: 'end' }
		];
		for (const option of options) {
			const extent = labelExtent(option.x, mark.label, option.anchor, LABEL_CHAR_WIDTH);
			const inside = extent[0] >= 0 && extent[1] <= width;
			if (inside && taken.every((other) => !extentsOverlap(other, extent))) {
				taken.push(extent);
				return option;
			}
		}
		return undefined;
	});
}

/** Return where TIME, in milliseconds, falls in DATE's UTC day, from 0 at its midnight to 1 at the next. */
export function dayFraction(time: number, date: string): number {
	const midnight = Date.parse(`${date}T00:00:00Z`);
	return Math.min(1, Math.max(0, (time - midnight) / MILLISECONDS_PER_DAY));
}
