import { describe, expect, it, vi } from 'vitest';
import { FIXTURE_BASE, fixtureFetcher } from '#lib/testing/fixtures.js';
import { FileChangedError, PublishedDataError } from './errors';
import type { AircraftRow } from './published-columns';
import { checkOneRowEach, loadWithFreshRetry, PublishedData } from './published-data';
import type { OkEntry } from './publish-index';

async function fixtureEntry(data: PublishedData): Promise<OkEntry> {
	const [entry] = (await data.index()).entries;
	if (entry?.source_status !== 'ok') {
		throw new Error('the fixture index must start with an ok entry');
	}
	return entry;
}

describe('PublishedData', () => {
	it('reads a date’s events, messages and config through the index', async () => {
		const data = new PublishedData(FIXTURE_BASE, fixtureFetcher());
		const entry = await fixtureEntry(data);

		const events = await data.events(entry);
		const messages = await data.messages(entry);
		const config = await data.config(entry);

		expect(events).toHaveLength(entry.files.find((file) => file.kind === 'events')?.rows ?? -1);
		expect(messages).toHaveLength(109);
		expect(config.ra.cpa_max_gap_seconds).toBe(30);
	});

	it('reads the record of each aircraft in a date’s clips', async () => {
		const data = new PublishedData(FIXTURE_BASE, fixtureFetcher());

		const aircraft = await data.aircraft(await fixtureEntry(data));

		expect(aircraft.map((row) => [row.address, row.registration, row.year_built])).toEqual([
			['a71aa5', 'N557NN', 2014],
			['a8c6e8', 'N665BC', 2004]
		]);
		expect(aircraft[0]).toMatchObject({
			aircraft_type: 'CRJ9',
			type_description: 'BOMBARDIER Regional Jet CRJ-900',
			owner_operator: 'AMERICAN AIRLINES INC',
			database_flags: []
		});
	});

	it('refuses an aircraft file with two rows for one aircraft', () => {
		const row = { address: 'a71aa5' } as AircraftRow;

		expect(() => {
			checkOneRowEach([row, row], 'ra/aircraft/2026-11-29.parquet');
		}).toThrow(PublishedDataError);
	});

	it('passes request options to every fetch', async () => {
		const fetcher = vi.fn(fixtureFetcher());
		const data = new PublishedData(FIXTURE_BASE, fetcher);
		const init = { cache: 'no-cache' } as const;

		const entry = (await data.index(init)).entries[0] as OkEntry;
		await data.events(entry, init);
		await data.config(entry, init);

		expect(fetcher).toHaveBeenCalledTimes(3);
		for (const [, options] of fetcher.mock.calls) {
			expect(options).toEqual(init);
		}
	});

	it('refuses an events file that differs from the index', async () => {
		const changed = new Uint8Array(5481);
		const data = new PublishedData(
			FIXTURE_BASE,
			fixtureFetcher({ 'ra/events/2026-11-29.parquet': changed })
		);

		await expect(data.events(await fixtureEntry(data))).rejects.toThrow(FileChangedError);
	});
});

describe('loadWithFreshRetry', () => {
	it('loads once when nothing changed', async () => {
		const load = vi.fn((init?: RequestInit) => Promise.resolve(init));

		await expect(loadWithFreshRetry(load)).resolves.toBeUndefined();
		expect(load).toHaveBeenCalledTimes(1);
	});

	it('loads again with fresh copies when a file changed', async () => {
		const load = vi
			.fn<(init?: RequestInit) => Promise<string>>()
			.mockRejectedValueOnce(new FileChangedError('changed'))
			.mockResolvedValueOnce('fresh');

		await expect(loadWithFreshRetry(load)).resolves.toBe('fresh');
		expect(load).toHaveBeenLastCalledWith({ cache: 'no-cache' });
	});

	it('fails when a file still differs with fresh copies', async () => {
		const load = vi.fn(() => Promise.reject(new FileChangedError('changed')));

		await expect(loadWithFreshRetry(load)).rejects.toThrow(FileChangedError);
		expect(load).toHaveBeenCalledTimes(2);
	});

	it('does not retry other failures', async () => {
		const load = vi.fn(() => Promise.reject(new PublishedDataError('answered 404')));

		await expect(loadWithFreshRetry(load)).rejects.toThrow('answered 404');
		expect(load).toHaveBeenCalledTimes(1);
	});
});
