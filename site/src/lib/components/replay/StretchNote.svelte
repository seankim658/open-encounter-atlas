<script lang="ts">
	import type { Attachment } from 'svelte/attachments';
	import { MediaQuery } from 'svelte/reactivity';
	import { slide } from 'svelte/transition';
	import { HEIGHT_STRETCH } from '#lib/replay/scene-3d.js';

	let {
		loading,
		cover
	}: {
		/** Whether the 3D view is still loading, so nothing is stretched yet. */
		loading: boolean;
		/** Keeps the map's labels clear of the note. */
		cover: Attachment<HTMLElement>;
	} = $props();

	const touch = new MediaQuery('pointer: coarse');
	const reducedMotion = new MediaQuery('prefers-reduced-motion: reduce');
	const duration = $derived(reducedMotion.current ? 0 : 200);
</script>

<!-- Every 3D view says how far it stretches heights, so no one reads a climb as steeper than it
	was. -->
<div
	{@attach cover}
	transition:slide={{ duration }}
	class="pointer-events-auto max-w-[300px] rounded-md border border-border bg-card/95 px-2.5 py-1.5 text-xs leading-[1.45] text-foreground/80 shadow-sm"
	role="status"
>
	{#if loading}
		<p class="m-0">Loading the 3D view…</p>
	{:else}
		<p class="m-0 text-[13px] font-semibold text-foreground">Heights stretched {HEIGHT_STRETCH}×</p>
		<p class="m-0">
			The ground is drawn at sea level. Ground distances are true. {touch.current
				? 'Two fingers tilt and turn.'
				: 'Right-drag or Ctrl-drag to tilt and turn.'}
		</p>
	{/if}
</div>
