/**
 * Serve a local copy of staging beside the dev and preview servers.
 *
 * When ATLAS_LOCAL_DATA names a folder, such as one scripts/copy_staging.py
 * wrote, it is served on its own port, ATLAS_LOCAL_DATA_PORT or 4174, as the
 * public bucket serves the published files. A port of its own makes it
 * another origin, as the data domain is, so a local replay reads through
 * the same cross-origin rules as the live site.
 */

import { existsSync } from 'node:fs';
import path from 'node:path';
import type { Plugin } from 'vite';
import { startRangeServer, type RangeServer } from './range-server.ts';

export const LOCAL_DATA_SETTING = 'ATLAS_LOCAL_DATA';
export const LOCAL_DATA_PORT_SETTING = 'ATLAS_LOCAL_DATA_PORT';
export const DEFAULT_LOCAL_DATA_PORT = 4174;

export interface LocalDataSettings {
	/** The folder to serve, holding index.json. */
	folder: string;
	port: number;
}

/** Read the local data settings from ENV, or undefined when no folder is named. */
export function localDataSettings(
	env: Readonly<Record<string, string | undefined>>,
	baseDir: string
): LocalDataSettings | undefined {
	const folder = env[LOCAL_DATA_SETTING]?.trim() ?? '';
	if (folder === '') {
		return undefined;
	}
	const resolved = path.resolve(baseDir, folder);
	if (!existsSync(path.join(resolved, 'index.json'))) {
		throw new Error(
			`${LOCAL_DATA_SETTING} must name a folder holding index.json, such as a staging copy, ` +
				`got ${folder}`
		);
	}
	const portText = env[LOCAL_DATA_PORT_SETTING]?.trim() ?? '';
	const port = portText === '' ? DEFAULT_LOCAL_DATA_PORT : Number(portText);
	if (!Number.isInteger(port) || port < 1 || port > 65_535) {
		throw new Error(`${LOCAL_DATA_PORT_SETTING} must be a port from 1 to 65535, got ${portText}`);
	}
	return { folder: resolved, port };
}

/** Serve SETTINGS' folder while the dev or preview server runs, or do nothing without settings. */
export function localData(settings: LocalDataSettings | undefined): Plugin {
	let running: RangeServer | undefined;

	async function start(log: (message: string) => void): Promise<void> {
		if (settings === undefined || running !== undefined) {
			return;
		}
		try {
			running = await startRangeServer(settings.folder, settings.port);
		} catch (error) {
			throw new Error(
				`cannot serve ${LOCAL_DATA_SETTING} on port ${String(settings.port)}; set ` +
					`${LOCAL_DATA_PORT_SETTING} to a free port`,
				{ cause: error }
			);
		}
		log(`  local data: ${settings.folder} at ${running.url.href}`);
		log(`  set PUBLIC_DATA_URL=${running.url.href} to read it`);
	}

	async function stop(): Promise<void> {
		await running?.close();
		running = undefined;
	}

	return {
		name: 'atlas-local-data',
		async configureServer(server) {
			await start((message) => {
				server.config.logger.info(message);
			});
			server.httpServer?.once('close', () => void stop());
		},
		async configurePreviewServer(server) {
			await start((message) => {
				server.config.logger.info(message);
			});
			server.httpServer.once('close', () => void stop());
		}
	};
}
