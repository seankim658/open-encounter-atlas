/**
 * Load what a date page shows: the date's entry, its neighbours in the index
 * and, when it has files, its advisory events. The home page shows the
 * latest date with files in the same way.
 *
 * A date without source data is reported as such, never as a date without
 * events, so a gap in the archive is never mistaken for a quiet day.
 */

import type { EventRow } from '#lib/data/published-columns.js';
import { loadWithFreshRetry, type PublishedData } from '#lib/data/published-data.js';
import {
	latestDateWithFiles,
	type DateEntry,
	type NoDataEntry,
	type OkEntry,
	type PublishIndex
} from '#lib/data/publish-index.js';

const LAYER = 'ra';

/** The index lists no such date. */
export class DayNotFoundError extends Error {
	override name = 'DayNotFoundError';
}

/** The dates the index lists either side of a date, with or without data. */
export interface Neighbours {
	previous: string | null;
	next: string | null;
}

interface DayCommon {
	date: string;
	neighbours: Neighbours;
	dictionaryPath: string;
}

export type DayData = DayCommon &
	(
		{ status: 'no-data'; entry: NoDataEntry } | { status: 'ok'; entry: OkEntry; events: EventRow[] }
	);

export interface LatestDay {
	/** The latest date with files, or null when no date has any. */
	day: DayData | null;
	/** The dates after it, all without source data, latest first. */
	later: NoDataEntry[];
}

/** Load DATE's page from DATA. */
export async function loadDay(data: PublishedData, date: string): Promise<DayData> {
	return loadWithFreshRetry(async (init) => dayOf(data, await data.index(init), date, init));
}

/** Load the page of the latest date with files from DATA, with the dates after it. */
export async function loadLatestDay(data: PublishedData): Promise<LatestDay> {
	return loadWithFreshRetry(async (init) => {
		const index = await data.index(init);
		const latest = latestDateWithFiles(index, LAYER);
		const later = index.entries
			.filter((entry): entry is NoDataEntry => entry.source_status !== 'ok')
			.filter((entry) => entry.layer === LAYER && (latest === undefined || entry.date > latest))
			.sort((a, b) => b.date.localeCompare(a.date));
		const day = latest === undefined ? null : await dayOf(data, index, latest, init);
		return { day, later };
	});
}

async function dayOf(
	data: PublishedData,
	index: PublishIndex,
	date: string,
	init: RequestInit | undefined
): Promise<DayData> {
	const entry = entryOf(index, date);
	const common = {
		date,
		neighbours: neighboursOf(index, date),
		dictionaryPath: index.data_dictionary
	};
	if (entry.source_status !== 'ok') {
		return { ...common, status: 'no-data', entry };
	}
	return { ...common, status: 'ok', entry, events: await data.events(entry, init) };
}

function entryOf(index: PublishIndex, date: string): DateEntry {
	const entry = index.entries.find((each) => each.layer === LAYER && each.date === date);
	if (entry === undefined) {
		throw new DayNotFoundError(`${date} is not a published date`);
	}
	return entry;
}

/** Return the dates INDEX lists just before and just after DATE. */
export function neighboursOf(index: PublishIndex, date: string): Neighbours {
	let previous: string | null = null;
	let next: string | null = null;
	for (const entry of index.entries) {
		if (entry.layer !== LAYER) continue;
		if (entry.date < date && (previous === null || entry.date > previous)) {
			previous = entry.date;
		}
		if (entry.date > date && (next === null || entry.date < next)) {
			next = entry.date;
		}
	}
	return { previous, next };
}
