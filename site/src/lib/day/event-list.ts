/**
 * The rows of a date page's event list, with its search, filter and order.
 *
 * The two events of an encounter sit together in one item, so a reader sees
 * both aircraft's advisories side by side. An item is kept whole when any of
 * its events matches, so a search for one aircraft still shows the other.
 * The list counts events only by whether they report a threat or come from an
 * aircraft flagged as military, never by airline, operator or airframe.
 */

import type { EventRow } from '#lib/data/published-columns.js';

export const THREAT_FILTERS = ['all', 'reported', 'none'] as const;
export type ThreatFilter = (typeof THREAT_FILTERS)[number];

export const MILITARY_FILTERS = ['show', 'hide'] as const;
export type MilitaryFilter = (typeof MILITARY_FILTERS)[number];

export const EVENT_ORDERS = ['earliest', 'latest', 'closest'] as const;
export type EventOrder = (typeof EVENT_ORDERS)[number];

export interface ListOptions {
	/** Text to find in a callsign or address. */
	query: string;
	threat: ThreatFilter;
	/** An advisory text an event must have broadcast, or empty for any. */
	advisory: string;
	/** Whether to show events whose own aircraft is flagged as military. */
	military: MilitaryFilter;
	order: EventOrder;
}

export const DEFAULT_OPTIONS: ListOptions = {
	query: '',
	threat: 'all',
	advisory: '',
	military: 'show',
	order: 'earliest'
};

export type ListItem =
	| { kind: 'event'; event: EventRow }
	| { kind: 'encounter'; encounterKey: string; events: [EventRow, EventRow] };

/** Return every item of EVENTS, earliest first. */
export function allItems(events: readonly EventRow[]): ListItem[] {
	return itemsOf(events).sort(ORDERINGS.earliest);
}

/**
 * Return the items of EVENTS that OPTIONS keeps, in the order it names. MILITARY
 * holds the addresses flagged as military. An aircraft without a record counts
 * as not flagged, so nothing is hidden on a guess.
 */
export function listItems(
	events: readonly EventRow[],
	options: ListOptions,
	military: ReadonlySet<string>
): ListItem[] {
	const query = normalised(options.query);
	const kept = itemsOf(events).filter((item) =>
		eventsOf(item).some(
			(event) =>
				matchesThreat(event, options.threat) &&
				matchesAdvisory(event, options.advisory) &&
				(options.military === 'show' || !military.has(event.address)) &&
				matchesQuery(event, query)
		)
	);
	return kept.sort(ORDERINGS[options.order]);
}

/** Count EVENTS each threat filter keeps. */
export function threatCounts(events: readonly EventRow[]): Record<ThreatFilter, number> {
	const reported = events.filter((event) => matchesThreat(event, 'reported')).length;
	return { all: events.length, reported, none: events.length - reported };
}

/** Count EVENTS whose own aircraft is one of MILITARY, the addresses flagged as military. */
export function militaryCount(events: readonly EventRow[], military: ReadonlySet<string>): number {
	return events.filter((event) => military.has(event.address)).length;
}

/** Return every advisory text EVENTS broadcast, once each, in alphabetical order. */
export function advisoryChoices(events: readonly EventRow[]): string[] {
	const texts = new Set(events.flatMap((event) => event.advisories));
	return [...texts].sort((a, b) => a.localeCompare(b));
}

/** Return the events of ITEM, earliest first. */
export function eventsOf(item: ListItem): readonly EventRow[] {
	return item.kind === 'event' ? [item.event] : item.events;
}

/** Read the list options a page address's PARAMS hold, taking the default for any not valid. */
export function parseListOptions(params: Pick<URLSearchParams, 'get'>): ListOptions {
	return {
		query: params.get('q') ?? DEFAULT_OPTIONS.query,
		threat: oneOf(params.get('threat'), THREAT_FILTERS, DEFAULT_OPTIONS.threat),
		advisory: params.get('advisory') ?? DEFAULT_OPTIONS.advisory,
		military: oneOf(params.get('military'), MILITARY_FILTERS, DEFAULT_OPTIONS.military),
		order: oneOf(params.get('order'), EVENT_ORDERS, DEFAULT_OPTIONS.order)
	};
}

