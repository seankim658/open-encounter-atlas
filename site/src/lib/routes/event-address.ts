/**
 * The address of each event's replay page, built from its event key.
 *
 * An event key is the date, the advisory aircraft's address and the time of
 * its first message, as 2026-11-29:a71aa5:01:58:34.2. Its replay page is at
 * /2026-11-29/a71aa5/01:58:34.2, one path segment per part, so the address
 * stays stable for as long as the key does and reads back to it exactly.
 * Pages build these addresses with SvelteKit's resolve(), from eventParams.
 */

const DATE = /^\d{4}-\d{2}-\d{2}$/;
// readsb marks a TIS-B track's address with a leading tilde.
const ADDRESS = /^~?[0-9a-f]{6}$/;
const TIME = /^\d{2}:\d{2}:\d{2}(\.\d+)?$/;
const EVENT_KEY = /^(\d{4}-\d{2}-\d{2}):(~?[0-9a-f]{6}):(\d{2}:\d{2}:\d{2}(?:\.\d+)?)$/;

export function isDateParam(value: string): boolean {
	if (!DATE.test(value)) {
		return false;
	}
	const parsed = new Date(`${value}T00:00:00Z`);
	return !Number.isNaN(parsed.getTime()) && parsed.toISOString().startsWith(value);
}

export function isAddressParam(value: string): boolean {
	return ADDRESS.test(value);
}

export function isTimeParam(value: string): boolean {
	return TIME.test(value);
}

/** Return the event key a replay page's DATE, ADDRESS and TIME segments name. */
export function eventKeyOf(date: string, address: string, time: string): string {
	return `${date}:${address}:${time}`;
}

/** The route parameters of an event's replay page. */
export interface EventParams {
	date: string;
	address: string;
	time: string;
}

/** Return the replay page parameters of EVENT_KEY, the reverse of eventKeyOf. */
export function eventParams(eventKey: string): EventParams {
	const match = EVENT_KEY.exec(eventKey);
	if (match === null) {
		throw new RangeError(
			`an event key must be DATE:ADDRESS:TIME, as 2026-11-29:a71aa5:01:58:34.2, got ${eventKey}`
		);
	}
	const [, date = '', address = '', time = ''] = match;
	return { date, address, time };
}
