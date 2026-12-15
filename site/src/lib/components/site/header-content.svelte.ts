import { getContext, setContext, type Snippet } from 'svelte';

const KEY = Symbol('header content');

/** What a page shows in the site header, between the site's name and the theme button. */
export class HeaderContent {
	content: Snippet | undefined = $state();
}

/** Give the pages below the calling layout a place in the site header. */
export function provideHeaderContent(): HeaderContent {
	const header = new HeaderContent();
	setContext(KEY, header);
	return header;
}

/** Show what CONTENT returns in the site header while the calling component is mounted. */
export function showInHeader(content: () => Snippet | undefined): void {
	const header = getContext<HeaderContent | undefined>(KEY);
	$effect(() => {
		if (header === undefined) return;
		header.content = content();
		return () => {
			header.content = undefined;
		};
	});
}
