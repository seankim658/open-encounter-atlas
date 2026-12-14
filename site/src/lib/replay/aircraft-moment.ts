/**
 * What one aircraft had reported at a moment of its replay.
 *
 * The track values come from its latest clip point at or before the moment.
 * The reported state is sent on few points, so each value is the latest one
 * reported at or before the moment, with how long before it that was. A value
 * never reported by then reads as not reported, never as an earlier guess.
 */

import type { ClipRow } from '#lib/data/published-columns.js';

export const REPORTED_COLUMNS = [
	'squawk',
	'emergency',
	'category',
	'selected_altitude_ft',
	'selected_heading_deg',
	'altimeter_setting_hpa',
	'autopilot_modes',
	'position_accuracy_nac_p'
] as const;

export type ReportedColumn = (typeof REPORTED_COLUMNS)[number];

export interface Reported<K extends ReportedColumn> {
	value: NonNullable<ClipRow[K]>;
	/** How long before the moment the value was reported, in milliseconds. */
	ageMs: number;
}

export type ReportedState = { [K in ReportedColumn]: Reported<K> | null };

export interface AircraftMoment {
	/** The latest clip point at or before the moment. */
	point: ClipRow;
	/** How long before the moment the point was recorded, in milliseconds. */
	ageMs: number;
	reported: ReportedState;
}

export class ClipHistory {
	readonly #points: readonly ClipRow[];

	/** Keep POINTS, one aircraft's clip points in time order. */
	constructor(points: readonly ClipRow[]) {
		for (let index = 1; index < points.length; index++) {
			const [previous, point] = [points[index - 1], points[index]];
			if (previous !== undefined && point !== undefined && point.time_utc < previous.time_utc) {
				throw new RangeError(
					`clip points must be in time order, but ${String(point.time_utc)} follows ${String(previous.time_utc)}`
				);
			}
		}
		this.#points = points;
	}

	/** Return what the aircraft had reported at TIME, in milliseconds, or null before its first point. */
	at(time: number): AircraftMoment | null {
		const index = this.#lastIndexAtOrBefore(time);
		const point = this.#points[index];
		if (point === undefined) return null;
		return {
			point,
			ageMs: time - point.time_utc,
			reported: {
				squawk: this.#latest('squawk', index, time),
				emergency: this.#latest('emergency', index, time),
				category: this.#latest('category', index, time),
				selected_altitude_ft: this.#latest('selected_altitude_ft', index, time),
				selected_heading_deg: this.#latest('selected_heading_deg', index, time),
				altimeter_setting_hpa: this.#latest('altimeter_setting_hpa', index, time),
				autopilot_modes: this.#latest('autopilot_modes', index, time),
				position_accuracy_nac_p: this.#latest('position_accuracy_nac_p', index, time)
			}
		};
	}

	#latest<K extends ReportedColumn>(column: K, from: number, time: number): Reported<K> | null {
		for (let index = from; index >= 0; index--) {
			const point = this.#points[index];
			const value = point?.[column];
			if (point !== undefined && value !== null && value !== undefined) {
				return { value, ageMs: time - point.time_utc };
			}
		}
		return null;
	}

	/** The index of the last point at or before TIME, or -1 when every point is after it. */
	#lastIndexAtOrBefore(time: number): number {
		let low = 0;
		let high = this.#points.length;
		while (low < high) {
			const middle = Math.floor((low + high) / 2);
			if ((this.#points[middle]?.time_utc ?? Infinity) <= time) low = middle + 1;
			else high = middle;
		}
		return low - 1;
	}
}

/** Group ROWS, a replay's clip points in time order per aircraft, into one history each. */
export function historiesByAddress(rows: readonly ClipRow[]): Map<string, ClipHistory> {
	const grouped = new Map<string, ClipRow[]>();
	for (const row of rows) {
		const points = grouped.get(row.address);
		if (points === undefined) grouped.set(row.address, [row]);
		else points.push(row);
	}
	return new Map([...grouped].map(([address, points]) => [address, new ClipHistory(points)]));
}
