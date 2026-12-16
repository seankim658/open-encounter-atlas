/**
 * What the replay map frames and marks around the aircraft tracks: where it
 * centres while it follows the pair, how far it zooms, and where the
 * closest approach lies, flat or in 3D.
 */

import { wholeNumber } from '#lib/format.js';
import type { EventView } from './event-view';
import type { Bounds, LngLat, MapTrack, Marker, Position } from './map-track';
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
const METRES_PER_DEGREE_OF_LATITUDE = 60 * METRES_PER_NM;
const ALTITUDE_STEP_FT = 25;

/** Return the map zoom that shows NM_PER_PIXEL nautical miles per pixel at latitude LAT. */
export function zoomForScale(nmPerPixel: number, lat: number): number {
	const circumferenceNm =
		(2 * Math.PI * MAP_EARTH_RADIUS_M * Math.cos((lat * Math.PI) / 180)) / METRES_PER_NM;
	return Math.log2(circumferenceNm / (WORLD_PIXELS_AT_ZOOM_0 * nmPerPixel));
}

/** The aircraft the map can follow: the event's own, or the threat its closest approach names. */
export type FollowTarget = 'advisory' | 'threat';

/** Return the address of the aircraft TARGET names in VIEW, or undefined when there is none. */
export function followedAddress(view: EventView, target: FollowTarget): string | undefined {
	return target === 'advisory' ? view.event.address : measuredThreat(view);
}

/**
 * Return where the map centres at NOW while it follows TARGET: on that
 * aircraft, or null when it is not drawn then, so the map holds still
 * rather than jumping to another aircraft.
 */
export function followedPosition(
	view: EventView,
	tracks: ReadonlyMap<string, MapTrack>,
	now: number,
	target: FollowTarget
): LngLat | null {
	return followedMarker(view, tracks, now, target)?.position ?? null;
}

/** Return the marker of the aircraft TARGET names at NOW, or null when it is not drawn then. */
export function followedMarker(
	view: EventView,
	tracks: ReadonlyMap<string, MapTrack>,
	now: number,
	target: FollowTarget
): Marker | null {
	const address = followedAddress(view, target);
	return address === undefined ? null : (tracks.get(address)?.markerAt(now) ?? null);
}

/** Return how many metres of ground one screen pixel spans at ZOOM and latitude LAT. */
export function metresPerPixel(zoom: number, lat: number): number {
	const circumferenceM = 2 * Math.PI * MAP_EARTH_RADIUS_M * Math.cos(radians(lat));
	return circumferenceM / (WORLD_PIXELS_AT_ZOOM_0 * 2 ** zoom);
}

/** Return the point DISTANCE_M from POSITION along HEADING_DEG, over a short enough distance to treat the ground as flat. */
export function pointAhead(position: LngLat, headingDeg: number, distanceM: number): LngLat {
	const [lon, lat] = position;
	const north = distanceM * Math.cos(radians(headingDeg));
	const east = distanceM * Math.sin(radians(headingDeg));
	return [
		lon + east / (METRES_PER_DEGREE_OF_LATITUDE * Math.cos(radians(lat))),
		lat + north / METRES_PER_DEGREE_OF_LATITUDE
	];
}

/** A point on screen, in pixels from the map's top left. */
export interface ScreenPoint {
	x: number;
	y: number;
}

/** Place a position at an altitude on the map's screen. */
export type ScreenProjector = (position: LngLat, altitudeFt: number) => ScreenPoint;

/** Return the direction from FROM to TO on screen, in degrees clockwise from straight up. */
export function screenHeadingDeg(from: ScreenPoint, to: ScreenPoint): number {
	const degrees = (Math.atan2(to.x - from.x, from.y - to.y) * 180) / Math.PI;
	return (degrees + 360) % 360;
}

/**
 * Return where the advisory aircraft and the aircraft its closest approach
 * names were at that moment, or null when the event has none or either track
 * has no position then.
 */
export function closestApproachLine(
	view: EventView,
	tracks: ReadonlyMap<string, Track>
): readonly [Position, Position] | null {
	const { event } = view;
	if (event.cpa_utc === null || event.cpa_threat_address === null) return null;
	const own = tracks.get(event.address)?.fixAt(event.cpa_utc);
	const threat = tracks.get(event.cpa_threat_address)?.fixAt(event.cpa_utc);
	if (!own || !threat) return null;
	return [
		[own.lon, own.lat, own.altitudeFt],
		[threat.lon, threat.lat, threat.altitudeFt]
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

/** Show a marker's altitude to the nearest 25 feet, as the archive reports it. */
export function altitudeLabel(marker: Pick<Marker, 'altitudeFt'>): string {
	return `${wholeNumber(Math.round(marker.altitudeFt / ALTITUDE_STEP_FT) * ALTITUDE_STEP_FT)} ft`;
}

/** Show a marker's trend as an arrow, or nothing when it holds level or has no trend. */
export function trendArrow(marker: Pick<Marker, 'trend'>): string {
	if (marker.trend === 'climbing') return '↑';
	if (marker.trend === 'descending') return '↓';
	return '';
}

/** A position on screen, in pixels from the map's top left corner. */
export interface ScreenPoint {
	x: number;
	y: number;
}

/** A rectangle on screen, in pixels from the map's top left corner. */
export interface Box {
	left: number;
	top: number;
	right: number;
	bottom: number;
}

/** How many gaps out from the line the closest approach label may go, below or above. */
const LABEL_STEPS = 3;

export interface LabelChoice {
	box: Box;
	/** Which of the places tried the label took, to keep it there while it stays clear. */
	place: number;
}

/**
 * Place the closest approach label, WIDTH by HEIGHT pixels, centred across
 * the middle of the line between ENDS. It stays at the place it took before,
 * KEEP, while nothing in OBSTACLES, such as the aircraft and their labels,
 * covers it there, so it does not hop as the aircraft move. Otherwise it goes
 * GAP pixels below the middle, or above it, then twice and three times as
 * far, at the first place that overlaps nothing. With no clear place it takes
 * the one that overlaps them least.
 */
export function closestApproachLabel(
	ends: readonly [ScreenPoint, ScreenPoint],
	size: { width: number; height: number },
	obstacles: readonly Box[],
	gap: number,
	keep?: number
): LabelChoice {
	const [first, second] = ends;
	const middle = { x: (first.x + second.x) / 2, y: (first.y + second.y) / 2 };
	const left = middle.x - size.width / 2;
	const candidates: Box[] = [];
	for (let step = 1; step <= LABEL_STEPS; step++) {
		const below = middle.y + gap * step;
		const above = middle.y - gap * step - size.height;
		candidates.push({ left, top: below, right: left + size.width, bottom: below + size.height });
		candidates.push({ left, top: above, right: left + size.width, bottom: above + size.height });
	}
	const overlaps = candidates.map((candidate) =>
		obstacles.reduce((total, box) => total + overlapArea(candidate, box), 0)
	);
	const clear = overlaps.indexOf(0);
	const place =
		keep !== undefined && overlaps[keep] === 0
			? keep
			: clear !== -1
				? clear
				: overlaps.indexOf(Math.min(...overlaps));
	const box = candidates[place];
	if (box === undefined) throw new RangeError(`the label has no place ${String(place)}`);
	return { box, place };
}

function overlapArea(a: Box, b: Box): number {
	const width = Math.min(a.right, b.right) - Math.max(a.left, b.left);
	const height = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
	return width > 0 && height > 0 ? width * height : 0;
}

function radians(degrees: number): number {
	return (degrees * Math.PI) / 180;
}
