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

export type Anchor = 'start' | 'middle' | 'end';

/** The scrubber's margin either side of its track, which drawings lined up under it share. */
export const SCRUBBER_PAD = 14;

/**
 * The narrowest a time drawing is drawn. A hidden one measures 0 wide, and below its margins
 * its time scale would run backwards.
 */
export const MIN_DRAWN_WIDTH = 120;

/** Return the width to draw at for a drawing measured MEASURED pixels wide. */
export function drawnWidth(measured: number): number {
	return Math.max(measured, MIN_DRAWN_WIDTH);
}

/** Average glyph widths at 11 px, for placing labels without measuring them. */
export const CHAR_WIDTH = { sans: 6, mono: 6.7 } as const;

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

/** Steps between time ticks, from the finest to the coarsest. */
const COARSEST_STEP_MS = 3_600_000;
const TIME_STEPS_MS = [
	30_000,
	60_000,
	120_000,
	300_000,
	600_000,
	900_000,
	1_800_000,
	COARSEST_STEP_MS
];

/** Room an HH:MM:SS tick label needs, with space either side. */
const TIME_TICK_SPACING = 8 * CHAR_WIDTH.mono + 16;

/**
 * Return UTC time ticks for WINDOW drawn across WIDTH units, on the finest
 * whole step whose labels keep clear of each other.
 */
export function timeTicks(window: Span, width: number): Tick[] {
	const span = window.end - window.start;
	const step =
		TIME_STEPS_MS.find((each) => (each / span) * width >= TIME_TICK_SPACING) ?? COARSEST_STEP_MS;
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

/** Space between a label and the mark it names, unless the label is centred on it. */
const LABEL_OFFSET = 4;

/** A label to place, with the rows and anchors it may take in order of preference. */
export interface LabelRequest {
	x: number;
	text: string;
	charWidth: number;
	options: readonly { row: number; anchor: Anchor }[];
}

export interface PlacedLabel {
	x: number;
	row: number;
	anchor: Anchor;
}

/**
 * Place each label at its first option that stays inside BOUNDS and clears
 * every label placed before it in the same row. Earlier requests win, and a
 * label with no such option is left out as undefined.
 */
export function placeLabels(
	requests: readonly LabelRequest[],
	bounds: [number, number]
): (PlacedLabel | undefined)[] {
	const taken: { row: number; extent: [number, number] }[] = [];
	return requests.map((request) => {
		for (const { row, anchor } of request.options) {
			const x = request.x + anchorOffset(anchor);
			const extent = labelExtent(x, request.text, anchor, request.charWidth);
			const inside = extent[0] >= bounds[0] && extent[1] <= bounds[1];
			const clear = taken.every(
				(other) => other.row !== row || !extentsOverlap(other.extent, extent)
			);
			if (inside && clear) {
				taken.push({ row, extent });
				return { x, row, anchor };
			}
		}
		return undefined;
	});
}

function anchorOffset(anchor: Anchor): number {
	if (anchor === 'start') return LABEL_OFFSET;
	if (anchor === 'end') return -LABEL_OFFSET;
	return 0;
}
