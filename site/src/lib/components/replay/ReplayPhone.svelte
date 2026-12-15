<script lang="ts">
	import ChartLine from '@lucide/svelte/icons/chart-line';
	import ChevronUp from '@lucide/svelte/icons/chevron-up';
	import Attribution from '#lib/components/site/Attribution.svelte';
	import { Button } from '#lib/components/ui/button/index.js';
	import type { DetectionConfig } from '#lib/data/detection-config.js';
	import type { AircraftRow } from '#lib/data/published-columns.js';
	import type { OkEntry } from '#lib/data/publish-index.js';
	import { shortDate, utcClock } from '#lib/format.js';
	import type { ClipHistory } from '#lib/replay/aircraft-moment.js';
	import { CoveredBoxes } from '#lib/replay/covered-boxes.svelte.js';
	import { nameOf, type EventView } from '#lib/replay/event-view.js';
	import { apartAt, measuredThreat } from '#lib/replay/readouts.js';
	import type { ReplayState } from '#lib/replay/replay-state.svelte.js';
	import { relativeLabel } from '#lib/replay/timeline.js';
	import type { TrackEdge } from '#lib/replay/track-edges.js';
	import type { Track } from '#lib/replay/track.js';
	import AdvisoryTable from './AdvisoryTable.svelte';
	import AircraftNow from './AircraftNow.svelte';
	import AircraftPanel from './AircraftPanel.svelte';
	import AltitudeChart from './AltitudeChart.svelte';
	import AltitudeStrip from './AltitudeStrip.svelte';
	import ClosestApproachCard from './ClosestApproachCard.svelte';
	import EventHeading from './EventHeading.svelte';
	import PlaybackButtons from './PlaybackButtons.svelte';
	import ReplayMap from './ReplayMap.svelte';
	import Scrubber from './Scrubber.svelte';
	import SourceSection from './SourceSection.svelte';
	import WindowToggle from './WindowToggle.svelte';
	import { holdPageStill } from './page-scroll.svelte';

	let {
		replay,
		view,
		tracks,
		edges,
		config,
		records,
		histories,
		entry,
		base,
		dictionaryPath
	}: {
		replay: ReplayState;
		view: EventView;
		tracks: ReadonlyMap<string, Track>;
		edges: readonly TrackEdge[];
		config: DetectionConfig;
		records: ReadonlyMap<string, AircraftRow>;
		histories: ReadonlyMap<string, ClipHistory>;
		entry: OkEntry;
		base: URL;
		dictionaryPath: string;
	} = $props();

	// Pulled up, the sheet leaves this share of the map showing above it, enough to watch the
	// aircraft and read the map's attribution.
	const OPEN_MAP_SHARE = 0.3;

	const covered = new CoveredBoxes();
	let open = $state(false);
	let altitude = $state(false);
	let frameHeight = $state(0);
	let sheetHeight = $state(0);
	const limit = $derived(config.ra.cpa_max_gap_seconds);
	const own = $derived(view.aircraft[0]);
	const threat = $derived(measuredThreat(view));
	const relative = $derived(relativeLabel(replay.now, view));
	const firstAdvisory = $derived(replay.marks.find((mark) => mark.own)?.advisory);

	holdPageStill();

	function toggle(): void {
		open = !open;
	}
</script>

<div
	bind:clientHeight={frameHeight}
	class="fixed inset-x-0 bottom-0 z-40 bg-background"
	style:top="var(--site-header-height, 0px)"
>
	<ReplayMap
		{replay}
		{view}
		{tracks}
		{edges}
		{config}
		dataBase={base}
		fill
		{covered}
		inset={{ bottom: sheetHeight }}
	/>
	<section
		{@attach covered.cover}
		bind:offsetHeight={sheetHeight}
		aria-label="Replay controls and event details"
		class={[
			'absolute inset-x-0 bottom-0 flex flex-col rounded-t-[14px] border-t border-border bg-card shadow-[0_-6px_20px_rgba(0,0,0,0.18)]',
			open && 'overflow-y-auto overscroll-contain'
		]}
		style:top={open ? `${String(Math.round(frameHeight * OPEN_MAP_SHARE))}px` : undefined}
		style:max-height="{frameHeight}px"
	>
		<!-- Pulled up, the sheet scrolls under its handle and title. -->
		<div class="sticky top-0 z-10 shrink-0 rounded-t-[14px] bg-card px-4 pb-2.5">
			<!-- The handle is a larger target for a thumb. The Details button does the same for the
				keyboard and screen readers, so the handle stays out of their way. -->
			<button
				type="button"
				tabindex="-1"
				aria-hidden="true"
				class="-mx-4 flex h-6 w-[calc(100%+2rem)] items-center justify-center"
				onclick={toggle}
			>
				<span class="h-1 w-10 rounded-full bg-input"></span>
			</button>
			<div class="flex items-start justify-between gap-2">
				<div class="min-w-0">
					<p class="truncate text-[15px] font-semibold">
						{own ? nameOf(own) : view.event.address}{firstAdvisory ? ` · ${firstAdvisory}` : ''}
					</p>
					<p class="text-xs text-muted-foreground">
						{shortDate(view.event.date)} · first advisory {utcClock(view.event.start_utc)} UTC
					</p>
				</div>
				<Button
					variant="outline"
					class="h-9 shrink-0 px-2.5 text-[13px]"
					aria-expanded={open}
					aria-controls="replay-sheet-details"
					onclick={toggle}
				>
					{open ? 'Less' : 'Details'}<ChevronUp
						class={['transition-transform', open && 'rotate-180']}
					/>
				</Button>
			</div>
		</div>
		<div class="flex shrink-0 flex-col gap-2.5 px-4 pb-3">
			<PlaybackButtons {replay} />
			<div>
				<div class="flex items-baseline justify-between gap-2">
					<span class="font-mono text-lg font-medium">
						{utcClock(replay.now)} <span class="text-xs text-muted-foreground">UTC</span>
					</span>
					<span class="text-xs text-muted-foreground">{relative}</span>
				</div>
				{#if threat !== undefined}
					<p class="text-xs text-muted-foreground">
						Apart now <span class="font-mono text-[13px] text-foreground">
							{apartAt(view, tracks, replay.now, limit)}
						</span>
					</p>
				{/if}
			</div>
			<Scrubber {replay} {view} {tracks} {config} />
			<div class="flex items-center gap-2">
				<WindowToggle {replay} />
				<Button
					variant="outline"
					class={['ml-auto h-8.5 px-3 text-[13px]', altitude && 'bg-secondary']}
					aria-pressed={altitude}
					onclick={() => {
						altitude = !altitude;
					}}
				>
					<ChartLine />Altitude
				</Button>
			</div>
			{#if altitude}
				<AltitudeStrip {replay} {view} {tracks} {config} />
			{/if}
		</div>
		{#if open}
			<div
				id="replay-sheet-details"
				class="flex flex-col gap-4 border-t border-rule bg-background px-4 py-4"
			>
				<EventHeading {view} compact />
				<ClosestApproachCard {view} {config} />
				<AdvisoryTable
					{view}
					onjump={(time: number) => {
						replay.jump(time);
						open = false;
					}}
				/>
				<AltitudeChart {replay} {view} {tracks} {edges} {config} />
				<AircraftNow {replay} {view} {histories} />
				<AircraftPanel {view} {config} {records} {edges} />
				<SourceSection {view} {entry} {config} {base} {dictionaryPath} />
				<p class="border-t-2 border-foreground pt-3 text-xs leading-relaxed text-prose">
					<Attribution />
				</p>
			</div>
		{/if}
	</section>
</div>
