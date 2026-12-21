<script lang="ts">
	import Info from '@lucide/svelte/icons/info';
	import type { Attachment } from 'svelte/attachments';
	import { MediaQuery } from 'svelte/reactivity';
	import { slide } from 'svelte/transition';
	import { HEIGHT_STRETCH } from '#lib/replay/scene-3d.js';

	let {
		loading,
		foldable,
		open = $bindable(true),
		cover
	}: {
		/** Whether the 3D view is still loading, so nothing is stretched yet. */
		loading: boolean;
		/** Fold the note into a button that keeps the stretch, as a phone does once the map is used. */
		foldable: boolean;
		open?: boolean;
		/** Keeps the map's labels clear of the note. */
		cover: Attachment<HTMLElement>;
	} = $props();

	const id = $props.id();
	const touch = new MediaQuery('pointer: coarse');
	const reducedMotion = new MediaQuery('prefers-reduced-motion: reduce');
	const duration = $derived(reducedMotion.current ? 0 : 200);
	const stretch = `${String(HEIGHT_STRETCH)}×`;
	const title = `Heights stretched ${stretch}`;
	// The words' own width, so they slide to exactly that and the figure after them never jumps.
	let wordsWidth = $state(0);
</script>

{#snippet details()}
	<p class="m-0">
		The ground is drawn at sea level. Ground distances are true. {touch.current
			? 'Two fingers tilt and turn.'
			: 'Right-drag or Ctrl-drag to tilt and turn.'}
	</p>
{/snippet}

<!-- Every 3D view says how far it stretches heights, so no one reads a climb as steeper than it
	was. Folded, the button still shows the stretch. -->
<div
	{@attach cover}
	transition:slide={{ duration }}
	class={[
		'pointer-events-auto max-w-[300px] border border-border bg-card/95 text-xs leading-[1.45] text-foreground/80 shadow-sm',
		foldable && !loading
			? 'flex flex-col items-start rounded-xl py-0.5 pr-2 pl-0.5'
			: 'rounded-md px-2.5 py-1.5'
	]}
>
	{#if loading}
		<p class="m-0" role="status">Loading the 3D view…</p>
	{:else if foldable}
		<button
			type="button"
			class="flex min-h-6 items-center text-[13px] font-semibold whitespace-nowrap text-foreground outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
			aria-label={title}
			aria-expanded={open}
			aria-controls={id}
			onclick={() => {
				open = !open;
			}}
		>
			<span class="grid size-6 shrink-0 place-items-center"><Info class="size-4" /></span>
			<!-- As the credits do, the words slide out beside the figure. -->
			<span
				class="overflow-hidden motion-safe:transition-[width] motion-safe:duration-200 motion-safe:ease-out"
				style:width={open ? (wordsWidth > 0 ? `${String(wordsWidth)}px` : 'auto') : '0px'}
			>
				<span class="inline-block" bind:offsetWidth={wordsWidth}>Heights stretched&nbsp;</span>
			</span>
			{stretch}
		</button>
		<div
			class={[
				'grid motion-safe:transition-[grid-template-rows,width] motion-safe:duration-200 motion-safe:ease-out',
				open ? 'w-60 grid-rows-[1fr]' : 'w-0 grid-rows-[0fr]'
			]}
		>
			<div
				{id}
				class={[
					'min-h-0 min-w-0 overflow-hidden motion-safe:transition-[visibility] motion-safe:duration-200',
					!open && 'invisible'
				]}
			>
				<div class="w-60 pb-1 pl-6">{@render details()}</div>
			</div>
		</div>
	{:else}
		<p class="m-0 text-[13px] font-semibold text-foreground" role="status">{title}</p>
		{@render details()}
	{/if}
</div>
