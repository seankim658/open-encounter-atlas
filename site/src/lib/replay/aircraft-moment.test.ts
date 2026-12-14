import { describe, expect, it } from 'vitest';
import { readParquetRows } from '#lib/data/parquet-rows.js';
import { CLIP_COLUMNS, type ClipRow } from '#lib/data/published-columns.js';
import { readFixture } from '#lib/testing/fixtures.js';
import { ClipHistory, historiesByAddress } from './aircraft-moment';

const T0 = Date.parse('2026-11-29T01:58:00Z');

const BLANK: ClipRow = {
	date: '2026-11-29',
	address: 'a71aa5',
	event_key: '2026-11-29:a71aa5:01:58:34.2',
	time_utc: T0,
	lat: 35,
	lon: -81,
	baro_altitude_ft: 6600,
	on_ground: false,
	geom_altitude_ft: null,
	ground_speed_kt: null,
	track_deg: null,
	baro_rate_fpm: null,
	position_source: null,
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
};

function point(seconds: number, values: Partial<ClipRow> = {}): ClipRow {
	return { ...BLANK, time_utc: T0 + seconds * 1000, ...values };
}

describe('ClipHistory.at', () => {
	const history = new ClipHistory([
		point(0, { squawk: '2155', autopilot_modes: [] }),
		point(5, { baro_altitude_ft: 6500 }),
		point(10, { squawk: '7700', selected_altitude_ft: 7000 })
	]);

	it('has nothing to say before the first point', () => {
		expect(history.at(T0 - 1)).toBeNull();
	});

	it('takes the track values of the latest point at or before the moment', () => {
		const moment = history.at(T0 + 7_000);

		expect(moment?.point.baro_altitude_ft).toBe(6500);
		expect(moment?.ageMs).toBe(2_000);
	});

	it('gives each reported value with how long before the moment it was sent', () => {
		const moment = history.at(T0 + 7_000);

		expect(moment?.reported.squawk).toEqual({ value: '2155', ageMs: 7_000 });
		expect(moment?.reported.autopilot_modes).toEqual({ value: [], ageMs: 7_000 });
	});

	it('never shows a value sent after the moment', () => {
		const moment = history.at(T0 + 9_999);

		expect(moment?.reported.squawk?.value).toBe('2155');
		expect(moment?.reported.selected_altitude_ft).toBeNull();
	});

	it('takes a value sent at the moment itself, with no age', () => {
		const moment = history.at(T0 + 10_000);

		expect(moment?.reported.squawk).toEqual({ value: '7700', ageMs: 0 });
		expect(moment?.reported.selected_altitude_ft).toEqual({ value: 7000, ageMs: 0 });
	});

	it('leaves a value never reported by the moment empty', () => {
		expect(history.at(T0 + 60_000)?.reported.position_accuracy_nac_p).toBeNull();
	});

	it('refuses points out of time order', () => {
		expect(() => new ClipHistory([point(5), point(0)])).toThrow(/time order/);
	});
});

describe('historiesByAddress', () => {
	it('keeps one history for each aircraft of the fixture clip', async () => {
		const path = 'ra/clips/2026-11-29.parquet';
		const rows = await readParquetRows((await readFixture(path)).buffer, CLIP_COLUMNS, { path });
		const own = rows.filter((row) => row.event_key === '2026-11-29:a71aa5:01:58:34.2');

		const histories = historiesByAddress(own);

		expect([...histories.keys()].sort()).toEqual(['a71aa5', 'a8c6e8']);
		const moment = histories.get('a71aa5')?.at(Date.parse('2026-11-29T01:58:34.2Z'));
		expect(moment?.reported.squawk?.value).toBe('2155');
		expect(moment?.reported.category?.value).toBe('A3');
	});
});
