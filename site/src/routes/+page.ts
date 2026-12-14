import { error } from '@sveltejs/kit';
import { PUBLIC_DATA_URL } from '$app/env/public';
import { PublishedDataError } from '#lib/data/errors.js';
import { PublishedData } from '#lib/data/published-data.js';
import { loadLatestDay } from '#lib/day/load-day.js';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch }) => {
	try {
		const base = new URL(PUBLIC_DATA_URL);
		const latest = await loadLatestDay(new PublishedData(base, fetch));
		return { latest, base };
	} catch (cause) {
		if (cause instanceof PublishedDataError) {
			error(503, `The published files cannot be read: ${cause.message}`);
		}
		throw cause;
	}
};
