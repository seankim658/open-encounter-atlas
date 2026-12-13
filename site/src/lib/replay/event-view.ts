/**
 * What a replay page says about one advisory event, from the published rows.
 *
 * Every aircraft clipped for the event takes a part: the advisory aircraft,
 * a threat its messages reported, or nearby traffic clipped because the
 * event named no threat. Nearby traffic is never called a threat, since the
 * data cannot tell which aircraft the advisory was about.
 */

import type { ClipRow, EventRow, MessageRow } from '#lib/data/published-columns.js';
import { utcClock } from '#lib/format.js';

export type Role = 'advisory' | 'threat' | 'nearby';

export interface Aircraft {
	address: string;
	role: Role;
	callsign: string | null;
	aircraftType: string | null;
	/** Whether the event's clips hold any of this aircraft's points. */
	clipped: boolean;
}

export interface EventView {
	event: EventRow;
	/** The other event of the event's encounter, when it has one. */
	partner: EventRow | null;
	/** The advisory aircraft first, then each threat, then nearby traffic. */
	aircraft: Aircraft[];
	/** Each change of advisory of the event and its partner, in time order. */
	advisories: MessageRow[];
}

/** Build the view of EVENT from its date's EVENTS and MESSAGES and its own CLIPS. */
export function eventView(
	event: EventRow,
	day: { events: readonly EventRow[]; messages: readonly MessageRow[] },
	clips: readonly ClipRow[]
): EventView {
	const partner = partnerOf(event, day.events);
	const clipped = new Set(clips.map((clip) => clip.address));
	const aircraft: Aircraft[] = [
		{
			address: event.address,
			role: 'advisory',
			callsign: event.callsign,
			aircraftType: event.aircraft_type,
			clipped: clipped.has(event.address)
		},
		...event.threat_addresses.map((address) => ({
			address,
			role: 'threat' as const,
			callsign: partner?.address === address ? partner.callsign : null,
			aircraftType: partner?.address === address ? partner.aircraft_type : null,
			clipped: clipped.has(address)
		})),
		...[...clipped]
			.filter((address) => address !== event.address && !event.threat_addresses.includes(address))
			.sort()
			.map((address) => ({
				address,
				role: 'nearby' as const,
				callsign: null,
				aircraftType: null,
				clipped: true
			}))
	];
	const keys = new Set([event.event_key, partner?.event_key]);
	const messages = day.messages.filter((message) => keys.has(message.event_key));
	return { event, partner, aircraft, advisories: advisoryChanges(messages) };
}

/** Return the other event sharing EVENT's encounter key, or null. */
export function partnerOf(event: EventRow, events: readonly EventRow[]): EventRow | null {
	if (event.encounter_key === null) {
		return null;
	}
	return (
		events.find(
			(other) => other.encounter_key === event.encounter_key && other.event_key !== event.event_key
		) ?? null
	);
}

/**
 * Keep each event's first message and every message whose advisory differs
 * from that event's message before it, in time order.
 */
export function advisoryChanges(messages: readonly MessageRow[]): MessageRow[] {
	const last = new Map<string, string>();
	const kept: MessageRow[] = [];
	for (const message of [...messages].sort((a, b) => a.time_utc - b.time_utc)) {
		if (last.get(message.event_key) !== message.advisory) {
			kept.push(message);
		}
		last.set(message.event_key, message.advisory);
	}
	return kept;
}

/** Name an aircraft by its callsign, or by its address when it broadcast none. */
export function nameOf(aircraft: Pick<Aircraft, 'callsign' | 'address'>): string {
	return aircraft.callsign ?? aircraft.address;
}

/** The headline: who broadcast which advisory, and when. */
export function headline(view: EventView): string {
	const own = view.aircraft[0];
	const first = view.event.advisories[0] ?? 'an advisory';
	return `${own ? nameOf(own) : view.event.address} broadcast “${first}” at ${utcClock(view.event.start_utc)} UTC`;
}
