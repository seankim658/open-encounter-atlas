/**
 * The few figures a date page shows about its date as a whole.
 *
 * Each one is counted from the published events, so a reader can check it
 * against the events file. None ranks airlines, operators or airframes.
 */

import type { EventRow } from '#lib/data/published-columns.js';
import { utcClock } from '#lib/format.js';
import { partnerOf } from '#lib/replay/event-view.js';
import { eventSummary, type EventSummary } from './event-summary';

export interface ClosestOfDay {
	/** The event whose closest approach is the date's smallest. */
	summary: EventSummary;
	/** The two aircraft, by callsign where it is known and by address where not. */
	aircraft: [string, string];
	/** The time of the closest approach, UTC. */
	time: string;
}

export interface DayNumbers {
	events: number;
	encounters: number;
	threatNamed: number;
	/** The smallest closest approach of the date, or null when no event has one. */
	closest: ClosestOfDay | null;
}

/** Count the figures of a date with EVENTS. */
export function dayNumbers(events: readonly EventRow[]): DayNumbers {
	const encounters = new Set(
		events.map((event) => event.encounter_key).filter((key) => key !== null)
	);
	return {
		events: events.length,
		encounters: encounters.size,
		threatNamed: events.filter((event) => event.threat_addresses.length > 0).length,
		closest: closestOfDay(events)
	};
}

interface Measured {
	event: EventRow;
	slant: number;
	time: number;
	threat: string;
}

// The smallest slant distance decides, as the list's closest-first order does.
function closestOfDay(events: readonly EventRow[]): ClosestOfDay | null {
	let closest: Measured | null = null;
	for (const event of events) {
		const measured = measuredOf(event);
		if (measured !== null && (closest === null || measured.slant < closest.slant)) {
			closest = measured;
		}
	}
	if (closest === null) return null;
	return {
		summary: eventSummary(closest.event, events),
		aircraft: [nameOf(closest.event), threatNameOf(closest, events)],
		time: utcClock(closest.time)
	};
}

function measuredOf(event: EventRow): Measured | null {
	const { cpa_slant_ft: slant, cpa_utc: time, cpa_threat_address: threat } = event;
	if (slant === null || time === null || threat === null) return null;
	return { event, slant, time, threat };
}

function nameOf(event: EventRow): string {
	return event.callsign ?? event.address;
}

// The threat's callsign is known only when its own event is in the same encounter.
function threatNameOf(closest: Measured, events: readonly EventRow[]): string {
	const partner = partnerOf(closest.event, events);
	return partner !== null && partner.address === closest.threat ? nameOf(partner) : closest.threat;
}
