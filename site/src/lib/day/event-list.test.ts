import { describe, expect, it } from 'vitest';
import { readParquetRows } from '#lib/data/parquet-rows.js';
import { EVENT_COLUMNS, type EventRow } from '#lib/data/published-columns.js';
import { readFixture } from '#lib/testing/fixtures.js';
import {
	DEFAULT_OPTIONS,
	eventsOf,
	listItems,
	militaryCount,
	advisoryChoices,
	parseListOptions,
	threatCounts,
	writeListOptions,
	type ListItem,
	type ListOptions
} from './event-list';

const EVENTS_PATH = 'ra/events/2026-11-29.parquet';
const events = await readParquetRows((await readFixture(EVENTS_PATH)).buffer, EVENT_COLUMNS, {
	path: EVENTS_PATH
});

function eventOf(address: string): EventRow {
	const event = events.find((each) => each.address === address);
	if (event === undefined) throw new Error(`the fixture has no event of ${address}`);
	return event;
}

const JIA = eventOf('a71aa5');
const PDT = eventOf('a8c6e8');
const UNPAIRED = eventOf('a2c205');

function keysOf(items: ListItem[]): string[][] {
	return items.map((item) => eventsOf(item).map((event) => event.event_key));
}

function list(
	rows: readonly EventRow[],
	options: Partial<ListOptions> = {},
	military: ReadonlySet<string> = new Set()
): string[][] {
	return keysOf(listItems(rows, { ...DEFAULT_OPTIONS, ...options }, military));
}

describe('listItems', () => {
	it('puts the two events of an encounter in one item, earliest first', () => {
		expect(list([UNPAIRED, PDT, JIA])).toEqual([
			[JIA.event_key, PDT.event_key],
			[UNPAIRED.event_key]
		]);
	});

	it('lists an event alone when its encounter has no partner in the file', () => {
		expect(list([PDT])).toEqual([[PDT.event_key]]);
	});

	it('orders items latest first', () => {
		expect(list(events, { order: 'latest' })).toEqual([
			[UNPAIRED.event_key],
			[JIA.event_key, PDT.event_key]
		]);
	});

	it('orders items by closest approach, putting those without one last', () => {
		const later = { ...JIA, event_key: 'later', encounter_key: null, start_utc: JIA.start_utc + 1 };
		const nearer = { ...later, event_key: 'nearer', cpa_slant_ft: (JIA.cpa_slant_ft ?? 0) - 1 };

		expect(list([UNPAIRED, later, JIA, PDT, nearer], { order: 'closest' })).toEqual([
			['nearer'],
			[JIA.event_key, PDT.event_key],
			['later'],
			[UNPAIRED.event_key]
		]);
	});

	it('keeps only events that report a threat, or only those that do not', () => {
		expect(list(events, { threat: 'reported' })).toEqual([[JIA.event_key, PDT.event_key]]);
		expect(list(events, { threat: 'none' })).toEqual([[UNPAIRED.event_key]]);
	});

	it('keeps an item when one of its events broadcast the advisory, at any point', () => {
		expect(list(events, { advisory: 'Level Off' })).toEqual([[UNPAIRED.event_key]]);
		expect(list(events, { advisory: 'Descend' })).toEqual([[JIA.event_key, PDT.event_key]]);
		expect(list(events, { advisory: 'Clear of Conflict' })).toHaveLength(2);
	});

	it('shows events from military aircraft unless told to hide them', () => {
		const military = new Set([UNPAIRED.address]);

		expect(list(events, {}, military)).toHaveLength(2);
		expect(list(events, { military: 'hide' }, military)).toEqual([[JIA.event_key, PDT.event_key]]);
	});

	it('hides an encounter only when both of its aircraft are military', () => {
		const one = new Set([JIA.address]);
		const both = new Set([JIA.address, PDT.address]);

		expect(list([JIA, PDT], { military: 'hide' }, one)).toEqual([[JIA.event_key, PDT.event_key]]);
		expect(list([JIA, PDT], { military: 'hide' }, both)).toEqual([]);
	});

	it('keeps an event that names a military aircraft as its threat', () => {
		expect(list([JIA], { military: 'hide' }, new Set(JIA.threat_addresses))).toEqual([
			[JIA.event_key]
		]);
	});

	it('finds a callsign without regard to case or spaces around it', () => {
		expect(list(events, { query: '  jia5599 ' })).toEqual([[JIA.event_key, PDT.event_key]]);
	});

	it('finds an aircraft by its address, as advisory aircraft or as threat', () => {
		const namingPdt = { ...UNPAIRED, threat_addresses: ['a8c6e8'] };

		expect(list([JIA, PDT, namingPdt], { query: 'A8C6' })).toEqual([
			[JIA.event_key, PDT.event_key],
			[UNPAIRED.event_key]
		]);
	});

	it('finds nothing when no event matches', () => {
		expect(list(events, { query: 'nothing' })).toEqual([]);
	});
});

describe('threatCounts', () => {
	it('counts events, not items, by whether they report a threat', () => {
		expect(threatCounts(events)).toEqual({ all: 3, reported: 2, none: 1 });
	});
});

describe('militaryCount', () => {
	it('counts events by their own aircraft, not by their threat', () => {
		expect(militaryCount(events, new Set([JIA.address]))).toBe(1);
		expect(militaryCount(events, new Set())).toBe(0);
	});
});

describe('advisoryChoices', () => {
	it('lists each advisory text once, in alphabetical order', () => {
		expect(advisoryChoices(events)).toEqual(
			[...new Set(events.flatMap((event) => event.advisories))].sort((a, b) => a.localeCompare(b))
		);
		expect(advisoryChoices(events)).toContain('Level Off');
	});
});

describe('list options in a page address', () => {
	it('reads the options a query string names', () => {
		const params = new URLSearchParams(
			'q=JIA&threat=none&advisory=Level+Off&military=hide&order=closest'
		);

		expect(parseListOptions(params)).toEqual({
			query: 'JIA',
			threat: 'none',
			advisory: 'Level Off',
			military: 'hide',
			order: 'closest'
		});
	});

	it('takes the default for an option it does not know', () => {
		const params = new URLSearchParams('threat=some&military=maybe&order=random');

		expect(parseListOptions(params)).toEqual(DEFAULT_OPTIONS);
	});

	it('writes only options away from their defaults, keeping other parameters', () => {
		const params = new URLSearchParams('threat=none&other=kept');

		writeListOptions(params, {
			query: ' a71aa5 ',
			threat: 'all',
			advisory: 'Climb',
			military: 'hide',
			order: 'latest'
		});

		expect(params.toString()).toBe('other=kept&q=a71aa5&advisory=Climb&military=hide&order=latest');
	});
});
