/**
 * One aircraft's track as the replay map draws it at a moment: the line it
 * has flown, the line it has still to fly, and where it is. The flat map
 * takes the lines' ground positions, and the 3D view takes them with their
 * altitudes.
 *
 * The map draws only where Track.runs allows a line, so it shows no
 * aircraft inside a gap and joins no line across one.
 */

import { bearingDeg } from './geometry';
import type { AltitudePoint, Track } from './track';

/**
 * The trend is the altitude change over this long, centred on the moment shown, so it follows
 * what the chart shows rather than the 25-foot steps between single reports.
 */
const TREND_WINDOW_MS = 10_000;
/** The shortest stretch a trend is worked out over, as at the ends of a run. */
const SHORTEST_TREND_MS = 2_000;
/** Climbing or descending slower than this reads as level. */
const LEVEL_RATE_FPM = 300;
const MS_PER_MINUTE = 60_000;

/** A position as longitude then latitude, the order GeoJSON and MapLibre use. */
export type LngLat = readonly [number, number];

/** A position as longitude, latitude and barometric altitude in feet. */
export type Position = readonly [number, number, number];

/** South-west and north-east corners. */
export type Bounds = readonly [LngLat, LngLat];

/** Lines of two or more positions, and lone points to draw as dots. */
export interface LineSet<P = LngLat> {
	lines: P[][];
	dots: P[];
}

/** Where the aircraft was at one moment along a drawn line. */
export interface TimedPosition {
	time: number;
	position: Position;
}

interface Placed {
	lon: number;
	lat: number;
	altitudeFt: number;
}

export type Trend = 'climbing' | 'descending' | 'level';

export interface Marker {
	position: LngLat;
	altitudeFt: number;
	/** The direction of the line the aircraft is on, or null on a lone point. */
	headingDeg: number | null;
	/** Whether the line the aircraft is on climbs or descends, or null on a lone point. */
	trend: Trend | null;
}

export class MapTrack {
	readonly #track: Track;
	readonly #runs: readonly AltitudePoint[][];

	/** Draw TRACK, breaking its line at gaps over MAX_GAP_SECONDS. */
	constructor(track: Track, maxGapSeconds: number) {
		this.#track = track;
		this.#runs = track.runs(maxGapSeconds);
	}

	/** The corners around every drawn point, or null when nothing is drawn. */
	get bounds(): Bounds | null {
		const points = this.#runs.flat();
		if (points.length === 0) return null;
		const lons = points.map((point) => point.lon);
		const lats = points.map((point) => point.lat);
		return [
			[Math.min(...lons), Math.min(...lats)],
			[Math.max(...lons), Math.max(...lats)]
		];
	}

	/** Split the drawn lines at NOW into the part flown and the part still to fly. */
	linesAt(now: number): { flown: LineSet; ahead: LineSet } {
		return this.#partsAt(now, lngLat);
	}

	/** Split the drawn lines at NOW as linesAt does, keeping each position's altitude. */
	pathsAt(now: number): { flown: LineSet<Position>; ahead: LineSet<Position> } {
		return this.#partsAt(now, position);
	}

	/** Return where the aircraft was at each whole STEP_MS of the clock along its drawn lines. */
	fixesEvery(stepMs: number): TimedPosition[] {
		const fixes: TimedPosition[] = [];
		for (const run of this.#runs) {
			const first = run[0]?.time_utc;
			const last = run.at(-1)?.time_utc;
			if (first === undefined || last === undefined) continue;
			for (let time = Math.ceil(first / stepMs) * stepMs; time <= last; time += stepMs) {
				const fix = this.#track.fixAt(time);
				if (fix !== null) fixes.push({ time, position: position(fix) });
			}
		}
		return fixes;
	}

