import { describe, expect, it } from 'vitest';
import type { EventRow } from '#lib/data/published-columns.js';
import { PublishedData } from '#lib/data/published-data.js';
import { EVENT_DATE, FIXTURE_BASE, fixtureFetcher } from '#lib/testing/fixtures.js';
import { dayNumbers } from './day-numbers';
import { loadDay } from './load-day';

async function fixtureEvents(): Promise<EventRow[]> {
	const day = await loadDay(new PublishedData(FIXTURE_BASE, fixtureFetcher()), EVENT_DATE);
	if (day.status !== 'ok') throw new Error(`${EVENT_DATE} must have data`);
	return day.events;
}

describe('dayNumbers', () => {
	it('counts the events, encounters and events that named a threat', async () => {
		const numbers = dayNumbers(await fixtureEvents());

		expect([numbers.events, numbers.encounters, numbers.threatNamed]).toEqual([3, 1, 2]);
	});

	it('finds the closest approach and names both aircraft by callsign', async () => {
		const closest = dayNumbers(await fixtureEvents()).closest;

		expect(closest?.summary.closest).toMatchObject({ kind: 'measured', text: '0.52 nm · 213 ft' });
		expect(closest?.aircraft.toSorted()).toEqual(['JIA5599', 'PDT5829']);
		expect(closest?.time).toMatch(/^01:5\d:\d\d$/);
	});

	it('names a threat by address when its own event is not in the list', async () => {
		const events = await fixtureEvents();
		const alone = events.filter((event) => event.callsign !== 'PDT5829');

		expect(dayNumbers(alone).closest?.aircraft).toEqual(['JIA5599', 'a8c6e8']);
	});

	it('has no closest approach when no event has one', async () => {
		const events = await fixtureEvents();
		const unmeasured = events.map((event) => ({ ...event, cpa_slant_ft: null }));

		expect(dayNumbers(unmeasured).closest).toBeNull();
	});

	it('counts nothing on a date without events', () => {
		expect(dayNumbers([])).toEqual({ events: 0, encounters: 0, threatNamed: 0, closest: null });
	});
});
