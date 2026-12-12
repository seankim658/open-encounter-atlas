import { cp, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { PublishedData } from '#lib/data/published-data.js';
import { startRangeServer, type RangeServer } from '#lib/dev/range-server.js';
import { PUBLISHED_FIXTURES } from '#lib/testing/fixtures.js';
import { loadReplay, ReplayNotFoundError } from './load-replay';

const CHARLOTTE = '2026-11-29:a71aa5:01:58:34.2';

let root: string;
let server: RangeServer;

beforeEach(async () => {
	root = await mkdtemp(path.join(tmpdir(), 'replay-'));
	await cp(PUBLISHED_FIXTURES, root, { recursive: true });
	server = await startRangeServer(root);
});

afterEach(async () => {
	await server.close();
	await rm(root, { recursive: true, force: true });
});

function data(): PublishedData {
	return new PublishedData(server.url, fetch);
}

/** Add a date without source data to the served index. */
async function addMissingDate(date: string): Promise<void> {
	const file = path.join(root, 'index.json');
	const index = JSON.parse(await readFile(file, 'utf8')) as { entries: unknown[] };
	index.entries.push({
		date,
		layer: 'ra',
		source_status: 'missing',
		source_repository: null,
		source_release: null,
		config_sha256: null,
		pipeline_version: null,
		files: []
	});
	await writeFile(file, JSON.stringify(index));
}

describe('loadReplay', () => {
	it('loads an event with its clips, config and partner', async () => {
		const replay = await loadReplay(data(), '2026-11-29', CHARLOTTE);

		if (replay.status !== 'ok') throw new Error('the Charlotte date must have data');
		expect(replay.view.event.event_key).toBe(CHARLOTTE);
		expect(replay.view.partner?.address).toBe('a8c6e8');
		expect(replay.clips).toHaveLength(547);
		expect(replay.config.ra.cpa_max_gap_seconds).toBe(30);
	});

	it('reports a date without source data as having none', async () => {
		await addMissingDate('2026-11-30');

		const replay = await loadReplay(data(), '2026-11-30', '2026-11-30:a71aa5:01:00:00.0');

		expect(replay.status).toBe('no-data');
	});

	it('cannot find a date the index does not list', async () => {
		await expect(loadReplay(data(), '2026-11-28', '2026-11-28:a71aa5:01:00:00.0')).rejects.toThrow(
			ReplayNotFoundError
		);
	});

	it('cannot find an event its date does not hold', async () => {
		await expect(loadReplay(data(), '2026-11-29', '2026-11-29:a71aa5:09:00:00.0')).rejects.toThrow(
			'2026-11-29 has no advisory event 2026-11-29:a71aa5:09:00:00.0'
		);
	});
});
