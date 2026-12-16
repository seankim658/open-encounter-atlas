/**
 * What each tile of a date page's strip of nearby dates shows, on a wide
 * screen and on a phone, which shows fewer of them.
 *
 * Where the strip leaves out the latest date with data, its last tile leads
 * there instead, so a reader far back in time can always get back. The tile
 * of the date being shown is never given up for it.
 */

import { windowStart } from './load-day';

/** How many of the strip's tiles a phone shows, around the date being shown. */
export const PHONE_SIZE = 5;

export type TileShows = 'date' | 'latest';

export interface TilePlan {
	wide: TileShows;
	/** Null where a phone hides the tile. */
	phone: TileShows | null;
}

/**
 * Plan the tiles of a strip of DATES, in date order, around SHOWN, the date being shown.
 * LATEST is the latest date with data, or null when there is none.
 */
export function tilePlans(
	dates: readonly string[],
	shown: string,
	latest: string | null
): TilePlan[] {
	const phoneStart = windowStart(dates.length, dates.indexOf(shown), PHONE_SIZE);
	const phoneEnd = Math.min(dates.length, phoneStart + PHONE_SIZE);
	const wideLast = leadsToLatest(dates, 0, dates.length, shown, latest) ? dates.length - 1 : -1;
	const phoneLast = leadsToLatest(dates, phoneStart, phoneEnd, shown, latest) ? phoneEnd - 1 : -1;
	return dates.map((_, index) => ({
		wide: index === wideLast ? 'latest' : 'date',
		phone: index < phoneStart || index >= phoneEnd ? null : index === phoneLast ? 'latest' : 'date'
	}));
}

// Whether the last tile of the window from START to END must lead to the latest date instead.
function leadsToLatest(
	dates: readonly string[],
	start: number,
	end: number,
	shown: string,
	latest: string | null
): boolean {
	if (latest === null || end <= start) return false;
	const window = dates.slice(start, end);
	return !window.includes(latest) && window.at(-1) !== shown;
}
