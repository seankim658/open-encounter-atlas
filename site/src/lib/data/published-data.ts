/**
 * The site's one way into the published files at a data address.
 *
 * Each read checks what it fetches: the index's fields, each file's size and
 * SHA-256 against the index, and each file's columns against the data
 * dictionary.
 */

import { fetchDetectionConfig, type DetectionConfig } from './detection-config';
import { FileChangedError } from './errors';
import { fetchJson, fetchVerified, type Fetcher } from './fetch-file';
import { readParquetRows, type ColumnSpecs, type RowOf } from './parquet-rows';
import {
	EVENT_COLUMNS,
	MESSAGE_COLUMNS,
	type EventRow,
	type MessageRow
} from './published-columns';
import {
	fileOfKind,
	INDEX_PATH,
	parsePublishIndex,
	type OkEntry,
	type PublishIndex
} from './publish-index';
import { dataFileUrl } from './source';

export class PublishedData {
	readonly #base: URL;
	readonly #fetcher: Fetcher;

	/** Read the files under BASE, a data address from dataBaseUrl, fetching with FETCHER. */
	constructor(base: URL, fetcher: Fetcher) {
		this.#base = base;
		this.#fetcher = fetcher;
	}

	/** Fetch and check the index. */
	async index(init?: RequestInit): Promise<PublishIndex> {
		return parsePublishIndex(await fetchJson(this.#fetcher, this.#url(INDEX_PATH), init));
	}

	/** Fetch and read the events file ENTRY lists. */
	async events(entry: OkEntry, init?: RequestInit): Promise<EventRow[]> {
		return this.#rows(entry, 'events', EVENT_COLUMNS, init);
	}

	/** Fetch and read the messages file ENTRY lists. */
	async messages(entry: OkEntry, init?: RequestInit): Promise<MessageRow[]> {
		return this.#rows(entry, 'messages', MESSAGE_COLUMNS, init);
	}

	/** Fetch the detection config ENTRY's files were published with. */
	async config(entry: OkEntry, init?: RequestInit): Promise<DetectionConfig> {
		return fetchDetectionConfig(this.#fetcher, this.#base, entry.config_sha256, init);
	}

	async #rows<S extends ColumnSpecs>(
		entry: OkEntry,
		kind: string,
		columns: S,
		init: RequestInit | undefined
	): Promise<RowOf<S>[]> {
		const file = fileOfKind(entry, kind);
		const bytes = await fetchVerified(this.#fetcher, this.#url(file.path), file, init);
		return readParquetRows(bytes, columns, file.path);
	}

	#url(path: string): URL {
		return dataFileUrl(this.#base, path);
	}
}

/**
 * Run LOAD, and run it once more with fresh copies when a file it fetched
 * differs from the index.
 *
 * The index and the daily files are cached for a few minutes each, so while
 * a date is rebuilt LOAD can fetch the index of one run and a file of
 * another. The second run asks the server to revalidate every copy, so the
 * index and files it reads agree. LOAD must fetch the index and every file
 * with the options it is given.
 */
export async function loadWithFreshRetry<T>(load: (init?: RequestInit) => Promise<T>): Promise<T> {
	try {
		return await load();
	} catch (error) {
		if (!(error instanceof FileChangedError)) {
			throw error;
		}
		return load({ cache: 'no-cache' });
	}
}
