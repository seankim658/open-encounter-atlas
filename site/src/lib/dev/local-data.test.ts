import { EventEmitter } from 'node:events';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import type { PreviewServer } from 'vite';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { DEFAULT_LOCAL_DATA_PORT, localData, localDataSettings } from './local-data';

let folder: string;

beforeEach(async () => {
	folder = await mkdtemp(path.join(tmpdir(), 'local-data-'));
	await writeFile(path.join(folder, 'index.json'), '{}');
});

afterEach(async () => {
	await rm(folder, { recursive: true, force: true });
});

describe('localDataSettings', () => {
	it('names no folder when the setting is empty', () => {
		expect(localDataSettings({}, '/site')).toBeUndefined();
		expect(localDataSettings({ ATLAS_LOCAL_DATA: ' ' }, '/site')).toBeUndefined();
	});

	it('reads a folder relative to the site, on the default port', () => {
		const settings = localDataSettings(
			{ ATLAS_LOCAL_DATA: path.basename(folder) },
			path.dirname(folder)
		);

		expect(settings).toEqual({ folder, port: DEFAULT_LOCAL_DATA_PORT });
	});

	it('refuses a folder without an index', async () => {
		await rm(path.join(folder, 'index.json'));

		expect(() => localDataSettings({ ATLAS_LOCAL_DATA: folder }, '/site')).toThrow(
			/ATLAS_LOCAL_DATA must name a folder holding index.json/
		);
	});

	it('refuses a port that is not one', () => {
		expect(() =>
			localDataSettings({ ATLAS_LOCAL_DATA: folder, ATLAS_LOCAL_DATA_PORT: '70000' }, '/site')
		).toThrow('ATLAS_LOCAL_DATA_PORT must be a port from 1 to 65535, got 70000');
	});
});

describe('localData', () => {
	it('serves the folder while the preview server runs, and stops with it', async () => {
		const plugin = localData({ folder, port: 0 });
		const messages: string[] = [];
		const httpServer = new EventEmitter();
		const server = {
			config: { logger: { info: (message: string) => messages.push(message) } },
			httpServer
		} as unknown as PreviewServer;
		const hook = plugin.configurePreviewServer as (server: PreviewServer) => Promise<void>;

		await hook(server);
		const url = /at (http:\S+)/.exec(messages.join('\n'))?.[1] ?? '';
		const served = await fetch(new URL('index.json', url));
		httpServer.emit('close');

		expect(served.status).toBe(200);
		expect(messages.join('\n')).toContain(`set PUBLIC_DATA_URL=${url}`);
	});

	it('serves nothing without settings', async () => {
		const plugin = localData(undefined);
		const messages: string[] = [];
		const server = {
			config: { logger: { info: (message: string) => messages.push(message) } },
			httpServer: new EventEmitter()
		} as unknown as PreviewServer;
		const hook = plugin.configurePreviewServer as (server: PreviewServer) => Promise<void>;

		await hook(server);

		expect(messages).toEqual([]);
	});
});