	/** Return where the aircraft is drawn at NOW, or null when no line is drawn there. */
	markerAt(now: number): Marker | null {
		const run = this.#runs.find((each) => spans(each, now));
		const fix = run === undefined ? null : this.#track.fixAt(now);
		if (run === undefined || fix === null) return null;
		const segment = segmentAt(run, now);
		return {
			position: [fix.lon, fix.lat],
			altitudeFt: fix.altitudeFt,
			headingDeg:
				segment && bearingDeg(segment[0].lat, segment[0].lon, segment[1].lat, segment[1].lon),
			trend: this.#trendAt(run, now)
		};
	}

	/** Say whether the aircraft climbs, descends or holds level over the window about NOW in RUN. */
	#trendAt(run: readonly AltitudePoint[], now: number): Trend | null {
		const first = run[0]?.time_utc ?? now;
		const last = run.at(-1)?.time_utc ?? now;
		const from = Math.max(first, now - TREND_WINDOW_MS / 2);
		const to = Math.min(last, now + TREND_WINDOW_MS / 2);
		const before = this.#track.fixAt(from);
		const after = this.#track.fixAt(to);
		if (to - from < SHORTEST_TREND_MS || before === null || after === null) return null;
		const rateFpm = ((after.altitudeFt - before.altitudeFt) / (to - from)) * MS_PER_MINUTE;
		if (rateFpm > LEVEL_RATE_FPM) return 'climbing';
		if (rateFpm < -LEVEL_RATE_FPM) return 'descending';
		return 'level';
	}

	#partsAt<P>(now: number, place: (point: Placed) => P): { flown: LineSet<P>; ahead: LineSet<P> } {
		const flown: LineSet<P> = { lines: [], dots: [] };
		const ahead: LineSet<P> = { lines: [], dots: [] };
		for (const run of this.#runs) {
			const first = run[0];
			const last = run.at(-1);
			if (first === undefined || last === undefined) continue;
			const placed = run.map(placedPoint);
			if (run.length === 1) {
				(first.time_utc <= now ? flown : ahead).dots.push(...placed.map(place));
			} else if (last.time_utc <= now) {
				flown.lines.push(placed.map(place));
			} else if (first.time_utc >= now) {
				ahead.lines.push(placed.map(place));
			} else {
				const [before, after] = this.#splitAt(run, placed, now);
				flown.lines.push(before.map(place));
				ahead.lines.push(after.map(place));
			}
		}
		return { flown, ahead };
	}

	// Split RUN, which starts before NOW and ends after it, so both halves end at the aircraft.
	#splitAt(run: readonly AltitudePoint[], placed: Placed[], now: number): [Placed[], Placed[]] {
		const firstAfter = run.findIndex((point) => point.time_utc > now);
		const before = placed.slice(0, firstAfter);
		const after = placed.slice(firstAfter);
		const onPoint = run[firstAfter - 1]?.time_utc === now;
		const here = onPoint ? before.at(-1) : (this.#track.fixAt(now) ?? undefined);
		if (here === undefined) return [before, after];
		return onPoint
			? [before, [here, ...after]]
			: [
					[...before, here],
					[here, ...after]
				];
	}
}

function placedPoint(point: AltitudePoint): Placed {
	return { lon: point.lon, lat: point.lat, altitudeFt: point.baro_altitude_ft };
}

function lngLat(point: Placed): LngLat {
	return [point.lon, point.lat];
}

function position(point: Placed): Position {
	return [point.lon, point.lat, point.altitudeFt];
}

function spans(run: readonly AltitudePoint[], now: number): boolean {
	const first = run[0];
	const last = run.at(-1);
	return first !== undefined && last !== undefined && first.time_utc <= now && now <= last.time_utc;
}

// The two points of RUN either side of NOW: the line ahead at a point, the last line at the end.
function segmentAt(
	run: readonly AltitudePoint[],
	now: number
): [AltitudePoint, AltitudePoint] | null {
	const firstAfter = run.findIndex((point) => point.time_utc > now);
	const end = firstAfter === -1 ? run.length - 1 : firstAfter;
	const from = run[end - 1];
	const to = run[end];
	return from === undefined || to === undefined ? null : [from, to];
}
