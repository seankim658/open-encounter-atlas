<script lang="ts">
	import { resolve } from '$app/paths';
	import type { Snippet } from 'svelte';
	import ThemeToggle from './ThemeToggle.svelte';

	let { content }: { content?: Snippet } = $props();

	// Views fixed below the header, such as the full-screen replay, start where it ends.
	let height = $state(0);
	$effect(() => {
		document.documentElement.style.setProperty('--site-header-height', `${String(height)}px`);
	});
</script>

<header
	bind:offsetHeight={height}
	class="flex flex-wrap items-center justify-between gap-3 border-b border-border bg-card px-4 py-3 sm:px-8"
>
	<a
		href={resolve('/')}
		class="flex items-center gap-2.5 text-base font-semibold text-foreground no-underline"
	>
		<svg width="26" height="26" viewBox="0 0 26 26" aria-hidden="true">
			<circle cx="13" cy="13" r="11.5" fill="none" stroke="currentColor" stroke-width="1.5" />
			<path d="M5 17 C10 15 12 9 21 8" class="stroke-advisory" stroke-width="2" fill="none" />
			<path d="M6 8 C11 10 14 15 21 18" class="stroke-threat" stroke-width="2" fill="none" />
		</svg>
		Open Encounter Atlas
	</a>
	{#if content}
		<div class="flex min-w-0 flex-1 items-center gap-3">{@render content()}</div>
	{/if}
	<ThemeToggle />
</header>
