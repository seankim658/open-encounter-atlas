/**
 * The site's one way into the published files at a data address.
 *
 * Each read checks what it fetches: the index's fields, each file's columns
 * against the data dictionary, and each row's provenance against its date's
 * entry. A file read whole must have the size and SHA-256 the index lists.
 * A clip file is read in parts, so it must instead keep the listed size and
 * one version throughout the read.
 */

import { fetchDetectionConfig, type DetectionConfig } from './detection-config';
import { FileChangedError } from './errors';
import { fetchJson, fetchVerified, type Fetcher } from './fetch-file';
import { FOOTER_FETCH_BYTES, readParquetRows, type ColumnSpecs, type RowOf } from './parquet-rows';
import {
	CLIP_COLUMNS,
	EVENT_COLUMNS,
	MESSAGE_COLUMNS,
	type ClipRow,
	type EventRow,
	type MessageRow,
	type Provenance
} from './published-columns';
import {
	fileOfKind,
	INDEX_PATH,
	parsePublishIndex,
	type OkEntry,
	type PublishIndex
} from './publish-index';
import { RangeFile } from './range-file';
import { dataFileUrl } from './source';

export interface PublishedDataOptions {
	/** How much of a clip file's end to fetch first for its footer. */
	footerFetchBytes?: number;
}

export class PublishedData {
	readonly #base: URL;
	readonly #fetcher: Fetcher;
	readonly #footerFetchBytes: number;

	/** Read the files under BASE, a data address from dataBaseUrl, fetching with FETCHER. */
	constructor(base: URL, fetcher: Fetcher, options: PublishedDataOptions = {}) {
		this.#base = base;
		this.#fetcher = fetcher;
		this.#footerFetchBytes = options.footerFetchBytes ?? FOOTER_FETCH_BYTES;
	}

	/** Fetch and check the index. */
	async index(init?: RequestInit): Promise<PublishIndex> {
		return parsePublishIndex(await fetchJson(this.#fetcher, this.#url(INDEX_PATH), init));
	}

	/** Fetch and read the events file ENTRY lists. */
	async events(entry: OkEntry, init?: RequestInit): Promise<EventRow[]> {
		return this.#wholeFileRows(entry, 'events', EVENT_COLUMNS, init);
	}

	/** Fetch and read the messages file ENTRY lists. */
	async messages(entry: OkEntry, init?: RequestInit): Promise<MessageRow[]> {
		return this.#wholeFileRows(entry, 'messages', MESSAGE_COLUMNS, init);
	}

	/**
	 * Read the clip points of the event EVENT_KEY from the clip file ENTRY
	 * lists, fetching only the file's footer and the row groups that can hold
	 * the event. The points come sorted by address, then time.
	 */
	async clips(entry: OkEntry, eventKey: string, init?: RequestInit): Promise<ClipRow[]> {
		const file = fileOfKind(entry, 'clips');
		const source = new RangeFile(this.#fetcher, this.#url(file.path), file.bytes, init);
		const rows = await readParquetRows(source, CLIP_COLUMNS, {
			path: file.path,
			filter: { event_key: { $eq: eventKey } },
			footerFetchBytes: this.#footerFetchBytes
		});
		checkProvenance(rows, entry, file.path);
		return rows;
	}

	/** Fetch the detection config ENTRY's files were published with. */
	async config(entry: OkEntry, init?: RequestInit): Promise<DetectionConfig> {
		return fetchDetectionConfig(this.#fetcher, this.#base, entry.config_sha256, init);
	}

	async #wholeFileRows<S extends ColumnSpecs>(
		entry: OkEntry,
		kind: string,
		columns: S,
		init: RequestInit | undefined
	): Promise<RowOf<S>[]> {
		const file = fileOfKind(entry, kind);
		const bytes = await fetchVerified(this.#fetcher, this.#url(file.path), file, init);
		const rows = await readParquetRows(bytes, columns, { path: file.path });
		checkProvenance(rows, entry, file.path);
		return rows;
	}

	#url(path: string): URL {
		return dataFileUrl(this.#base, path);
	}
}

/**
 * Fail unless every row of ROWS, read from PATH, records the date, source and
 * build ENTRY names.
 *
 * A clip file read in parts has no SHA-256 check, so a stale index naming a
 * rebuilt file of the same size would otherwise go unnoticed.
 */
export function checkProvenance(
	rows: readonly Readonly<Record<string, unknown>>[],
	entry: OkEntry,
	path: string
): void {
	const expected: Provenance = {
		date: entry.date,
		source_repository: entry.source_repository,
		source_release: entry.source_release,
		config_sha256: entry.config_sha256,
		pipeline_version: entry.pipeline_version
	};
	rows.forEach((row, index) => {
		for (const [name, value] of Object.entries(expected)) {
			const actual = row[name];
			if (actual !== value) {
				throw new FileChangedError(
					`${path} row ${String(index)} must have the ${name} its index entry names, ` +
						`${JSON.stringify(value)}, but has ${JSON.stringify(actual)}`
				);
			}
		}
	});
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
