<script lang="ts">
	import Moon from '@lucide/svelte/icons/moon';
	import Sun from '@lucide/svelte/icons/sun';
	import { Button } from '#lib/components/ui/button/index.js';
	import { Theme } from '#lib/theme.svelte.js';

	const theme = new Theme();
</script>

<Button
	variant="ghost"
	size="icon"
	class="size-10"
	aria-label="Dark theme"
	aria-pressed={theme.current === 'dark'}
	onclick={() => {
		theme.toggle();
	}}
>
	{#if theme.current === 'dark'}
		<Moon />
	{:else}
		<Sun />
	{/if}
</Button>
