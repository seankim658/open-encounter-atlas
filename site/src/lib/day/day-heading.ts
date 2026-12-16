/**
 * A date page's heading, which says what is true of the date: it has events,
 * it was read in full and has none, or it has no data at all.
 */

import { longDate } from '#lib/format.js';
import type { DayData } from './load-day';

/** Return the heading of DAY's page. */
export function dayHeading(day: DayData): string {
	const date = longDate(day.date);
	if (day.status === 'no-data') return `No data for ${date}`;
	if (day.events.length === 0) return `No advisories on ${date}`;
	return `Resolution advisories on ${date}`;
}
