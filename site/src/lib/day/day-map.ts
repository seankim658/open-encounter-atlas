/**
 * The map of a date's events: the region's outline and state lines,
 * projected once, the large hub airports, and a mark at the first position
 * of each event, or one for both events of an encounter.
 *
 * Marks and labels are placed as fractions of the map, so a page can draw
 * them over it at any size and keep their text at a readable size.
 */

import type { EventRow } from '#lib/data/published-columns.js';
import { utcClock } from '#lib/format.js';
import { albers } from '#lib/map/albers.js';
import { extentsOverlap, labelExtent } from '#lib/replay/chart-scale.js';
import { allItems, eventsOf } from './event-list';
import type { MarkKind } from './hour-band';
import airports from './airports.json';
import outline from './outline.json';
import states from './states.json';

/** The map's width in its own units, which only set its shape and the outline's precision. */
const FRAME_WIDTH = 1000;
const FRAME_PADDING = 16;

export interface MapFrame {
	width: number;
	height: number;
	/** The outline as one SVG path, in the frame's units. */
	path: string;
	/** The lines between states as one SVG path, in the frame's units. */
	statesPath: string;
	/** Where LON and LAT fall on the map, as fractions of its width and height. */
	place: (lon: number, lat: number) => [number, number];
}

export interface MapMark {
	key: string;
	x: number;
	y: number;
	kind: MarkKind;
	label: string;
	/** The event marked, or both events of an encounter, earliest first. */
	events: readonly EventRow[];
}

export interface PlacedMapLabel {
	/** Where the label's anchor sits, in pixels from the map's left edge. */
	x: number;
	/** The label's middle, in pixels from the map's top edge. */
	y: number;
	anchor: 'start' | 'end';
}

/** A large hub airport, placed as fractions of the map's width and height. */
export interface AirportMark {
	code: string;
	name: string;
	x: number;
	y: number;
}

/** Where an airport's code sits: beside its square, or centred above or below it. */
export interface PlacedCode {
	x: number;
	y: number;
	anchor: 'start' | 'end' | 'middle';
}

/** The event marks and their placed labels, which airport codes keep clear of. */
export interface MapEvents {
	marks: readonly MapMark[];
	labels: readonly (PlacedMapLabel | undefined)[];
}

export interface MapSize {
	width: number;
	height: number;
}

export const DAY_MAP: MapFrame = mapFrame(outline.rings, states.lines);

export const AIRPORT_MARKS: readonly AirportMark[] = airports.airports.map((airport) => {
	const [x, y] = DAY_MAP.place(airport.lon, airport.lat);
	return { code: airport.code, name: airport.name, x, y };
});

/** Return the marks of DAY_EVENTS, earliest first. */
export function mapMarks(dayEvents: readonly EventRow[]): MapMark[] {
	return allItems(dayEvents).map((item) => {
		const first = item.kind === 'event' ? item.event : item.events[0];
		const events = eventsOf(item);
		const [x, y] = DAY_MAP.place(first.lon, first.lat);
		const time = utcClock(first.start_utc).slice(0, 5);
		if (item.kind === 'encounter') {
			return {
				key: item.encounterKey,
				x,
				y,
				kind: 'encounter',
				label: `${time} · encounter`,
				events
			};
		}
		if (first.threat_addresses.length > 0) {
			return { key: first.event_key, x, y, kind: 'threat-named', label: time, events };
		}
		return {
			key: first.event_key,
			x,
			y,
			kind: 'no-threat',
			label: `${time} · no threat named`,
			events
		};
	});
}

const LABEL_CHAR_WIDTH = 6.8;
const LABEL_HEIGHT = 18;
/** Space between a label and the middle of its mark, clear of the widest mark. */
const LABEL_GAP = 14;
/** Half the widest event mark, which a code keeps clear of. */
const MARK_HALF = 9;
const CODE_CHAR_WIDTH = 6.6;
const CODE_HEIGHT = 14;
/** Space between an airport's square and the start of its code beside it. */
const CODE_GAP = 5;
/** How far a code centred above or below a square sits from it. */
const CODE_ROW = 10;
const SQUARE_HALF = 3;

interface Box {
	x: [number, number];
	y: [number, number];
}

/**
 * Place the label of each of MARKS on a map WIDTH by HEIGHT pixels: right of its mark, else
 * left, inside the map and clear of the labels placed before it. A label with no room is left
 * out as undefined.
 */
export function placeMapLabels(
	marks: readonly MapMark[],
	width: number,
	height: number
): (PlacedMapLabel | undefined)[] {
	const taken: Box[] = [];
	return marks.map((mark) => {
		const middle = mark.x * width;
		const y = mark.y * height;
		const options: PlacedMapLabel[] = [
			{ x: middle + LABEL_GAP, y, anchor: 'start' },
			{ x: middle - LABEL_GAP, y, anchor: 'end' }
		];
		const found = firstClear(options, (option) => labelBox(option, mark.label), taken, {
			width,
			height
		});
		if (found !== undefined) taken.push(found.box);
		return found?.option;
	});
}

