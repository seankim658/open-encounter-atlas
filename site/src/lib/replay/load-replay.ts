/**
 * Load everything a replay page shows for one event.
 *
 * The date's events, messages and aircraft records and the event's clip points
 * are fetched together once the index names the date's files, then the
 * detection config the event names. A date without
 * source data is reported as such, never as a date without the event, so a
 * gap in the archive is never mistaken for a quiet day.
 */

import type { DetectionConfig } from '#lib/data/detection-config.js';
import type { AircraftRow, ClipRow } from '#lib/data/published-columns.js';
import { loadWithFreshRetry, type PublishedData } from '#lib/data/published-data.js';
import type { NoDataEntry, OkEntry } from '#lib/data/publish-index.js';
import { eventView, type EventView } from './event-view';

/** The index lists no such date, or the date has no such event. */
export class ReplayNotFoundError extends Error {
	override name = 'ReplayNotFoundError';
}

export type ReplayData =
	| { status: 'no-data'; entry: NoDataEntry; dictionaryPath: string }
	| {
			status: 'ok';
			entry: OkEntry;
			dictionaryPath: string;
			view: EventView;
			clips: ClipRow[];
			aircraft: AircraftRow[];
			config: DetectionConfig;
	  };

/** Load the replay of the event EVENT_KEY, of DATE, from DATA. */
export async function loadReplay(
	data: PublishedData,
	date: string,
	eventKey: string
): Promise<ReplayData> {
	return loadWithFreshRetry(async (init) => {
		const index = await data.index(init);
		const entry = index.entries.find((each) => each.date === date && each.layer === 'ra');
		if (entry === undefined) {
			throw new ReplayNotFoundError(`no advisory events are published for ${date}`);
		}
		const dictionaryPath = index.data_dictionary;
		if (entry.source_status !== 'ok') {
			return { status: 'no-data', entry, dictionaryPath };
		}
		const [events, messages, aircraft, clips] = await Promise.all([
			data.events(entry, init),
			data.messages(entry, init),
			data.aircraft(entry, init),
			data.clips(entry, eventKey, init)
		]);
		const event = events.find((each) => each.event_key === eventKey);
		if (event === undefined) {
			throw new ReplayNotFoundError(`${date} has no advisory event ${eventKey}`);
		}
		// The settings the advisory stage measured the event with, such as its gap limit.
		const config = await data.config(event.config_sha256, init);
		const view = eventView(event, { events, messages }, clips);
		return { status: 'ok', entry, dictionaryPath, config, clips, aircraft, view };
	});
}
