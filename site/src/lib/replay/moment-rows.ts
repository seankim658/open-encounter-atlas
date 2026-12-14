/**
 * The rows of a replay's "at this moment" table: one row per value, one cell
 * per aircraft, each worded as the aircraft sent it and with how long before
 * the moment it was sent.
 */

import { decimal, position, utcClock, wholeNumber } from '#lib/format.js';
import type { AircraftMoment, ReportedColumn, ReportedState } from './aircraft-moment';
import {
	ageText,
	altimeterSetting,
	autopilotModes,
	categoryMeaning,
	nacpBound,
	squawkMeaning
} from './reported-values';

export interface MomentCell {
	value: string;
	/** What the value means, when it needs saying. */
	meaning?: string;
	/** A warning the value must carry, such as that a code is not a confirmed situation. */
	caution?: string;
	/** How long before the moment the value was sent. */
	age?: string;
}

export interface MomentRow {
	label: string;
	/** One cell per aircraft, in the order the moments were given. Null means not reported. */
	cells: (MomentCell | null)[];
}

export interface MomentTable {
	/** The values of each aircraft's latest track point. */
	track: MomentRow[];
	/** The latest value each aircraft reported of each kind of state. */
	reported: MomentRow[];
}

const UNCONFIRMED =
	'A crew can set a code by mistake, and the data cannot show what happened on board.';

/** Lay out MOMENTS, one per aircraft and null for one with no point yet, as table rows. */
export function momentTable(moments: readonly (AircraftMoment | null)[]): MomentTable {
	const track = (
		label: string,
		cell: (moment: AircraftMoment) => MomentCell | null
	): MomentRow => ({
		label,
		cells: moments.map((moment) => (moment === null ? null : cell(moment)))
	});
	return {
		track: [
			{
				label: 'Recorded',
				cells: moments.map((moment) =>
					moment === null
						? { value: 'no track point yet' }
						: { value: `${utcClock(moment.point.time_utc, 1)} UTC`, age: ageText(moment.ageMs) }
				)
			},
			track('Position', ({ point }) => ({ value: position(point.lat, point.lon) })),
			track('Altitude, barometric', ({ point }) => feet(point.baro_altitude_ft)),
			track('Altitude, geometric', ({ point }) => feet(point.geom_altitude_ft)),
			track('Ground speed', ({ point }) => measured(point.ground_speed_kt, 1, ' kt')),
			track('Track', ({ point }) => measured(point.track_deg, 1, '°')),
			track('Vertical rate, barometric', ({ point }) =>
				point.baro_rate_fpm === null
					? null
					: { value: `${wholeNumber(point.baro_rate_fpm)} ft/min` }
			),
			track('Position source', ({ point }) => text(point.position_source)),
			track('On the ground', ({ point }) => ({ value: point.on_ground ? 'yes' : 'no' }))
		],
		reported: [
			reported(moments, 'Squawk', 'squawk', squawkCell),
			reported(moments, 'Emergency status', 'emergency', (value) => ({ value })),
			reported(moments, 'Emitter category', 'category', categoryCell),
			reported(moments, 'Selected altitude', 'selected_altitude_ft', (value) => ({
				value: `${wholeNumber(value)} ft`
			})),
			reported(moments, 'Selected heading', 'selected_heading_deg', (value) => ({
				value: `${decimal(value, 1)}°`,
				meaning: 'true or magnetic is not stated'
			})),
			reported(moments, 'Altimeter setting', 'altimeter_setting_hpa', (value) => ({
				value: altimeterSetting(value)
			})),
			reported(moments, 'Autopilot modes', 'autopilot_modes', (value) => ({
				value: autopilotModes(value)
			})),
			reported(moments, 'Position accuracy, NACp', 'position_accuracy_nac_p', (value) => ({
				value: String(value),
				meaning: nacpBound(value)
			}))
		]
	};
}

function reported<K extends ReportedColumn>(
	moments: readonly (AircraftMoment | null)[],
	label: string,
	column: K,
	cell: (value: NonNullable<ReportedState[K]>['value']) => MomentCell
): MomentRow {
	return {
		label,
		cells: moments.map((moment) => {
			const latest = moment?.reported[column];
			if (latest === null || latest === undefined) return null;
			return { ...cell(latest.value), age: ageText(latest.ageMs) };
		})
	};
}

function squawkCell(squawk: string): MomentCell {
	const known = squawkMeaning(squawk);
	if (known === null) return { value: squawk };
	return {
		value: squawk,
		meaning: `reported, ${known.meaning}`,
		...(known.unconfirmed ? { caution: UNCONFIRMED } : {})
	};
}

function categoryCell(category: string): MomentCell {
	const meaning = categoryMeaning(category);
	return meaning === null ? { value: category } : { value: category, meaning };
}

function feet(value: number | null): MomentCell | null {
	return value === null ? null : { value: `${wholeNumber(value)} ft` };
}

function measured(value: number | null, decimals: number, unit: string): MomentCell | null {
	return value === null ? null : { value: `${decimal(value, decimals)}${unit}` };
}

function text(value: string | null): MomentCell | null {
	return value === null ? null : { value };
}
