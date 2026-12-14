import { afterEach, describe, expect, it, vi } from 'vitest';
import {
	FIXTURE_BASE,
	fixtureFetcher,
	okEntryOf,
	readFixture,
	readFixtureIndex
} from '#lib/testing/fixtures.js';
import { FileChangedError, PublishedDataError } from './errors';
import { fetchJson, fetchVerified, sha256Hex } from './fetch-file';
import { fileOfKind, parsePublishIndex } from './publish-index';

const EVENTS_PATH = 'ra/events/2026-11-29.parquet';
const EVENTS = fileOfKind(okEntryOf(parsePublishIndex(await readFixtureIndex())), 'events');

function eventsUrl(): URL {
	return new URL(EVENTS_PATH, FIXTURE_BASE);
}

afterEach(() => {
	vi.unstubAllGlobals();
});

describe('fetchVerified', () => {
	it('returns a file whose size and digest match the index', async () => {
		const body = await fetchVerified(fixtureFetcher(), eventsUrl(), EVENTS);

		expect(body.byteLength).toBe(EVENTS.bytes);
	});

	it('refuses a file of another size', async () => {
		const shorter = (await readFixture(EVENTS_PATH)).slice(1);
		const fetcher = fixtureFetcher({ [EVENTS_PATH]: shorter });

		await expect(fetchVerified(fetcher, eventsUrl(), EVENTS)).rejects.toThrow(
			`must be ${String(EVENTS.bytes)} bytes, as the index lists it, but is ${String(EVENTS.bytes - 1)}`
		);
	});

	it('refuses a file of the same size with other bytes', async () => {
		const changed = await readFixture(EVENTS_PATH);
		changed[100] = (changed[100] ?? 0) ^ 0xff;
		const fetcher = fixtureFetcher({ [EVENTS_PATH]: changed });

		await expect(fetchVerified(fetcher, eventsUrl(), EVENTS)).rejects.toThrow(FileChangedError);
	});

	it('reports a failed request as unreadable, not as a changed file', async () => {
		const missing = new URL('ra/events/2026-11-26.parquet', FIXTURE_BASE);

		const fetching = fetchVerified(fixtureFetcher(), missing, EVENTS);

		await expect(fetching).rejects.toThrow(/answered 404 Not Found/);
		await expect(fetching).rejects.not.toBeInstanceOf(FileChangedError);
	});

	it('reports a network failure with its cause', async () => {
		const failing = () => Promise.reject(new TypeError('Failed to fetch'));

		await expect(fetchVerified(failing, eventsUrl(), EVENTS)).rejects.toThrow(
			/2026-11-29.parquet could not be fetched/
		);
	});

	it('passes request options through', async () => {
		const fetcher = vi.fn(fixtureFetcher());

		await fetchVerified(fetcher, eventsUrl(), EVENTS, { cache: 'no-cache' });

		expect(fetcher).toHaveBeenCalledWith(eventsUrl(), { cache: 'no-cache' });
	});
});

describe('fetchJson', () => {
	it('parses a JSON file', async () => {
		const index = await fetchJson(fixtureFetcher(), new URL('index.json', FIXTURE_BASE));

		expect(index).toHaveProperty('schema_version', 1);
	});

	it('refuses a body that is not JSON', async () => {
		const fetcher = fixtureFetcher({ 'index.json': new TextEncoder().encode('<html>') });

		await expect(fetchJson(fetcher, new URL('index.json', FIXTURE_BASE))).rejects.toThrow(
			/must hold JSON, but it does not parse/
		);
	});
});

describe('sha256Hex', () => {
	it('gives the SHA-256 of bytes as lowercase hex', async () => {
		const bytes = new TextEncoder().encode('abc');

		expect(await sha256Hex(bytes.buffer)).toBe(
			'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad'
		);
	});

	it('explains that hashing needs a secure page where the browser offers none', async () => {
		vi.stubGlobal('crypto', {});

		await expect(sha256Hex(new ArrayBuffer(0))).rejects.toThrow(PublishedDataError);
		await expect(sha256Hex(new ArrayBuffer(0))).rejects.toThrow(
			/served over HTTPS or from localhost/
		);
	});
});
