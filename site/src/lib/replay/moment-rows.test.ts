import { describe, expect, it } from 'vitest';
import type { AircraftMoment, ReportedState } from './aircraft-moment';
import { momentTable, type MomentRow } from './moment-rows';

const T0 = Date.parse('2026-11-29T01:58:34Z');

const NOTHING_REPORTED: ReportedState = {
	squawk: null,
	emergency: null,
	category: null,
	selected_altitude_ft: null,
	selected_heading_deg: null,
	altimeter_setting_hpa: null,
	autopilot_modes: null,
	position_accuracy_nac_p: null
};

function moment(reported: Partial<ReportedState> = {}): AircraftMoment {
	return {
		point: {
			date: '2026-11-29',
			address: 'a71aa5',
			event_key: '2026-11-29:a71aa5:01:58:34.2',
			time_utc: T0,
			lat: 35.519,
			lon: -80.994,
			baro_altitude_ft: 6600,
			on_ground: false,
			geom_altitude_ft: null,
			ground_speed_kt: 245.3,
			track_deg: 87,
			baro_rate_fpm: -880,
			position_source: 'adsb_icao',
			squawk: null,
			emergency: null,
			category: null,
			selected_altitude_ft: null,
			selected_heading_deg: null,
			altimeter_setting_hpa: null,
			autopilot_modes: null,
			position_accuracy_nac_p: null,
			source_repository: 'adsblol/globe_history_2026',
			source_release: 'v2026.11.29-planes-readsb-prod-0',
			config_sha256: '0'.repeat(64),
			pipeline_version: '0.0.0+test'
		},
		ageMs: 1_200,
		reported: { ...NOTHING_REPORTED, ...reported }
	};
}

function row(rows: MomentRow[], label: string): MomentRow {
	const found = rows.find((each) => each.label === label);
	if (found === undefined) throw new Error(`the table has no row ${label}`);
	return found;
}

describe('momentTable', () => {
	it('gives the latest track point with how long before the moment it was recorded', () => {
		const { track } = momentTable([moment()]);

		expect(row(track, 'Recorded').cells).toEqual([
			{ value: '01:58:34.0 UTC', age: '1.2 s before' }
		]);
		expect(row(track, 'Ground speed').cells).toEqual([{ value: '245.3 kt' }]);
		expect(row(track, 'Vertical rate, barometric').cells).toEqual([{ value: '−880 ft/min' }]);
		expect(row(track, 'Altitude, geometric').cells).toEqual([null]);
	});

	it('words an emergency code as reported, with its caution', () => {
		const { reported } = momentTable([moment({ squawk: { value: '7700', ageMs: 3_000 } })]);

		expect(row(reported, 'Squawk').cells).toEqual([
			{
				value: '7700',
				meaning: 'reported, the code for an emergency',
				caution:
					'A crew can set a code by mistake, and the data cannot show what happened on board.',
				age: '3 s before'
			}
		]);
	});

	it('gives an ordinary squawk alone', () => {
		const { reported } = momentTable([moment({ squawk: { value: '2155', ageMs: 0 } })]);

		expect(row(reported, 'Squawk').cells).toEqual([{ value: '2155', age: 'at this moment' }]);
	});

	it('gives NACp with the bound it stands for', () => {
		const { reported } = momentTable([
			moment({ position_accuracy_nac_p: { value: 13, ageMs: 0 } })
		]);

		expect(row(reported, 'Position accuracy, NACp').cells[0]).toMatchObject({
			value: '13',
			meaning: 'a reserved code, bounding no error'
		});
	});

	it('keeps one cell per aircraft, empty for one with no point yet', () => {
		const { track, reported } = momentTable([moment(), null]);

		expect(row(track, 'Recorded').cells[1]).toEqual({ value: 'no track point yet' });
		expect(row(track, 'Position').cells).toEqual([{ value: '35.519° N, 80.994° W' }, null]);
		expect(row(reported, 'Emergency status').cells).toEqual([null, null]);
	});
});
