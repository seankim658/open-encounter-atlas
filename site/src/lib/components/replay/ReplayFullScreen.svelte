<script lang="ts">
	import PanelRightClose from '@lucide/svelte/icons/panel-right-close';
	import PanelRightOpen from '@lucide/svelte/icons/panel-right-open';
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

	// The dock floats this far from the map's edges.
	const DOCK_MARGIN = 16;

	const covered = new CoveredBoxes();
	let details = $state(true);
	let altitude = $state(true);
	let dockHeight = $state(0);

	// The page under the view would otherwise still scroll behind it.
	$effect(() => {
		const root = document.documentElement;
		const before = root.style.overflow;
		root.style.overflow = 'hidden';
		return () => {
			root.style.overflow = before;
		};
	});

	function onKeydown(keyboard: KeyboardEvent): void {
		if (keyboard.key === 'Escape' && !keyboard.defaultPrevented) onexit();
	}
</script>

<svelte:window onkeydown={onKeydown} />

<div
	class="fixed inset-x-0 bottom-0 z-40 flex bg-background"
	style:top="var(--site-header-height, 0px)"
>
	<div class="relative min-w-0 flex-1">
		<ReplayMap
			{replay}
			{view}
			{tracks}
			{edges}
			{config}
			dataBase={base}
			fill
			{covered}
			bottomInset={dockHeight + DOCK_MARGIN}
		>
			{#snippet controls()}
				{#if !details}
					<Button
						variant="outline"
						class="h-9 bg-card px-3 text-sm shadow-md"
						onclick={() => {
							details = true;
						}}
					>
						<PanelRightOpen />Details
					</Button>
				{/if}
			{/snippet}
		</ReplayMap>
		<div
			{@attach covered.cover}
			bind:offsetHeight={dockHeight}
			class="absolute"
			style:inset-inline="{DOCK_MARGIN}px"
			style:bottom="{DOCK_MARGIN}px"
		>
			<ReplayDock {replay} {view} {tracks} {config} bind:altitude />
		</div>
	</div>
	{#if details}
		<aside
			aria-label="Event details"
			class="flex w-[400px] shrink-0 flex-col gap-4 overflow-y-auto border-l border-border p-4"
		>
			<div class="flex items-start justify-between gap-3">
				<EventHeading {view} compact />
				<Button
					variant="outline"
					class="size-9 shrink-0"
					aria-label="Hide details"
					onclick={() => {
						details = false;
					}}
				>
					<PanelRightClose />
				</Button>
			</div>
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
