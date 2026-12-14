/**
 * The site's one way into the published files at a data address.
 *
 * Each read checks what it fetches: the index's fields, each file's columns
 * against the data dictionary, and each row's provenance against its date's
 * entry. A file read whole must have the size and SHA-256 the index lists.
 * A clip file is read in parts, so it must instead keep the listed size and
 * one version throughout the read, and its first request fetches exactly
 * the footer the index lists.
 */

import { fetchDetectionConfig, type DetectionConfig } from './detection-config';
import { FileChangedError, PublishedDataError } from './errors';
import { fetchJson, fetchVerified, type Fetcher } from './fetch-file';
import { WHOLE_FILE_BYTES, readParquetRows, type ColumnSpecs, type RowOf } from './parquet-rows';
import {
	AIRCRAFT_COLUMNS,
	CLIP_COLUMNS,
	EVENT_COLUMNS,
	MESSAGE_COLUMNS,
	type AircraftRow,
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
	/** Fetch a clip file smaller than this whole, in one request. */
	wholeFileBytes?: number;
}

export class PublishedData {
	readonly #base: URL;
	readonly #fetcher: Fetcher;
	readonly #wholeFileBytes: number;

	/** Read the files under BASE, a data address from dataBaseUrl, fetching with FETCHER. */
	constructor(base: URL, fetcher: Fetcher, options: PublishedDataOptions = {}) {
		this.#base = base;
		this.#fetcher = fetcher;
		this.#wholeFileBytes = options.wholeFileBytes ?? WHOLE_FILE_BYTES;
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
			footerBytes: file.footer_bytes,
			wholeFileBytes: this.#wholeFileBytes
		});
		checkSource(rows, entry, file.path);
		return rows;
	}

	/**
	 * Fetch and read the aircraft file ENTRY lists, the database record of each
	 * aircraft in the date's clips, one row each.
	 */
	async aircraft(entry: OkEntry, init?: RequestInit): Promise<AircraftRow[]> {
		const rows = await this.#wholeFileRows(entry, 'aircraft', AIRCRAFT_COLUMNS, init);
		checkOneRowEach(rows, fileOfKind(entry, 'aircraft').path);
		return rows;
	}

	/** Fetch the detection config whose SHA-256 is SHA256, as a published row names it. */
	async config(sha256: string, init?: RequestInit): Promise<DetectionConfig> {
		return fetchDetectionConfig(this.#fetcher, this.#base, sha256, init);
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
		checkSource(rows, entry, file.path);
		return rows;
	}

	#url(path: string): URL {
		return dataFileUrl(this.#base, path);
	}
}

/**
 * Fail unless every row of ROWS, read from PATH, records the date and the
 * source release ENTRY names.
 *
 * A clip file read in parts has no SHA-256 check, so a stale index naming a
 * file rebuilt from another release would otherwise go unnoticed. The code
 * version and config a row names are those of the stage that built it, and
 * the stages of one date can be built by different code or config, so they
 * are not checked against the index.
 */
export function checkSource(
	rows: readonly Readonly<Record<string, unknown>>[],
	entry: OkEntry,
	path: string
): void {
	const expected: Pick<Provenance, 'date' | 'source_repository' | 'source_release'> = {
		date: entry.date,
		source_repository: entry.source_repository,
		source_release: entry.source_release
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

/** Fail unless every aircraft of ROWS, read from PATH, has one row. */
export function checkOneRowEach(rows: readonly AircraftRow[], path: string): void {
	const seen = new Set<string>();
	for (const row of rows) {
		if (seen.has(row.address)) {
			throw new PublishedDataError(
				`${path} must have one row for each aircraft, but has more for ${row.address}`
			);
		}
		seen.add(row.address);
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
