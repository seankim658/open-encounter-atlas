/**
 * The map of a date's events: the region's outline, projected once, and a
 * mark at the first position of each event, or one for both events of an
 * encounter.
 *
 * Marks and labels are placed as fractions of the map, so a page can draw
 * them over it at any size and keep their text at a readable size.
 */

import type { EventRow } from '#lib/data/published-columns.js';
import { utcClock } from '#lib/format.js';
import { albers } from '#lib/map/albers.js';
import { extentsOverlap, labelExtent } from '#lib/replay/chart-scale.js';
import { DEFAULT_OPTIONS, listItems } from './event-list';
import type { MarkKind } from './hour-band';
import outline from './outline.json';

/** The map's width in its own units, which only set its shape and the outline's precision. */
const FRAME_WIDTH = 1000;
const FRAME_PADDING = 16;

export interface MapFrame {
	width: number;
	height: number;
	/** The outline as one SVG path, in the frame's units. */
	path: string;
	/** Where LON and LAT fall on the map, as fractions of its width and height. */
	place: (lon: number, lat: number) => [number, number];
}

export interface MapMark {
	key: string;
	x: number;
	y: number;
	kind: MarkKind;
	label: string;
}

export interface PlacedMapLabel {
	/** Where the label's anchor sits, in pixels from the map's left edge. */
	x: number;
	/** The label's middle, in pixels from the map's top edge. */
	y: number;
	anchor: 'start' | 'end';
}

export const DAY_MAP: MapFrame = mapFrame(outline.rings);

/** Return the marks of EVENTS, earliest first. */
export function mapMarks(events: readonly EventRow[]): MapMark[] {
	return listItems(events, DEFAULT_OPTIONS).map((item) => {
		const first = item.kind === 'event' ? item.event : item.events[0];
		const [x, y] = DAY_MAP.place(first.lon, first.lat);
		const time = utcClock(first.start_utc).slice(0, 5);
		if (item.kind === 'encounter') {
			return { key: item.encounterKey, x, y, kind: 'encounter', label: `${time} · encounter` };
		}
		if (first.threat_addresses.length > 0) {
			return { key: first.event_key, x, y, kind: 'threat-named', label: time };
		}
		return { key: first.event_key, x, y, kind: 'no-threat', label: `${time} · no threat named` };
	});
}

const LABEL_CHAR_WIDTH = 6.8;
const LABEL_HEIGHT = 18;
/** Space between a label and the middle of its mark, clear of the widest mark. */
const LABEL_GAP = 14;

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
	const taken: { x: [number, number]; y: [number, number] }[] = [];
	return marks.map((mark) => {
		const middle = mark.x * width;
		const y = mark.y * height;
		const rows: [number, number] = [y - LABEL_HEIGHT / 2, y + LABEL_HEIGHT / 2];
		const options: PlacedMapLabel[] = [
			{ x: middle + LABEL_GAP, y, anchor: 'start' },
			{ x: middle - LABEL_GAP, y, anchor: 'end' }
		];
		for (const option of options) {
			const extent = labelExtent(option.x, mark.label, option.anchor, LABEL_CHAR_WIDTH);
			const inside = extent[0] >= 0 && extent[1] <= width && rows[0] >= 0 && rows[1] <= height;
			const clear = taken.every(
				(other) => !extentsOverlap(other.x, extent) || !extentsOverlap(other.y, rows, 0)
			);
			if (inside && clear) {
				taken.push({ x: extent, y: rows });
				return option;
			}
		}
		return undefined;
	});
}

function mapFrame(rings: readonly (readonly (readonly number[])[])[]): MapFrame {
	const projected = rings.map((ring) => ring.map(([lon = 0, lat = 0]) => albers(lon, lat)));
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
	const path = projected
		.map((ring) => {
			const [first, ...rest] = ring.map(toFrame).map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`);
			return `M${first ?? ''}L${rest.join('L')}Z`;
		})
		.join('');
	return {
		width: FRAME_WIDTH,
		height,
		path,
		place: (lon, lat) => {
			const [x, y] = toFrame(albers(lon, lat));
			return [x / FRAME_WIDTH, y / height];
		}
	};
}
