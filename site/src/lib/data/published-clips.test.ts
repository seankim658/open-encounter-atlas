/**
 * Reading one event's clip points by range requests, from a local server that
 * answers as the public bucket does.
 */

import { createHash } from 'node:crypto';
import { cp, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { parquetMetadata } from 'hyparquet';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { okEntryOf, PUBLISHED_FIXTURES, readFixtureIndex } from '#lib/testing/fixtures.js';
import { startRangeServer, type RangeServer } from '#lib/dev/range-server.js';
import { FileChangedError, PublishedDataError } from './errors';
import type { Fetcher } from './fetch-file';
import { PublishedData } from './published-data';
import { parsePublishIndex, type OkEntry } from './publish-index';

const CLIPS_PATH = 'ra/clips/2026-11-29.parquet';
const ROW_GROUP_FIXTURES = path.resolve(PUBLISHED_FIXTURES, '../row-groups');
const CHARLOTTE = '2026-11-29:a71aa5:01:58:34.2';
// Read even a small fixture by range requests, as a busy day's file is read.
const RANGE_READS = { wholeFileBytes: 0 };

let root: string;
let server: RangeServer;

beforeEach(async () => {
	root = await mkdtemp(path.join(tmpdir(), 'clips-'));
});

afterEach(async () => {
	await server.close();
	await rm(root, { recursive: true, force: true });
});

/** Serve a copy of FIXTURES, so a test can change files while it reads them. */
async function serve(fixtures: string): Promise<URL> {
	await cp(fixtures, root, { recursive: true });
	server = await startRangeServer(root);
	return server.url;
}

/** Return the fixture's entry, listing the clip file being served as it is now. */
async function entryForServedClips(): Promise<OkEntry> {
	const entry = okEntryOf(parsePublishIndex(await readFixtureIndex()));
	const bytes = await readFile(path.join(root, CLIPS_PATH));
	const clips = {
		kind: 'clips',
		path: CLIPS_PATH,
		rows: 0,
		bytes: bytes.byteLength,
		sha256: createHash('sha256').update(bytes).digest('hex'),
		footer_bytes: footerBytes(bytes)
	};
	return { ...entry, files: [...entry.files.filter((file) => file.kind !== 'clips'), clips] };
}

/** Return how many bytes at the end of BYTES, a Parquet file, hold its footer. */
function footerBytes(bytes: Buffer): number {
	return bytes.readUInt32LE(bytes.byteLength - 8) + 8;
}

/** Return each row group's byte span in the served clip file, as [first, after last]. */
async function rowGroupSpans(): Promise<[number, number][]> {
	const bytes = await readFile(path.join(root, CLIPS_PATH));
	const metadata = parquetMetadata(new Uint8Array(bytes));
	return metadata.row_groups.map((group) => {
		const starts = group.columns.map((column) =>
			Number(column.meta_data?.dictionary_page_offset ?? column.meta_data?.data_page_offset)
		);
		const ends = group.columns.map(
			(column, index) => (starts[index] ?? 0) + Number(column.meta_data?.total_compressed_size)
		);
		return [Math.min(...starts), Math.max(...ends)];
	});
}

/** Return the byte span each range request asked for, as [first, after last]. */
function requestedSpans(size: number): [number, number][] {
	return server.requests.map((request) => {
		const match = /^bytes=(\d*)-(\d*)$/.exec(request.range ?? '');
		const [, first = '', last = ''] = match ?? [];
		if (first === '') {
			return [size - Number(last), size];
		}
		return [Number(first), last === '' ? size : Number(last) + 1];
	});
}

function overlaps(
	[start, end]: [number, number],
	[otherStart, otherEnd]: [number, number]
): boolean {
	return start < otherEnd && otherStart < end;
}

describe('PublishedData.clips', () => {
	it('reads every point of one event, sorted by address then time', async () => {
		const data = new PublishedData(await serve(PUBLISHED_FIXTURES), fetch);

		const points = await data.clips(await entryForServedClips(), CHARLOTTE);

		expect(points).toHaveLength(547);
		expect(new Set(points.map((point) => point.event_key))).toEqual(new Set([CHARLOTTE]));
		expect(points.filter((point) => point.address === 'a71aa5')).toHaveLength(303);
		expect(points[0]).toMatchObject({
			address: 'a71aa5',
			time_utc: Date.parse('2026-11-29T01:53:38.360Z'),
			on_ground: false
		});
		const order = points.map((point) => `${point.address} ${String(point.time_utc)}`);
		expect(order).toEqual([...order].sort());
	});

	it('fetches a file smaller than the first footer fetch in one request', async () => {
		const data = new PublishedData(await serve(PUBLISHED_FIXTURES), fetch);

		await data.clips(await entryForServedClips(), CHARLOTTE);

		expect(server.requests).toHaveLength(1);
		expect(server.requests[0]?.status).toBe(206);
	});

	it('finds no points for an event the file does not hold', async () => {
		const data = new PublishedData(await serve(PUBLISHED_FIXTURES), fetch);

		const points = await data.clips(await entryForServedClips(), '2026-11-29:a2c205:20:19:37.7');

		expect(points).toEqual([]);
	});

	it('first fetches exactly the footer the index lists', async () => {
		const base = await serve(ROW_GROUP_FIXTURES);
		const data = new PublishedData(base, fetch, RANGE_READS);
		const entry = await entryForServedClips();
		const clips = entry.files.find((file) => file.kind === 'clips');

		await data.clips(entry, '2026-11-29:a8c6e8:02:58:34.5');

		const [footer] = requestedSpans(clips?.bytes ?? 0);
		expect(footer).toEqual([(clips?.bytes ?? 0) - (clips?.footer_bytes ?? 0), clips?.bytes ?? 0]);
	});

	it('fetches only the row groups whose key range holds the event', async () => {
		const base = await serve(ROW_GROUP_FIXTURES);
		const data = new PublishedData(base, fetch, RANGE_READS);
		const entry = await entryForServedClips();
		const spans = await rowGroupSpans();
		expect(spans).toHaveLength(3);
		const [first, second, third] = spans as [[number, number], [number, number], [number, number]];

		const points = await data.clips(entry, '2026-11-29:a8c6e8:02:58:34.5');

		expect(points).toHaveLength(544);
		const requested = requestedSpans(entry.files[2]?.bytes ?? 0).slice(1);
		expect(requested.length).toBeGreaterThan(0);
		for (const span of requested) {
			expect(overlaps(span, first)).toBe(false);
			expect(overlaps(span, second)).toBe(true);
			expect(overlaps(span, third)).toBe(false);
		}
	});

	it('reads an event whose points run from one row group into the next', async () => {
		const base = await serve(ROW_GROUP_FIXTURES);
		const data = new PublishedData(base, fetch, RANGE_READS);

		const points = await data.clips(await entryForServedClips(), '2026-11-29:a71aa5:04:58:34.2');

		expect(points).toHaveLength(547);
	});

	it('fails when the file is replaced partway through the read', async () => {
		const base = await serve(ROW_GROUP_FIXTURES);
		const entry = await entryForServedClips();
		const replaceAfterFooter: Fetcher = async (input, init) => {
			const response = await fetch(input, init);
			if (server.requests.length === 1) {
				const file = path.join(root, CLIPS_PATH);
				const bytes = await readFile(file);
				bytes[0] = (bytes[0] ?? 0) ^ 0xff;
				await writeFile(file, bytes);
			}
			return response;
		};
		const data = new PublishedData(base, replaceAfterFooter, RANGE_READS);

		await expect(data.clips(entry, CHARLOTTE)).rejects.toThrow(/changed while it was being read/);
		expect(server.requests.at(-1)?.status).toBe(412);
	});

	it('fails as changed when the file is not the size the index lists', async () => {
		const base = await serve(PUBLISHED_FIXTURES);
		const entry = await entryForServedClips();
		const listed = {
			...entry,
			files: entry.files.map((file) => ({ ...file, bytes: file.bytes + 1 }))
		};
		const data = new PublishedData(base, fetch);

		await expect(data.clips(listed, CHARLOTTE)).rejects.toThrow(FileChangedError);
	});

	it('fails as changed when the rows name another release than the index', async () => {
		const base = await serve(PUBLISHED_FIXTURES);
		const entry = { ...(await entryForServedClips()), source_release: 'v2026.11.29-other' };
		const data = new PublishedData(base, fetch);

		await expect(data.clips(entry, CHARLOTTE)).rejects.toThrow(
			/row 0 must have the source_release its index entry names, "v2026.11.29-other"/
		);
	});

	it('reads rows built by other code or config than the index entry names', async () => {
		const base = await serve(PUBLISHED_FIXTURES);
		const entry = {
			...(await entryForServedClips()),
			pipeline_version: '0.0.2+later',
			config_sha256: 'f'.repeat(64)
		};
		const data = new PublishedData(base, fetch);

		expect((await data.clips(entry, CHARLOTTE)).length).toBeGreaterThan(0);
	});

	it('refuses a server that hides the ETag', async () => {
		const base = await serve(PUBLISHED_FIXTURES);
		const withoutEtag: Fetcher = async (input, init) => {
			const response = await fetch(input, init);
			const headers = new Headers(response.headers);
			headers.delete('ETag');
			return new Response(response.body, { status: response.status, headers });
		};
		const data = new PublishedData(base, withoutEtag);

		const reading = data.clips(await entryForServedClips(), CHARLOTTE);

		await expect(reading).rejects.toThrow(PublishedDataError);
		await expect(reading).rejects.toThrow(/must send a strong ETag/);
	});

	it('refuses a server that ignores range requests', async () => {
		const base = await serve(PUBLISHED_FIXTURES);
		const ignoringRanges: Fetcher = (input, init) => {
			const headers = new Headers(init?.headers);
			headers.delete('Range');
			return fetch(input, { ...init, headers });
		};
		const data = new PublishedData(base, ignoringRanges);

		await expect(data.clips(await entryForServedClips(), CHARLOTTE)).rejects.toThrow(
			/must answer a range request with 206 Partial Content, but answered 200/
		);
	});
});
