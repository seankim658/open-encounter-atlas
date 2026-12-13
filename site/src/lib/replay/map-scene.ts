/**
 * What the replay map frames and marks around the aircraft tracks: where it
 * centres while it follows the pair, how far it zooms, and where the
 * closest approach lies.
 */

import { wholeNumber } from '#lib/format.js';
import type { EventView } from './event-view';
import { midpoint } from './geometry';
import type { Bounds, LngLat, MapTrack, Marker } from './map-track';
import { measuredThreat } from './readouts';
import type { Track } from './track';

/**
 * The map's starting scale, in nautical miles per screen pixel. A desktop
 * map then spans about 19 nm and a phone's about 8 nm, close enough to tell
 * the two aircraft apart and wide enough to see where they are heading.
 */
export const DEFAULT_NM_PER_PIXEL = 0.0215;

// MapLibre draws the whole world 512 pixels wide at zoom 0, on a sphere of this radius.
const WORLD_PIXELS_AT_ZOOM_0 = 512;
const MAP_EARTH_RADIUS_M = 6_378_137;
const METRES_PER_NM = 1852;
const ALTITUDE_STEP_FT = 25;

/** Return the map zoom that shows NM_PER_PIXEL nautical miles per pixel at latitude LAT. */
export function zoomForScale(nmPerPixel: number, lat: number): number {
	const circumferenceNm =
		(2 * Math.PI * MAP_EARTH_RADIUS_M * Math.cos((lat * Math.PI) / 180)) / METRES_PER_NM;
	return Math.log2(circumferenceNm / (WORLD_PIXELS_AT_ZOOM_0 * nmPerPixel));
}

/**
 * Return where the map centres at NOW while it follows the advisory aircraft
 * and its measured threat: halfway between them, on whichever one is drawn
 * when the other is not, or null when neither is.
 */
export function followCentre(
	view: EventView,
	tracks: ReadonlyMap<string, MapTrack>,
	now: number
): LngLat | null {
	const threat = measuredThreat(view);
	const own = tracks.get(view.event.address)?.markerAt(now)?.position ?? null;
	const other = threat === undefined ? null : (tracks.get(threat)?.markerAt(now)?.position ?? null);
	if (own === null || other === null) return own ?? other;
	const middle = midpoint({ lon: own[0], lat: own[1] }, { lon: other[0], lat: other[1] });
	return [middle.lon, middle.lat];
}

/**
 * Return where the advisory aircraft and the aircraft its closest approach
 * names were at that moment, or null when the event has none or either track
 * has no position then.
 */
export function closestApproachLine(
	view: EventView,
	tracks: ReadonlyMap<string, Track>
): readonly [LngLat, LngLat] | null {
	const { event } = view;
	if (event.cpa_utc === null || event.cpa_threat_address === null) return null;
	const own = tracks.get(event.address)?.fixAt(event.cpa_utc);
	const threat = tracks.get(event.cpa_threat_address)?.fixAt(event.cpa_utc);
	if (!own || !threat) return null;
	return [
		[own.lon, own.lat],
		[threat.lon, threat.lat]
	];
}

/** Return the corners around every one of BOUNDS, or null when there are none. */
export function combinedBounds(bounds: readonly (Bounds | null)[]): Bounds | null {
	const corners = bounds.filter((each) => each !== null).flat();
	if (corners.length === 0) return null;
	const lons = corners.map((corner) => corner[0]);
	const lats = corners.map((corner) => corner[1]);
	return [
		[Math.min(...lons), Math.min(...lats)],
		[Math.max(...lons), Math.max(...lats)]
	];
}

/** Show a marker's altitude to the nearest 25 ft, with an arrow when its line climbs or descends. */
export function altitudeLabel(marker: Pick<Marker, 'altitudeFt' | 'trend'>): string {
	const altitude = `${wholeNumber(Math.round(marker.altitudeFt / ALTITUDE_STEP_FT) * ALTITUDE_STEP_FT)} ft`;
	if (marker.trend === 'climbing') return `${altitude} ↑`;
	if (marker.trend === 'descending') return `${altitude} ↓`;
	return altitude;
}

/** A position on screen, in pixels from the map's top left corner. */
export interface ScreenPoint {
	x: number;
	y: number;
}

export interface LabelPlacement extends ScreenPoint {
	/** Which end of the text sits at the point. */
	anchor: 'start' | 'middle' | 'end';
	/** Whether the text sits above the point rather than below it. */
	above: boolean;
}

/**
 * Place the closest approach label GAP pixels from the middle of the line
 * between ENDS, square to it, on the side farther from every point in
 * AVOID, such as the aircraft and their labels. With nothing to avoid, it
 * goes below the line.
 */
export function closestApproachLabel(
	ends: readonly [ScreenPoint, ScreenPoint],
	avoid: readonly ScreenPoint[],
	gap: number
): LabelPlacement {
	const [first, second] = ends;
	const middle = { x: (first.x + second.x) / 2, y: (first.y + second.y) / 2 };
	const length = Math.hypot(second.x - first.x, second.y - first.y);
	// A side square to the line, turned to point down the screen.
	let side =
		length === 0
			? { x: 0, y: 1 }
			: { x: -(second.y - first.y) / length, y: (second.x - first.x) / length };
	if (side.y < 0 || (side.y === 0 && side.x < 0)) side = { x: -side.x, y: -side.y };
	const below = { x: middle.x + side.x * gap, y: middle.y + side.y * gap };
	const above = { x: middle.x - side.x * gap, y: middle.y - side.y * gap };
	const chosen = clearance(above, avoid) > clearance(below, avoid) ? -1 : 1;
	const across = side.x * chosen;
	return {
		...(chosen === 1 ? below : above),
		anchor: across > 0.5 ? 'start' : across < -0.5 ? 'end' : 'middle',
		above: side.y * chosen < 0
	};
}

function clearance(point: ScreenPoint, avoid: readonly ScreenPoint[]): number {
	return Math.min(...avoid.map((other) => Math.hypot(other.x - point.x, other.y - point.y)));
}