/** Write OPTIONS into PARAMS, leaving out each option at its default. */
export function writeListOptions(params: URLSearchParams, options: ListOptions): void {
	setOrDelete(params, 'q', options.query.trim(), DEFAULT_OPTIONS.query);
	setOrDelete(params, 'threat', options.threat, DEFAULT_OPTIONS.threat);
	setOrDelete(params, 'advisory', options.advisory, DEFAULT_OPTIONS.advisory);
	setOrDelete(params, 'military', options.military, DEFAULT_OPTIONS.military);
	setOrDelete(params, 'order', options.order, DEFAULT_OPTIONS.order);
}

function itemsOf(events: readonly EventRow[]): ListItem[] {
	const pairs = encounterPairs(events);
	const placed = new Set<string>();
	const items: ListItem[] = [];
	for (const event of events) {
		const key = event.encounter_key;
		const pair = key === null ? undefined : pairs.get(key);
		if (key === null || pair === undefined) {
			items.push({ kind: 'event', event });
		} else if (!placed.has(key)) {
			placed.add(key);
			items.push({ kind: 'encounter', encounterKey: key, events: pair });
		}
	}
	return items;
}

/** Return each encounter of EVENTS that holds exactly two events, earliest first. */
function encounterPairs(events: readonly EventRow[]): Map<string, [EventRow, EventRow]> {
	const groups = new Map<string, EventRow[]>();
	for (const event of events) {
		if (event.encounter_key !== null) {
			groups.set(event.encounter_key, [...(groups.get(event.encounter_key) ?? []), event]);
		}
	}
	const pairs = new Map<string, [EventRow, EventRow]>();
	for (const [key, group] of groups) {
		const [first, second, ...rest] = group.sort(byStart);
		if (first !== undefined && second !== undefined && rest.length === 0) {
			pairs.set(key, [first, second]);
		}
	}
	return pairs;
}

function matchesThreat(event: EventRow, filter: ThreatFilter): boolean {
	if (filter === 'all') return true;
	const reported = event.threat_addresses.length > 0;
	return filter === 'reported' ? reported : !reported;
}

// An advisory matches anywhere in the event's sequence, not only as its first.
function matchesAdvisory(event: EventRow, advisory: string): boolean {
	return advisory === '' || event.advisories.includes(advisory);
}

function matchesQuery(event: EventRow, query: string): boolean {
	if (query === '') return true;
	const names = [event.callsign, event.address, ...event.threat_addresses];
	return names.some((name) => name !== null && normalised(name).includes(query));
}

function normalised(text: string): string {
	return text.trim().toLowerCase();
}

function byStart(a: EventRow, b: EventRow): number {
	return a.start_utc - b.start_utc || a.event_key.localeCompare(b.event_key);
}

function startOf(item: ListItem): EventRow {
	return item.kind === 'event' ? item.event : item.events[0];
}

/** The smallest published slant distance of ITEM's events, or null when none has one. */
function closestSlantOf(item: ListItem): number | null {
	const slants = eventsOf(item)
		.map((event) => event.cpa_slant_ft)
		.filter((slant) => slant !== null);
	return slants.length === 0 ? null : Math.min(...slants);
}

const ORDERINGS: Record<EventOrder, (a: ListItem, b: ListItem) => number> = {
	earliest: (a, b) => byStart(startOf(a), startOf(b)),
	latest: (a, b) => byStart(startOf(b), startOf(a)),
	closest: (a, b) => {
		const slantA = closestSlantOf(a);
		const slantB = closestSlantOf(b);
		if (slantA !== slantB) {
			if (slantA === null) return 1;
			if (slantB === null) return -1;
			return slantA - slantB;
		}
		return byStart(startOf(a), startOf(b));
	}
};

function oneOf<T extends string>(value: string | null, allowed: readonly T[], fallback: T): T {
	return allowed.find((each) => each === value) ?? fallback;
}

function setOrDelete(params: URLSearchParams, name: string, value: string, fallback: string): void {
	if (value === fallback) {
		params.delete(name);
	} else {
		params.set(name, value);
	}
}
