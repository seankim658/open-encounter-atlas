// See https://svelte.dev/docs/kit/types#app.d.ts
// for information about these interfaces
declare global {
	namespace App {
		// interface Error {}
		// interface Locals {}
		// interface PageData {}
		interface PageState {
			/** The replay's full-screen view was opened from its page, so going back closes it. */
			fullScreenFromPage?: boolean;
		}
		// interface Platform {}
	}
}

export {};
