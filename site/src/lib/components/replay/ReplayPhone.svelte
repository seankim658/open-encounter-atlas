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
	import { clampTop, settlesOpen } from '#lib/replay/sheet.js';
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
	// The sheet's handle and title, and its controls, show while it is down.
	let headerHeight = $state(0);
	let controlsHeight = $state(0);
	const collapsedHeight = $derived(headerHeight + controlsHeight);
	// The sheet's top while a finger drags it, or null when it rests open or closed.
	let dragTop: number | null = $state(null);
	let drag: { startY: number; startTop: number; y: number; time: number; velocity: number } | null =
		null;
	const span = $derived({
		open: Math.round(frameHeight * OPEN_MAP_SHARE),
		closed: Math.max(0, frameHeight - collapsedHeight)
	});
	const top = $derived(dragTop ?? (open ? span.open : span.closed));
	let sheet: HTMLElement | undefined = $state();

	// A closed sheet shows its controls from the top, however far it was scrolled while open.
	$effect(() => {
		if (!open && sheet !== undefined) sheet.scrollTop = 0;
	});
	const limit = $derived(config.ra.cpa_max_gap_seconds);
	const own = $derived(view.aircraft[0]);
	const threat = $derived(measuredThreat(view));
	const relative = $derived(relativeLabel(replay.now, view));
	const firstAdvisory = $derived(replay.marks.find((mark) => mark.own)?.advisory);

	holdPageStill();

	// Movement under this many pixels is a tap, not a drag.
	const TAP_SLOP = 6;

	function onPointerDown(pointer: PointerEvent): void {
		if (pointer.button !== 0) return;
		drag = {
			startY: pointer.clientY,
			startTop: top,
			y: pointer.clientY,
			time: pointer.timeStamp,
			velocity: 0
		};
		(pointer.currentTarget as HTMLElement).setPointerCapture(pointer.pointerId);
	}

	function onPointerMove(pointer: PointerEvent): void {
		if (drag === null) return;
		const moved = pointer.clientY - drag.startY;
		if (dragTop === null && Math.abs(moved) < TAP_SLOP) return;
		const elapsed = pointer.timeStamp - drag.time;
		if (elapsed > 0) drag.velocity = (pointer.clientY - drag.y) / elapsed;
		drag.y = pointer.clientY;
		drag.time = pointer.timeStamp;
		dragTop = clampTop(drag.startTop + moved, span);
	}

	function onPointerUp(): void {
		if (drag === null) return;
		if (dragTop === null) open = !open;
		else open = settlesOpen(dragTop, drag.velocity, span);
		drag = null;
		dragTop = null;
	}

	function onPointerCancel(): void {
		drag = null;
		dragTop = null;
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
		inset={{ bottom: frameHeight - top }}
	/>
	<section
		{@attach covered.cover}
		bind:this={sheet}
		aria-label="Replay controls and event details"
		class={[
			'absolute inset-x-0 bottom-0 flex flex-col overflow-x-hidden overscroll-contain rounded-t-[14px] border-t border-border bg-card shadow-[0_-6px_20px_rgba(0,0,0,0.18)]',
			open && dragTop === null ? 'overflow-y-auto' : 'overflow-y-hidden',
			dragTop === null &&
				'motion-safe:transition-[top] motion-safe:duration-200 motion-safe:ease-out'
		]}
		style:top="{top}px"
	>
		<!-- Dragging the handle or the title moves the sheet; a tap opens or closes it. Pulled
			up, the sheet scrolls under them. -->
		<!-- svelte-ignore a11y_no_static_element_interactions -->
		<div
			bind:offsetHeight={headerHeight}
			class="sticky top-0 z-10 shrink-0 cursor-grab touch-none rounded-t-[14px] bg-card px-4 pb-2.5 select-none active:cursor-grabbing"
			onpointerdown={onPointerDown}
			onpointermove={onPointerMove}
			onpointerup={onPointerUp}
			onpointercancel={onPointerCancel}
		>
			<!-- Keyboards and screen readers open and close the sheet with this button. Taps
				and drags are handled above, so its own click acts only for a key press. -->
			<button
				type="button"
				class="-mx-4 flex h-6 w-[calc(100%+2rem)] items-center justify-center rounded-t-[14px] outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
				aria-expanded={open}
				aria-controls="replay-sheet-details"
				aria-label={open ? 'Hide the details' : 'Show the details'}
				onclick={(click) => {
					if (click.detail === 0) open = !open;
				}}
			>
				<span class="h-1 w-10 rounded-full bg-input"></span>
			</button>
			<p class="truncate text-[15px] font-semibold">
				{own ? nameOf(own) : view.event.address}{firstAdvisory ? ` · ${firstAdvisory}` : ''}
			</p>
			<p class="text-xs text-muted-foreground">
				{shortDate(view.event.date)} · first advisory {utcClock(view.event.start_utc)} UTC
			</p>
		</div>
		<div bind:offsetHeight={controlsHeight} class="flex shrink-0 flex-col gap-2.5 px-4 pb-3">
			<PlaybackButtons {replay} compact />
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
				<!-- Pulled up, the sheet always shows the altitude, so the button is for the map view. -->
				{#if !open}
					<Button
						variant="outline"
						class={['ml-auto h-8.5 px-3 text-[13px]', altitude && 'bg-secondary']}
						aria-pressed={altitude}
						onclick={() => {
							altitude = !altitude;
						}}
					>
						<ChartLine />Altitude<ChevronUp
							class={['transition-transform', altitude && 'rotate-180']}
						/>
					</Button>
				{/if}
			</div>
			{#if altitude}
				<AltitudeStrip {replay} {view} {tracks} {config} />
			{/if}
		</div>
		{#if open || dragTop !== null}
			<!-- Below the controls rather than in them, so their height, which sets where the
				closed sheet rests, stays the same while a finger drags it. -->
			{#if !altitude}
				<div class="shrink-0 bg-card px-4 pb-3">
					<AltitudeStrip {replay} {view} {tracks} {config} />
				</div>
			{/if}
			<div
				id="replay-sheet-details"
				class="flex touch-pan-y flex-col gap-4 border-t border-rule bg-background px-4 py-4"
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