/**
 * Place the code of each of AIRPORTS on a map of SIZE in pixels: right of its square, else left,
 * above or below, inside the map and clear of EVENTS, every square and the codes placed before
 * it. A code with no room is left out as undefined, though its square still shows.
 */
export function placeAirportCodes(
	airports: readonly AirportMark[],
	events: MapEvents,
	size: MapSize
): (PlacedCode | undefined)[] {
	const at = (item: { x: number; y: number }): [number, number] => [
		item.x * size.width,
		item.y * size.height
	];
	const taken: Box[] = [
		...events.marks.map((mark) => around(at(mark), MARK_HALF)),
		...events.labels.flatMap((label, index) => {
			const text = events.marks[index]?.label;
			return label === undefined || text === undefined ? [] : [labelBox(label, text)];
		})
	];
	const squares = airports.map((airport) => around(at(airport), SQUARE_HALF));
	return airports.map((airport, index) => {
		const [x, y] = at(airport);
		const options: PlacedCode[] = [
			{ x: x + CODE_GAP, y, anchor: 'start' },
			{ x: x - CODE_GAP, y, anchor: 'end' },
			{ x, y: y - CODE_ROW, anchor: 'middle' },
			{ x, y: y + CODE_ROW, anchor: 'middle' }
		];
		// A code sits nearer its own square than the space kept between labels.
		const others = [...taken, ...squares.filter((_, other) => other !== index)];
		const found = firstClear(options, (option) => codeBox(option, airport.code), others, size);
		if (found !== undefined) taken.push(found.box);
		return found?.option;
	});
}

/** Return the first of OPTIONS whose box lies inside SIZE and clear of TAKEN, with its box. */
function firstClear<T>(
	options: readonly T[],
	boxOf: (option: T) => Box,
	taken: readonly Box[],
	size: MapSize
): { option: T; box: Box } | undefined {
	for (const option of options) {
		const box = boxOf(option);
		const inside =
			box.x[0] >= 0 && box.x[1] <= size.width && box.y[0] >= 0 && box.y[1] <= size.height;
		const clear = taken.every(
			(other) => !extentsOverlap(other.x, box.x) || !extentsOverlap(other.y, box.y, 0)
		);
		if (inside && clear) return { option, box };
	}
	return undefined;
}

function labelBox(label: PlacedMapLabel, text: string): Box {
	return {
		x: labelExtent(label.x, text, label.anchor, LABEL_CHAR_WIDTH),
		y: [label.y - LABEL_HEIGHT / 2, label.y + LABEL_HEIGHT / 2]
	};
}

function codeBox(code: PlacedCode, text: string): Box {
	return {
		x: labelExtent(code.x, text, code.anchor, CODE_CHAR_WIDTH),
		y: [code.y - CODE_HEIGHT / 2, code.y + CODE_HEIGHT / 2]
	};
}

function around([x, y]: [number, number], half: number): Box {
	return { x: [x - half, x + half], y: [y - half, y + half] };
}

type Line = readonly (readonly number[])[];

function mapFrame(rings: readonly Line[], lines: readonly Line[]): MapFrame {
	const projected = rings.map(projectLine);
	const points = projected.flat();
	const xs = points.map(([x]) => x);
	const ys = points.map(([, y]) => y);
	const [left, top] = [Math.min(...xs), Math.min(...ys)];
	const scale = (FRAME_WIDTH - 2 * FRAME_PADDING) / (Math.max(...xs) - left);
	const height = Math.round((Math.max(...ys) - top) * scale + 2 * FRAME_PADDING);
	const toFrame = ([x, y]: [number, number]): [number, number] => [
		(x - left) * scale + FRAME_PADDING,
		(y - top) * scale + FRAME_PADDING
	];
	return {
		width: FRAME_WIDTH,
		height,
		path: svgPath(
			projected.map((ring) => ring.map(toFrame)),
			'Z'
		),
		statesPath: svgPath(
			lines.map((line) => projectLine(line).map(toFrame)),
			''
		),
		place: (lon, lat) => {
			const [x, y] = toFrame(albers(lon, lat));
			return [x / FRAME_WIDTH, y / height];
		}
	};
}

function projectLine(line: Line): [number, number][] {
	return line.map(([lon = 0, lat = 0]) => albers(lon, lat));
}

/** Return LINES as one SVG path, each ending with END, such as Z to close a ring. */
function svgPath(lines: readonly [number, number][][], end: string): string {
	return lines
		.map((line) => {
			const [first, ...rest] = line.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`);
			return `M${first ?? ''}L${rest.join('L')}${end}`;
		})
		.join('');
}
