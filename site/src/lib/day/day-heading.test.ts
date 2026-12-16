import { describe, expect, it } from 'vitest';
import { PublishedData } from '#lib/data/published-data.js';
import {
	EVENT_DATE,
	FAILED_DATE,
	FIXTURE_BASE,
	fixtureFetcher,
	QUIET_DATE
} from '#lib/testing/fixtures.js';
import { dayHeading } from './day-heading';
import { loadDay } from './load-day';

const data = new PublishedData(FIXTURE_BASE, fixtureFetcher());

describe('dayHeading', () => {
	it('names the advisories of a date with events', async () => {
		expect(dayHeading(await loadDay(data, EVENT_DATE))).toBe(
			'Resolution advisories on 29 November 2026'
		);
	});

	it('says a date read in full had no advisories', async () => {
		expect(dayHeading(await loadDay(data, QUIET_DATE))).toBe('No advisories on 28 November 2026');
	});

	it('says a date without source data has no data', async () => {
		expect(dayHeading(await loadDay(data, FAILED_DATE))).toBe('No data for 27 November 2026');
	});
});
