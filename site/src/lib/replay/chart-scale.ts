/**
 * Scales and paths for the replay's SVG drawings: the altitude chart, the
 * scrubber and the strip showing the whole clip.
 */

import { utcClock, wholeNumber } from '#lib/format.js';
import type { Span } from './timeline';
import type { TrackPoint } from './track';

export interface Tick {
	value: number;
	label: string;
}

/** A linear map from a domain of values onto a range of drawing units. */
export function linear(
	domain: [number, number],
	range: [number, number]
): (value: number) => number {
	const [d0, d1] = domain;
	const [r0, r1] = range;
	const span = d1 - d0;
	return (value) => (span === 0 ? r0 : r0 + ((value - d0) / span) * (r1 - r0));
}

/**
 * Return the altitude range a chart of RUNS inside WINDOW shows: the points'
 * extent with 250 ft either side, widened to whole 500 ft. Undefined when no
 * point falls inside the window.
 */
export function altitudeRange(
	runs: readonly TrackPoint[][],
	window: Span
): [number, number] | undefined {
	let low = Infinity;
	let high = -Infinity;
	for (const run of runs) {
		for (const point of run) {
			if (
				point.baro_altitude_ft === null ||
				point.time_utc < window.start ||
				point.time_utc > window.end
			) {
				continue;
			}
			low = Math.min(low, point.baro_altitude_ft);
			high = Math.max(high, point.baro_altitude_ft);
		}
	}
	if (low === Infinity) {
		return undefined;
	}
	return [Math.floor((low - 250) / 500) * 500, Math.ceil((high + 250) / 500) * 500];
}

/** Return altitude ticks every 1,000 ft, or every 2,000 ft over a range of more than 4,000 ft. */
export function altitudeTicks([low, high]: [number, number]): Tick[] {
	const step = high - low > 4000 ? 2000 : 1000;
	const ticks: Tick[] = [];
	for (let value = Math.ceil(low / step) * step; value <= high; value += step) {
		ticks.push({ value, label: wholeNumber(value) });
	}
	return ticks;
}

/** Return UTC time ticks on whole 30 s, or whole 2 min over a window of more than 5 min. */
export function timeTicks(window: Span): Tick[] {
	const step = window.end - window.start > 300_000 ? 120_000 : 30_000;
	const ticks: Tick[] = [];
	for (let value = Math.ceil(window.start / step) * step; value <= window.end; value += step) {
		ticks.push({ value, label: utcClock(value) });
	}
	return ticks;
}

/**
 * Return an SVG path drawing each run as its own line, so the path breaks
 * wherever the runs do. Only points inside WINDOW are drawn.
 */
export function runsPath(
	runs: readonly TrackPoint[][],
	window: Span,
	project: (point: TrackPoint) => [number, number]
): string {
	const parts: string[] = [];
	for (const run of runs) {
		const inside = run.filter(
			(point) => point.time_utc >= window.start && point.time_utc <= window.end
		);
		if (inside.length === 0) continue;
		const coordinates = inside.map((point) => project(point).map(round).join(','));
		parts.push(`M${coordinates.join(' L')}`);
	}
	return parts.join(' ');
}

function round(value: number): number {
	return Math.round(value * 10) / 10;
}

export type Anchor = 'start' | 'middle' | 'end';

/** Average glyph widths at 11 px, for placing labels without measuring them. */
export const CHAR_WIDTH = { sans: 6, mono: 6.7 } as const;

/** Return the horizontal extent of TEXT drawn at X with ANCHOR, as [left, right]. */
export function labelExtent(
	x: number,
	text: string,
	anchor: Anchor,
	charWidth: number
): [number, number] {
	const width = text.length * charWidth;
	if (anchor === 'start') return [x, x + width];
	if (anchor === 'end') return [x - width, x];
	return [x - width / 2, x + width / 2];
}

/** Whether two extents overlap, with GAP units of space required between them. */
export function extentsOverlap(a: [number, number], b: [number, number], gap = 4): boolean {
	return a[0] < b[1] + gap && b[0] < a[1] + gap;
}
