<script lang="ts">
	import Minimize2 from '@lucide/svelte/icons/minimize-2';
	import PanelRightClose from '@lucide/svelte/icons/panel-right-close';
	import PanelRightOpen from '@lucide/svelte/icons/panel-right-open';
	import { MediaQuery } from 'svelte/reactivity';
	import { fly } from 'svelte/transition';
	import Attribution from '#lib/components/site/Attribution.svelte';
	import { Button } from '#lib/components/ui/button/index.js';
	import type { DetectionConfig } from '#lib/data/detection-config.js';
	import type { AircraftRow } from '#lib/data/published-columns.js';
	import type { OkEntry } from '#lib/data/publish-index.js';
	import { CoveredBoxes } from '#lib/replay/covered-boxes.svelte.js';
	import type { EventView } from '#lib/replay/event-view.js';
	import type { ReplayState } from '#lib/replay/replay-state.svelte.js';
	import type { TrackEdge } from '#lib/replay/track-edges.js';
	import type { Track } from '#lib/replay/track.js';
	import AdvisoryTable from './AdvisoryTable.svelte';
	import AircraftPanel from './AircraftPanel.svelte';
	import ClosestApproachCard from './ClosestApproachCard.svelte';
	import EventHeading from './EventHeading.svelte';
	import ReplayDock from './ReplayDock.svelte';
	import ReplayMap from './ReplayMap.svelte';
	import SourceSection from './SourceSection.svelte';
	import { holdPageStill } from './page-scroll.svelte';

	let {
		replay,
		view,
		tracks,
		edges,
		config,
		records,
		entry,
		base,
		dictionaryPath,
		onexit
	}: {
		replay: ReplayState;
		view: EventView;
		tracks: ReadonlyMap<string, Track>;
		edges: readonly TrackEdge[];
		config: DetectionConfig;
		records: ReadonlyMap<string, AircraftRow>;
		entry: OkEntry;
		base: URL;
		dictionaryPath: string;
		onexit: () => void;
	} = $props();

	// The dock and the details panel float this far from the map's edges.
	const MARGIN = 16;
	const PANEL_WIDTH = 384;
	// The panel starts below the buttons at the top of the map.
	const PANEL_TOP = 64;

	const covered = new CoveredBoxes();
	const reducedMotion = new MediaQuery('prefers-reduced-motion: reduce');
	const duration = $derived(reducedMotion.current ? 0 : 220);
	let details = $state(true);
	let altitude = $state(true);
	let dockHeight = $state(0);

	holdPageStill();

	function onKeydown(keyboard: KeyboardEvent): void {
		if (keyboard.key === 'Escape' && !keyboard.defaultPrevented) onexit();
	}
</script>

<svelte:window onkeydown={onKeydown} />

<!-- The map always fills the view, so the buttons on it never move. The details panel slides
	in over the map's right side below them, and the dock narrows to leave it room. -->
<div class="fixed inset-x-0 bottom-0 z-40 bg-background" style:top="var(--site-header-height, 0px)">
	<ReplayMap
		{replay}
		{view}
		{tracks}
		{edges}
		{config}
		dataBase={base}
		fill
		{covered}
		inset={{ bottom: dockHeight + MARGIN, right: details ? PANEL_WIDTH + MARGIN : 0 }}
	>
		{#snippet leading()}
			<Button variant="outline" class="h-9 bg-card px-3 text-sm shadow-md" onclick={onexit}>
				<Minimize2 />Exit full screen
			</Button>
		{/snippet}
		{#snippet trailing()}
			<Button
				variant="outline"
				class="size-9 bg-card shadow-md"
				aria-label="Event details"
				aria-expanded={details}
				aria-controls="replay-details"
				onclick={() => {
					details = !details;
				}}
			>
				{#if details}<PanelRightClose />{:else}<PanelRightOpen />{/if}
			</Button>
		{/snippet}
	</ReplayMap>
	<div
		{@attach covered.cover}
		bind:offsetHeight={dockHeight}
		class="absolute motion-safe:transition-[right] motion-safe:duration-200"
		style:left="{MARGIN}px"
		style:right="{details ? PANEL_WIDTH + 2 * MARGIN : MARGIN}px"
		style:bottom="{MARGIN}px"
	>
		<ReplayDock {replay} {view} {tracks} {config} bind:altitude />
	</div>
	{#if details}
		<aside
			{@attach covered.cover}
			id="replay-details"
			aria-label="Event details"
			class="absolute flex flex-col gap-4 overflow-y-auto overscroll-contain rounded-[10px] border border-border bg-background p-4 shadow-lg"
			style:top="{PANEL_TOP}px"
			style:right="{MARGIN}px"
			style:bottom="{MARGIN}px"
			style:width="{PANEL_WIDTH}px"
			transition:fly={{ x: PANEL_WIDTH + MARGIN, duration, opacity: 1 }}
		>
			<EventHeading {view} compact />
			<ClosestApproachCard {view} {config} />
			<AdvisoryTable
				{view}
				onjump={(time: number) => {
					replay.jump(time);
				}}
			/>
			<AircraftPanel {view} {config} {records} {edges} />
			<p class="text-[13px] text-muted-foreground">
				The full altitude chart and each aircraft’s values at this moment are on the
				<button type="button" class="text-primary underline hover:text-foreground" onclick={onexit}>
					replay page
				</button>.
			</p>
			<SourceSection {view} {entry} {config} {base} {dictionaryPath} />
			<p class="border-t-2 border-foreground pt-3 text-xs leading-relaxed text-prose">
				<Attribution />
			</p>
		</aside>
	{/if}
</div>
