import { describe, expect, it } from 'vitest';
import { readFixture } from '#lib/testing/fixtures.js';
import { PublishedDataError } from './errors';
import { checkRow, nullable, readParquetRows, required } from './parquet-rows';
import { EVENT_COLUMNS, MESSAGE_COLUMNS } from './published-columns';

const EVENTS_PATH = 'ra/events/2026-11-29.parquet';
const MESSAGES_PATH = 'ra/messages/2026-11-29.parquet';
const CHARLOTTE = '2026-11-29:a71aa5:01:58:34.2';
const UNPAIRED = '2026-11-29:a2c205:20:19:37.7';

async function fixtureBytes(path: string): Promise<ArrayBuffer> {
	return (await readFixture(path)).buffer;
}

describe('readParquetRows', () => {
	it('reads the published events as the dictionary documents them', async () => {
		const events = await readParquetRows(await fixtureBytes(EVENTS_PATH), EVENT_COLUMNS, {
			path: EVENTS_PATH
		});

		expect(events.map((event) => event.event_key)).toEqual([
			CHARLOTTE,
			'2026-11-29:a8c6e8:01:58:34.5',
			UNPAIRED
		]);
		const [charlotte] = events;
		expect(charlotte).toMatchObject({
			date: '2026-11-29',
			start_utc: Date.parse('2026-11-29T01:58:34.240Z'),
			cpa_utc: Date.parse('2026-11-29T01:59:03.580Z'),
			cpa_vertical_ft: 213,
			cpa_slant_ft: 3147,
			threat_addresses: ['a8c6e8'],
			advisories: ['Climb; Crossing Climb', 'Climb', 'Clear of Conflict']
		});
		expect(charlotte?.cpa_horizontal_nm).toBeCloseTo(0.5168, 4);
	});

	it('reads empty values as null and an empty list as a list', async () => {
		const events = await readParquetRows(await fixtureBytes(EVENTS_PATH), EVENT_COLUMNS, {
			path: EVENTS_PATH
		});

		const unpaired = events.find((event) => event.event_key === UNPAIRED);

		expect(unpaired).toMatchObject({
			encounter_key: null,
			threat_method: null,
			cpa_method: null,
			cpa_utc: null,
			threat_addresses: []
		});
	});

	it('reads every message of the published events, in time order within each', async () => {
		const messages = await readParquetRows(await fixtureBytes(MESSAGES_PATH), MESSAGE_COLUMNS, {
			path: MESSAGES_PATH
		});

		expect(messages).toHaveLength(109);
		const charlotte = messages.filter((message) => message.event_key === CHARLOTTE);
		const times = charlotte.map((message) => message.time_utc);
		expect(times).toEqual([...times].sort((a, b) => a - b));
		expect(charlotte[0]?.time_utc).toBe(Date.parse('2026-11-29T01:58:34.240Z'));
	});

	it('leaves columns it was not asked for unread', async () => {
		const columns = { event_key: required('string') };

		const [row] = await readParquetRows(await fixtureBytes(EVENTS_PATH), columns, {
			path: EVENTS_PATH
		});

		expect(row).toEqual({ event_key: CHARLOTTE });
	});

	it('refuses a file without a declared column', async () => {
		const reading = readParquetRows(await fixtureBytes(MESSAGES_PATH), EVENT_COLUMNS, {
			path: MESSAGES_PATH
		});

		await expect(reading).rejects.toThrow(
			'ra/messages/2026-11-29.parquet must have a encounter_key column, but has none'
		);
	});

	it('refuses a column of another type', async () => {
		const columns = { address: required('int32') };

		await expect(
			readParquetRows(await fixtureBytes(EVENTS_PATH), columns, { path: EVENTS_PATH })
		).rejects.toThrow('column address must be int32, but is BYTE_ARRAY (UTF8)');
	});

	it('refuses a timestamp column read as a plain number', async () => {
		const columns = { start_utc: required('double') };

		await expect(
			readParquetRows(await fixtureBytes(EVENTS_PATH), columns, { path: EVENTS_PATH })
		).rejects.toThrow('column start_utc must be double, but is INT64 (TIMESTAMP)');
	});

	it('refuses an empty value in a column that cannot be empty', async () => {
		const columns = { encounter_key: required('string') };

		await expect(
			readParquetRows(await fixtureBytes(EVENTS_PATH), columns, { path: EVENTS_PATH })
		).rejects.toThrow(
			'ra/events/2026-11-29.parquet row 2 must have a encounter_key, but it is empty'
		);
	});

	it('refuses bytes that are not Parquet', async () => {
		const bytes = new TextEncoder().encode('not parquet').buffer;

		await expect(readParquetRows(bytes, EVENT_COLUMNS, { path: 'x.parquet' })).rejects.toThrow(
			PublishedDataError
		);
	});
});

describe('checkRow', () => {
	it('refuses a value of another kind', () => {
		expect(() => checkRow({ rows: 1.5 }, { rows: required('int32') }, 'f row 0')).toThrow(
			'f row 0 rows must be int32, got 1.5'
		);
	});

	it('refuses a list holding something other than text', () => {
		expect(() =>
			checkRow({ names: ['a', 1] }, { names: required('list of string') }, 'f row 0')
		).toThrow('f row 0 names must be list of string, got ["a",1]');
	});

	it('reads a missing value in a column that can be empty as null', () => {
		expect(checkRow({}, { callsign: nullable('string') }, 'f row 0')).toEqual({ callsign: null });
	});
});
