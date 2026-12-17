<script lang="ts">
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import type { Snippet } from 'svelte';
	import ThemeToggle from './ThemeToggle.svelte';

	let { content }: { content?: Snippet } = $props();

	const links = [
		{ href: resolve('/downloads'), label: 'Downloads' },
		{ href: resolve('/about'), label: 'About' }
	];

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
		aria-label="Open Encounter Atlas, home"
		class="flex items-center gap-2.5 text-base font-semibold text-foreground no-underline"
	>
		<svg width="26" height="26" viewBox="0 0 26 26" aria-hidden="true">
			<circle cx="13" cy="13" r="11.5" fill="none" stroke="currentColor" stroke-width="1.5" />
			<path d="M5 17 C10 15 12 9 21 8" class="stroke-advisory" stroke-width="2" fill="none" />
			<path d="M6 8 C11 10 14 15 21 18" class="stroke-threat" stroke-width="2" fill="none" />
		</svg>
		<!-- A phone shows the short name, so both links fit beside it. -->
		<span class="sm:hidden">Atlas</span>
		<span class="max-sm:hidden">Open Encounter Atlas</span>
	</a>
	{#if content}
		<div class="flex min-w-0 flex-1 items-center gap-3">{@render content()}</div>
	{/if}
	<div class="flex items-center gap-0.5">
		<!-- A page's own header content, such as a full-screen replay's, needs the room on a phone. -->
		<nav aria-label="Site" class={['flex gap-0.5', content && 'max-md:hidden']}>
			{#each links as link (link.href)}
				{@const current = page.url.pathname === link.href}
				<a
					href={link.href}
					aria-current={current ? 'page' : undefined}
					class={[
						'px-3 py-2.5 text-sm text-foreground no-underline hover:text-primary sm:text-[15px]',
						current && 'font-semibold shadow-[inset_0_-2px_0_var(--primary)]'
					]}
				>
					{link.label}
				</a>
			{/each}
		</nav>
		<ThemeToggle />
	</div>
</header>
