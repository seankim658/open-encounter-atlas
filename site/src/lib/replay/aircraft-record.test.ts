import { describe, expect, it } from 'vitest';
import { readParquetRows } from '#lib/data/parquet-rows.js';
import { AIRCRAFT_COLUMNS } from '#lib/data/published-columns.js';
import { readFixture } from '#lib/testing/fixtures.js';
import {
	faaRegistryUrl,
	flagLabel,
	isEmptyRecord,
	militaryAddresses,
	recordsByAddress
} from './aircraft-record';

describe('faaRegistryUrl', () => {
	it('links a US registration to its FAA registry entry', () => {
		expect(faaRegistryUrl('N557NN')).toBe(
			'https://registry.faa.gov/AircraftInquiry/Search/NNumberResult?nNumberTxt=N557NN'
		);
	});

	it('links no other registration', () => {
		expect(faaRegistryUrl('C-GKWJ')).toBeNull();
		expect(faaRegistryUrl('N0123')).toBeNull();
		expect(faaRegistryUrl(null)).toBeNull();
	});
});

describe('flagLabel', () => {
	it('names the flags adsb.lol sets in words', () => {
		expect(flagLabel('ladd')).toBe('LADD (limiting aircraft data displayed)');
		expect(flagLabel('military')).toBe('military');
	});

	it('shows a flag it does not know as given', () => {
		expect(flagLabel('new_flag')).toBe('new_flag');
	});
});

describe('aircraft records', () => {
	it('reads the fixture aircraft by address', async () => {
		const path = 'ra/aircraft/2026-11-29.parquet';
		const rows = await readParquetRows((await readFixture(path)).buffer, AIRCRAFT_COLUMNS, {
			path
		});

		const records = recordsByAddress(rows);

		const record = records.get('a71aa5');
		expect(record).toMatchObject({
			registration: 'N557NN',
			aircraft_type: 'CRJ9',
			year_built: 2014,
			database_flags: []
		});
		expect(record !== undefined && isEmptyRecord(record)).toBe(false);
	});

	it('finds military aircraft by their flag, leaving out those without one', async () => {
		const path = 'ra/aircraft/2026-11-29.parquet';
		const [row] = await readParquetRows((await readFixture(path)).buffer, AIRCRAFT_COLUMNS, {
			path
		});
		if (row === undefined) throw new Error('the fixture must have an aircraft');

		const rows = [
			{ ...row, address: 'ae0001', database_flags: ['military', 'interesting'] },
			{ ...row, address: 'a00002', database_flags: ['ladd'] },
			{ ...row, address: 'a00003', database_flags: [] },
			{ ...row, address: 'a00004', database_flags: null }
		];

		expect(militaryAddresses(rows)).toEqual(new Set(['ae0001']));
	});

	it('finds a record empty when it holds none of the values shown', async () => {
		const path = 'ra/aircraft/2026-11-29.parquet';
		const [row] = await readParquetRows((await readFixture(path)).buffer, AIRCRAFT_COLUMNS, {
			path
		});
		if (row === undefined) throw new Error('the fixture must have an aircraft');

		const empty = {
			...row,
			registration: null,
			aircraft_type: null,
			type_description: null,
			owner_operator: null,
			year_built: null,
			database_flags: []
		};

		expect(isEmptyRecord(empty)).toBe(true);
	});
});
