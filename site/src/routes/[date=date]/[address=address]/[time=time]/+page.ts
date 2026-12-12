import { error } from '@sveltejs/kit';
import { PUBLIC_DATA_URL } from '$app/env/public';
import { PublishedDataError } from '#lib/data/errors.js';
import { PublishedData } from '#lib/data/published-data.js';
import { loadReplay, ReplayNotFoundError } from '#lib/replay/load-replay.js';
import { eventKeyOf } from '#lib/routes/event-address.js';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ params, fetch }) => {
	const eventKey = eventKeyOf(params.date, params.address, params.time);
	try {
		const base = new URL(PUBLIC_DATA_URL);
		const replay = await loadReplay(new PublishedData(base, fetch), params.date, eventKey);
		return { replay, base, date: params.date, eventKey };
	} catch (cause) {
		if (cause instanceof ReplayNotFoundError) {
			error(404, cause.message);
		}
		if (cause instanceof PublishedDataError) {
			error(503, `The published files cannot be read: ${cause.message}`);
		}
		throw cause;
	}
};
