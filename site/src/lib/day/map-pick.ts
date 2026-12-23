/**
 * What a click on the date map picks up, and where its panel goes.
 *
 * A click takes the mark nearest the pointer and every mark touching that
 * one. It does not follow touching marks any further, since on a busy day
 * a chain of them can run the length of a coast.
 */

import type { MapMark, MapSize } from './day-map';

/** A position on the map, in pixels from its top left corner. */
export interface MapPoint {
	x: number;
	y: number;
}

/** A circle around the marks a click picks up, in pixels. */
export interface MapRing extends MapPoint {
	radius: number;
}

/** The map as drawn: its size in pixels, and whether its marks are a busy day's smaller ones. */
export interface DrawnMap extends MapSize {
	busy: boolean;
}

/** How far outside a mark a click still counts as on it, since a busy day's marks are small. */
const REACH = 8;
/** Marks this near each other count as touching, since a pointer can hardly tell them apart. */
const TOUCH_GAP = 2;
const RING_GAP = 5;
/** Space between the ring and the panel beside it. */
const PANEL_GAP = 10;
const PANEL_MARGIN = 8;
/** How far a panel's top sits above the middle of its ring, where the map has room. */
const PANEL_RISE = 90;

/** Return the marks a click at POINT picks up, in the order of MARKS, or none when it is on no mark. */
export function pickMarks(marks: readonly MapMark[], point: MapPoint, map: DrawnMap): MapMark[] {
	const nearest = nearestMark(marks, point, map);
	if (nearest === undefined) return [];
	const middle = middleOf(nearest, map);
	const reach = radiusOf(nearest, map) + TOUCH_GAP;
	return marks.filter(
		(mark) => distance(middleOf(mark, map), middle) <= reach + radiusOf(mark, map)
	);
}

/** Return the ring around PICKED, which must hold at least one mark. */
export function ringAround(picked: readonly MapMark[], map: DrawnMap): MapRing {
	const middles = picked.map((mark) => middleOf(mark, map));
	const middle = {
		x: middleOfRange(middles.map((each) => each.x)),
		y: middleOfRange(middles.map((each) => each.y))
	};
	const reaches = picked.map((mark) => distance(middleOf(mark, map), middle) + radiusOf(mark, map));
	return { ...middle, radius: Math.max(...reaches) + RING_GAP };
}

/**
 * Return the top left corner of a panel of size PANEL beside RING: on its right, else on its
 * left, and always inside MAP.
 */
export function placePanel(ring: MapRing, panel: MapSize, map: MapSize): MapPoint {
	const right = ring.x + ring.radius + PANEL_GAP;
	const left = ring.x - ring.radius - PANEL_GAP - panel.width;
	const fitsRight = right + panel.width + PANEL_MARGIN <= map.width;
	return {
		x: insideMap(fitsRight ? right : left, panel.width, map.width),
		y: insideMap(ring.y - PANEL_RISE, panel.height, map.height)
	};
}

/** Return START moved so that LENGTH pixels from it stay inside a map EXTENT pixels long. */
export function insideMap(start: number, length: number, extent: number): number {
	return Math.max(PANEL_MARGIN, Math.min(start, extent - length - PANEL_MARGIN));
}

function nearestMark(
	marks: readonly MapMark[],
	point: MapPoint,
	map: DrawnMap
): MapMark | undefined {
	let nearest: MapMark | undefined;
	let smallest = REACH;
	for (const mark of marks) {
		const gap = distance(middleOf(mark, map), point) - radiusOf(mark, map);
		if (gap <= smallest) {
			nearest = mark;
			smallest = gap;
		}
	}
	return nearest;
}

/** Half the width MARK is drawn at, in pixels. */
function radiusOf(mark: MapMark, map: DrawnMap): number {
	if (mark.kind === 'encounter') return map.busy ? 7 : 9;
	return map.busy ? 4 : 5;
}

function middleOf(mark: MapMark, map: MapSize): MapPoint {
	return { x: mark.x * map.width, y: mark.y * map.height };
}

function middleOfRange(values: readonly number[]): number {
	return (Math.min(...values) + Math.max(...values)) / 2;
}

function distance(a: MapPoint, b: MapPoint): number {
	return Math.hypot(a.x - b.x, a.y - b.y);
}
