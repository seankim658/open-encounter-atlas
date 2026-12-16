/**
 * One aircraft's clip points as a track a replay can place and draw.
 *
 * Positions between points are interpolated in a straight line, as the
 * advisory stage interpolates them, from the points with a barometric
 * altitude only. A point without one leaves a longer gap between the points
 * around it.
 *
 * Drawn lines break wherever the data cannot support a line: across a gap
 * longer than the published config's limit, and across points without a
 * barometric altitude, so a replay never draws an aircraft where it may never
 * have been.
 */

import type { ClipRow } from '#lib/data/published-columns.js';
import { separation, type Fix, type Separation } from './geometry';

/** The clip columns a track reads. */
export type TrackPoint = Pick<ClipRow, 'time_utc' | 'lat' | 'lon' | 'baro_altitude_ft'>;

/** A clip point with a barometric altitude, the only kind a drawn line passes through. */
export type AltitudePoint = TrackPoint & { baro_altitude_ft: number };

const MILLISECONDS_PER_SECOND = 1_000;

export class Track {
	readonly #points: readonly TrackPoint[];
	readonly #samples: readonly AltitudePoint[];
	readonly #times: readonly number[];

	/** Make a track of POINTS, one aircraft's clip points in time order. */
	constructor(points: readonly TrackPoint[]) {
		checkTimeOrder(points);
		this.#points = points;
		this.#samples = points.filter(hasAltitude);
		this.#times = this.#samples.map((sample) => sample.time_utc);
	}

	/** The time of the first point with an altitude, or null when no point has one. */
	get start(): number | null {
		return this.#times[0] ?? null;
	}

	/** The time of the last point with an altitude, or null when no point has one. */
	get end(): number | null {
		return this.#times.at(-1) ?? null;
	}

	/** Return the position at TIME, in milliseconds, or null outside the track. */
	fixAt(time: number): Fix | null {
		const after = firstIndexAtOrAfter(this.#times, time);
		const next = this.#samples[after];
		if (next === undefined) {
			return null;
		}
		if (next.time_utc === time) {
			return { lat: next.lat, lon: next.lon, altitudeFt: next.baro_altitude_ft, gapS: 0 };
		}
		const previous = this.#samples[after - 1];
		return previous === undefined ? null : interpolate(previous, next, time);
	}

	/**
	 * Return the stretches of the track a line may be drawn along: runs of
	 * points with a barometric altitude, no two in a row more than
	 * MAX_GAP_SECONDS apart. A run of one point is kept, to be drawn as a dot.
	 */
	runs(maxGapSeconds: number): AltitudePoint[][] {
		const runs: AltitudePoint[][] = [];
		let current: AltitudePoint[] = [];
		for (const point of this.#points) {
			const previous = current.at(-1);
			const tooFar =
				previous !== undefined &&
				point.time_utc - previous.time_utc > maxGapSeconds * MILLISECONDS_PER_SECOND;
			if (!hasAltitude(point) || tooFar) {
				if (current.length > 0) runs.push(current);
				current = [];
			}
			if (hasAltitude(point)) current.push(point);
		}
		if (current.length > 0) runs.push(current);
		return runs;
	}

	/**
	 * Return the position at TIME only where a line is drawn there, as runs
	 * draws it, so a replay never shows an aircraft inside a gap.
	 */
	drawnFixAt(time: number, maxGapSeconds: number): Fix | null {
		const drawn = this.runs(maxGapSeconds).some((run) => {
			const first = run[0];
			const last = run.at(-1);
			return (
				first !== undefined && last !== undefined && first.time_utc <= time && time <= last.time_utc
			);
		});
		return drawn ? this.fixAt(time) : null;
	}
}

/** Group an event's clip ROWS into one track per aircraft, by address. */
export function tracksByAddress(rows: readonly ClipRow[]): Map<string, Track> {
	const points = new Map<string, ClipRow[]>();
	for (const row of rows) {
		const list = points.get(row.address);
		if (list === undefined) points.set(row.address, [row]);
		else list.push(row);
	}
	return new Map([...points].map(([address, list]) => [address, new Track(list)]));
}

/**
 * Return the separation of two tracks at TIME, or null when either has no
 * position then. Whether its gap is short enough to trust is the caller's to
 * judge against the config's limit.
 */
export function separationAt(first: Track, second: Track, time: number): Separation | null {
	const one = first.fixAt(time);
	const other = second.fixAt(time);
	return one === null || other === null ? null : separation(one, other);
}

function interpolate(before: AltitudePoint, after: AltitudePoint, time: number): Fix {
	const span = after.time_utc - before.time_utc;
	const share = (time - before.time_utc) / span;
	return {
		lat: before.lat + (after.lat - before.lat) * share,
		lon: before.lon + (after.lon - before.lon) * share,
		altitudeFt:
			before.baro_altitude_ft + (after.baro_altitude_ft - before.baro_altitude_ft) * share,
		gapS: span / MILLISECONDS_PER_SECOND
	};
}

function hasAltitude(point: TrackPoint): point is AltitudePoint {
	return point.baro_altitude_ft !== null;
}

// The index of the first of TIMES at or after TIME, or TIMES' length when none is.
function firstIndexAtOrAfter(times: readonly number[], time: number): number {
	let low = 0;
	let high = times.length;
	while (low < high) {
		const middle = Math.floor((low + high) / 2);
		if ((times[middle] ?? Infinity) < time) low = middle + 1;
		else high = middle;
	}
	return low;
}

function checkTimeOrder(points: readonly TrackPoint[]): void {
	points.forEach((point, index) => {
		const previous = points[index - 1];
		if (previous !== undefined && point.time_utc < previous.time_utc) {
			throw new RangeError(
				`a track's points must be in time order, but point ${String(index)} at ` +
					`${String(point.time_utc)} comes after one at ${String(previous.time_utc)}`
			);
		}
	});
}
