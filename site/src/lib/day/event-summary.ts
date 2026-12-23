/**
 * What a date page's list says about each event, from its published row.
 *
 * Every value is the published one in the form the replay page shows it, so
 * a reader sees the same closest approach in the list and in the replay.
 */

import type { EventRow } from '#lib/data/published-columns.js';
import { decimal, position, utcClock, wholeNumber } from '#lib/format.js';
import { partnerOf } from '#lib/replay/event-view.js';
import { eventParams, type EventParams } from '#lib/routes/event-address.js';

export interface ThreatSummary {
	address: string;
	/** The threat's callsign, from its own event, when it is the event's partner. */
	callsign: string | null;
	/** Whether the threat's own advisory is in the same encounter. */
	alsoAdvised: boolean;
}

export type ClosestSummary =
	| { kind: 'measured'; text: string; horizontal: string; vertical: string; atDataEdge: boolean }
	| { kind: 'not-computed'; reason: string };

export interface EventSummary {
	event: EventRow;
	time: string;
	threats: ThreatSummary[];
	closest: ClosestSummary;
	position: string;
	altitude: string | null;
	replay: EventParams;
}

/** Summarise EVENT, finding its partner among its date's EVENTS. */
export function eventSummary(event: EventRow, events: readonly EventRow[]): EventSummary {
	const partner = partnerOf(event, events);
	return {
		event,
		time: utcClock(event.start_utc),
		threats: event.threat_addresses.map((address) => ({
			address,
			callsign: partner?.address === address ? partner.callsign : null,
			alsoAdvised: partner?.address === address
		})),
		closest: closestOf(event),
		position: position(event.lat, event.lon),
		altitude: event.altitude_ft === null ? null : `${wholeNumber(event.altitude_ft)} ft`,
		replay: eventParams(event.event_key)
	};
}

/** Say how the two events of an encounter named each other. */
export function encounterNote([first, second]: readonly [EventRow, EventRow]): string {
	const firstNamed = first.threat_addresses.includes(second.address);
	const secondNamed = second.threat_addresses.includes(first.address);
	return firstNamed && secondNamed
		? 'each aircraft named the other as its threat'
		: 'one aircraft named the other as its threat';
}

/**
 * Return the closest approach of the two aircraft of an encounter to each other. An event's own
 * closest approach can be to another threat it named, so only one to the partner counts. When
 * both events give one, the smaller slant distance is taken.
 */
export function encounterClosest([first, second]: readonly [EventRow, EventRow]): ClosestSummary {
	const [nearest] = [
		{ event: first, partner: second.address },
		{ event: second, partner: first.address }
	]
		.filter(({ event, partner }) => event.cpa_threat_address === partner)
		.map(({ event }) => event)
		.sort((a, b) => (a.cpa_slant_ft ?? Infinity) - (b.cpa_slant_ft ?? Infinity));
	return nearest === undefined
		? { kind: 'not-computed', reason: 'not computed, the tracks do not support it' }
		: closestOf(nearest);
}

function closestOf(event: EventRow): ClosestSummary {
	if (event.cpa_horizontal_nm !== null && event.cpa_vertical_ft !== null) {
		const horizontal = `${decimal(event.cpa_horizontal_nm, 2)} nm`;
		const vertical = `${wholeNumber(event.cpa_vertical_ft)} ft`;
		return {
			kind: 'measured',
			text: `${horizontal} · ${vertical}`,
			horizontal,
			vertical,
			atDataEdge: event.cpa_at_data_edge === true
		};
	}
	if (event.threat_addresses.length === 0) {
		return { kind: 'not-computed', reason: 'not computed, no threat reported' };
	}
	return { kind: 'not-computed', reason: 'not computed, the tracks do not support it' };
}
