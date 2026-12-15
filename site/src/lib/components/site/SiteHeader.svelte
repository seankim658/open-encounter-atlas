<script lang="ts">
	import { resolve } from '$app/paths';
	import ThemeToggle from './ThemeToggle.svelte';
</script>

<header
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
	<ThemeToggle />
</header>
