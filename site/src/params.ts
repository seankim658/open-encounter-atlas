// SvelteKit loads this file with Node's own loader, so its imports name real .ts files.
import { defineParams } from '@sveltejs/kit/params';
import { isAddressParam, isDateParam, isTimeParam } from '#lib/routes/event-address.ts';

// Each matcher returns the segment when it is well formed, so any other path
// falls through to the not-found page.
export const params = defineParams({
	date: (param) => (isDateParam(param) ? param : undefined),
	address: (param) => (isAddressParam(param) ? param : undefined),
	time: (param) => (isTimeParam(param) ? param : undefined)
});
