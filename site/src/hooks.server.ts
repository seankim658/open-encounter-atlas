import type { Handle } from '@sveltejs/kit/hooks';

/**
 * The fonts the header and the page heading are set in. Every page draws
 * both, so a preload never goes to waste.
 */
const FIRST_DRAW_FONTS: ReadonlySet<string> = new Set([
	'ibm-plex-sans-latin-wght-normal.woff2',
	'source-serif-4-latin-wght-normal.woff2'
]);

/**
 * Ask for the first fonts in the page's own HTML. Otherwise a browser finds
 * them only once the header is drawn, so the header shows in a fallback font
 * first and moves when the real one arrives. The site has no server, so this
 * runs only while the build writes that HTML, and in the dev server.
 */
export const handle: Handle = ({ event, resolve }) =>
	resolve(event, {
		preload: (file) => {
			if (file.type === 'font') return FIRST_DRAW_FONTS.has(fileName(file.filename));
			// Scripts and styles keep SvelteKit's default.
			return file.type === 'js' || file.type === 'css';
		}
	});

function fileName(path: string): string {
	return path.slice(path.lastIndexOf('/') + 1);
}
