import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import type { RequestEvent } from '@sveltejs/kit';
import type { ResolveOptions } from '@sveltejs/kit/hooks';
import { describe, expect, it } from 'vitest';
import { handle } from './hooks.server.js';

type Preload = NonNullable<ResolveOptions['preload']>;

const FONT_STYLESHEETS = [
	'@fontsource-variable/ibm-plex-sans/index.css',
	'@fontsource-variable/source-serif-4/index.css',
	'@fontsource/ibm-plex-mono/400.css'
];

/** The font files the installed packages' stylesheets name, so a renamed file fails the test. */
function installedFonts(): string[] {
	const require = createRequire(import.meta.url);
	return FONT_STYLESHEETS.flatMap((stylesheet) => {
		const css = readFileSync(require.resolve(stylesheet), 'utf8');
		return [...css.matchAll(/files\/([\w-]+\.woff2?)/g)].map((match) => match[1] ?? '');
	});
}

async function preloadFilter(): Promise<Preload> {
	let filter: Preload | undefined;
	await handle({
		event: {} as RequestEvent,
		resolve: (_event, options) => {
			filter = options?.preload;
			return Promise.resolve(new Response());
		}
	});
	if (filter === undefined) throw new Error('the hook must pass a preload filter');
	return filter;
}

describe('handle', () => {
	it('preloads only the fonts of the header and page heading', async () => {
		const preload = await preloadFilter();
		const preloaded = installedFonts().filter((name) =>
			preload({ type: 'font', path: `/_app/${name}`, filename: `node_modules/files/${name}` })
		);
		expect(preloaded).toEqual([
			'ibm-plex-sans-latin-wght-normal.woff2',
			'source-serif-4-latin-wght-normal.woff2'
		]);
	});

	it('still preloads scripts and styles, and no other files', async () => {
		const preload = await preloadFilter();
		expect(preload({ type: 'js', path: '/_app/start.js' })).toBe(true);
		expect(preload({ type: 'css', path: '/_app/layout.css' })).toBe(true);
		expect(preload({ type: 'asset', path: '/_app/picture.png' })).toBe(false);
	});
});
