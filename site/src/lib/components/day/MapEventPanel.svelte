<script lang="ts">
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import X from '@lucide/svelte/icons/x';
	import MapEventCard from '#lib/components/day/MapEventCard.svelte';
	import MapEventChoices from '#lib/components/day/MapEventChoices.svelte';
	import type { MapSelection } from '#lib/components/day/map-selection.svelte.js';
	import { insideMap, placePanel, type MapRing } from '#lib/day/map-pick.js';
	import type { MapMark, MapSize } from '#lib/day/day-map.js';
	import { utcClock } from '#lib/format.js';

	let {
		selection,
		ring,
		map,
		military
	}: {
		selection: MapSelection;
		/** The ring around the picked marks, which the panel sits beside. */
		ring: MapRing;
		map: MapSize;
		military: ReadonlySet<string>;
	} = $props();

	const WIDTH = 320;

	let height = $state(0);

	const chosen = $derived(selection.chosen);
	const place = $derived.by(() => {
		const beside = placePanel(ring, { width: WIDTH, height }, map);
		const { listTop } = selection;
		return listTop === null ? beside : { ...beside, y: insideMap(listTop, height, map.height) };
	});
	const count = $derived(selection.picked.reduce((total, mark) => total + mark.events.length, 0));
	const title = $derived.by(() => {
		if (chosen === null) return `${String(count)} events here`;
		return chosen.kind === 'encounter' ? 'Encounter' : 'Advisory event';
	});
	const time = $derived.by(() => {
		const first = chosen?.events[0];
		return first === undefined ? null : utcClock(first.start_utc);
	});

	const headerButton =
		'flex h-9 items-center rounded-md hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none';
</script>

<div
	{@attach (panel: HTMLElement) => {
		panel.focus({ preventScroll: true });
	}}
	bind:offsetHeight={height}
	role="dialog"
	aria-label={title}
	tabindex="-1"
	class="absolute z-10 flex flex-col rounded-lg border border-input bg-card shadow-lg outline-none"
	style:width="{WIDTH}px"
	style:max-height="{map.height - 16}px"
	style:left="{place.x}px"
	style:top="{place.y}px"
>
	<div class="flex min-h-11 items-center gap-2 border-b border-rule py-1 pr-1 pl-3.5 text-sm">
		{#if chosen !== null && selection.picked.length > 1}
			<button
				type="button"
				class="{headerButton} -ml-2 gap-1.5 pr-2.5 pl-1.5 font-medium text-advisory"
				aria-label="Back to {count} events"
				onclick={() => {
					selection.back();
				}}
			>
				<ChevronLeft class="size-4" aria-hidden="true" />
				{count} events
			</button>
		{:else}
			<h2 class="font-semibold">{title}</h2>
		{/if}
		{#if time !== null}
			<span class="ml-auto font-mono text-[13px] text-muted-foreground">{time} UTC</span>
		{/if}
		<button
			type="button"
			class={[headerButton, 'w-9 justify-center text-muted-foreground', time === null && 'ml-auto']}
			aria-label="Close"
			onclick={() => {
				selection.close();
			}}
		>
			<X class="size-4" aria-hidden="true" />
		</button>
	</div>
	<div class={['min-h-0 overflow-y-auto overscroll-contain', chosen === null && 'max-h-66']}>
		{#if chosen === null}
			<MapEventChoices
				marks={selection.picked}
				{military}
				onchoose={(mark: MapMark) => {
					selection.choose(mark, place.y);
				}}
				onpoint={(mark: MapMark | null) => {
					selection.pointed = mark;
				}}
			/>
		{:else}
			<MapEventCard events={chosen.events} {military} />
		{/if}
	</div>
</div>
