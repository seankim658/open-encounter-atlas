/**
 * The live readouts under the scrubber: how far apart the advisory aircraft
 * and its threat are at the moment shown, and its latest advisory then.
 */

import { decimal, wholeNumber } from '#lib/format.js';
import type { EventRow } from '#lib/data/published-columns.js';
import type { EventView } from './event-view';
import { separation } from './geometry';
import type { Mark } from './timeline';
import type { Track } from './track';

/** Within this of the closest approach, the readout shows the published values. */
const AT_CLOSEST_MS = 500;

/** The aircraft the readout measures against: the one the closest approach names, or the first threat. */
export function measuredThreat(view: EventView): string | undefined {
	return (
		view.event.cpa_threat_address ??
		view.aircraft.find((aircraft) => aircraft.role === 'threat')?.address
	);
}

/**
 * Say how far apart the advisory aircraft and its threat are at TIME, from
 * where their lines are drawn, or why that cannot be said.
 */
export function apartAt(
	view: EventView,
	tracks: ReadonlyMap<string, Track>,
	time: number,
	maxGapSeconds: number
): string {
	const { event } = view;
	const published = closestApproachValues(event);
	if (published !== null && Math.abs(time - (event.cpa_utc ?? NaN)) < AT_CLOSEST_MS) {
		return published;
	}
	const threat = measuredThreat(view);
	const own = tracks.get(event.address)?.drawnFixAt(time, maxGapSeconds);
	const other =
		threat === undefined ? undefined : tracks.get(threat)?.drawnFixAt(time, maxGapSeconds);
	if (!own || !other) {
		return 'not available, as one track has no position here';
	}
	const apart = separation(own, other);
	return `${decimal(apart.horizontalNm, 2)} nm · ${wholeNumber(Math.round(apart.verticalFt / 10) * 10)} ft`;
}

/** Show EVENT's published closest approach as distances apart, or null when it has none. */
export function closestApproachValues(event: EventRow): string | null {
	if (event.cpa_utc === null) return null;
	return `${decimal(event.cpa_horizontal_nm ?? NaN, 2)} nm · ${wholeNumber(event.cpa_vertical_ft ?? NaN)} ft`;
}

/** Return the event's own latest advisory at TIME, or undefined before its first. */
export function latestAdvisory(marks: readonly Mark[], time: number): string | undefined {
	return marks.filter((mark) => mark.own && mark.time <= time).at(-1)?.advisory;
}
