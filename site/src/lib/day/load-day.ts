/**
 * Load what a date page shows: the date's entry, the dates around it in the
 * index and, when it has files, its advisory events and aircraft records. The
 * home page shows the latest date with files in the same way.
 *
 * A date without source data is reported as such, never as a date without
 * events, so a gap in the archive is never mistaken for a quiet day.
 */

import type { AircraftRow, EventRow } from '#lib/data/published-columns.js';
import { loadWithFreshRetry, type PublishedData } from '#lib/data/published-data.js';
import {
	fileOfKind,
	latestDateWithFiles,
	type DateEntry,
	type NoDataEntry,
	type OkEntry,
	type PublishIndex
} from '#lib/data/publish-index.js';

const LAYER = 'ra';

/** How many dates the strip of nearby dates holds at most. */
export const STRIP_SIZE = 10;

/** The index lists no such date. */
export class DayNotFoundError extends Error {
	override name = 'DayNotFoundError';
}

/** A date in the strip of nearby dates, with its event count or null when it has no data. */
export interface StripDate {
	date: string;
	events: number | null;
}

/** The first and last dates the index lists. */
export interface DateRange {
	first: string;
	last: string;
}

interface DayCommon {
	date: string;
	strip: StripDate[];
	range: DateRange;
	/** The latest date with files, which every date page links to. */
	latest: string | null;
	/** Every date with files, in date order, which the date picker offers. */
	withData: string[];
	dictionaryPath: string;
}

export type DayData = DayCommon &
	(
		| { status: 'no-data'; entry: NoDataEntry }
		| { status: 'ok'; entry: OkEntry; events: EventRow[]; aircraft: AircraftRow[] }
	);

/** Load DATE's page from DATA. */
export async function loadDay(data: PublishedData, date: string): Promise<DayData> {
	return loadWithFreshRetry(async (init) => dayOf(data, await data.index(init), date, init));
}

/** Load the page of the latest date with files from DATA, or null when no date has any. */
export async function loadLatestDay(data: PublishedData): Promise<DayData | null> {
	return loadWithFreshRetry(async (init) => {
		const index = await data.index(init);
		const latest = latestDateWithFiles(index, LAYER);
		return latest === undefined ? null : await dayOf(data, index, latest, init);
	});
}

async function dayOf(
	data: PublishedData,
	index: PublishIndex,
	date: string,
	init: RequestInit | undefined
): Promise<DayData> {
	const entry = entryOf(index, date);
	const entries = layerEntries(index);
	const common = {
		date,
		strip: stripAround(entries, date, STRIP_SIZE),
		range: { first: entries[0]?.date ?? date, last: entries.at(-1)?.date ?? date },
		latest: latestDateWithFiles(index, LAYER) ?? null,
		withData: entries.filter((each) => each.source_status === 'ok').map((each) => each.date),
		dictionaryPath: index.data_dictionary
	};
	if (entry.source_status !== 'ok') {
		return { ...common, status: 'no-data', entry };
	}
	const [events, aircraft] = await Promise.all([
		data.events(entry, init),
		data.aircraft(entry, init)
	]);
	return { ...common, status: 'ok', entry, events, aircraft };
}

function entryOf(index: PublishIndex, date: string): DateEntry {
	const entry = index.entries.find((each) => each.layer === LAYER && each.date === date);
	if (entry === undefined) {
		throw new DayNotFoundError(`${date} is not a published date`);
	}
	return entry;
}

/** Return the layer's entries of INDEX in date order. */
function layerEntries(index: PublishIndex): DateEntry[] {
	return index.entries
		.filter((entry) => entry.layer === LAYER)
		.sort((a, b) => a.date.localeCompare(b.date));
}

/**
 * Return up to SIZE of ENTRIES, which are in date order, as a strip around DATE: centred on it
 * where the entries allow, and running up to the first or last entry where they do not.
 */
export function stripAround(
	entries: readonly DateEntry[],
	date: string,
	size: number
): StripDate[] {
	const at = entries.findIndex((entry) => entry.date === date);
	const start = windowStart(entries.length, at, size);
	return entries.slice(start, start + size).map(stripDate);
}

/**
 * Return where a window of SIZE items starts in a list of LENGTH items, so it holds the item at
 * AT as near its middle as the list's ends allow.
 */
export function windowStart(length: number, at: number, size: number): number {
	const centred = at - Math.floor((size - 1) / 2);
	return Math.max(0, Math.min(centred, length - size));
}

function stripDate(entry: DateEntry): StripDate {
	if (entry.source_status !== 'ok') {
		return { date: entry.date, events: null };
	}
	return { date: entry.date, events: fileOfKind(entry, 'events').rows };
}
