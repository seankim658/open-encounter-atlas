<script lang="ts">
	import { Button } from '#lib/components/ui/button/index.js';
	import type { DetectionConfig } from '#lib/data/detection-config.js';
	import { utcClock } from '#lib/format.js';
	import { nameOf, type EventView } from '#lib/replay/event-view.js';
	import { apartAt, latestAdvisory, measuredThreat } from '#lib/replay/readouts.js';
	import type { ReplayState } from '#lib/replay/replay-state.svelte.js';
	import { gapsOf, jumpsOf, relativeLabel } from '#lib/replay/timeline.js';
	import type { Track } from '#lib/replay/track.js';
	import PlaybackButtons from './PlaybackButtons.svelte';
	import Scrubber from './Scrubber.svelte';
	import WindowToggle from './WindowToggle.svelte';

	let {
		replay,
		view,
		tracks,
		config
	}: {
		replay: ReplayState;
		view: EventView;
		tracks: ReadonlyMap<string, Track>;
		config: DetectionConfig;
	} = $props();

	const limit = $derived(config.ra.cpa_max_gap_seconds);
	const event = $derived(view.event);
	const own = $derived(view.aircraft[0]);
	const partner = $derived(view.partner);
	const jumps = $derived(jumpsOf(view));
	const measured = $derived(
		view.aircraft
			.filter((aircraft) => aircraft.role !== 'nearby')
			.flatMap((aircraft) => tracks.get(aircraft.address) ?? [])
	);
	const gaps = $derived(gapsOf(measured, replay.window, limit));
	const threat = $derived(measuredThreat(view));
	const latest = $derived(latestAdvisory(replay.marks, replay.now));
	const relative = $derived(relativeLabel(replay.now, view));
</script>

<section
	aria-label="Replay controls"
	class="flex flex-col gap-2.5 rounded-lg border border-border bg-card px-5 py-4"
>
	<div class="flex flex-wrap items-center gap-2">
		<PlaybackButtons {replay} />
		<div class="ml-auto text-right">
			<div class="font-mono text-xl font-medium">
				{utcClock(replay.now)} <span class="text-[13px] text-muted-foreground">UTC</span>
			</div>
			<div class="text-[13px] text-muted-foreground">{relative}</div>
		</div>
	</div>

	<Scrubber {replay} {view} {tracks} {config} />

	<div class="flex flex-wrap items-center justify-between gap-2">
		<div class="flex flex-wrap gap-x-3.5 gap-y-1 text-xs text-ink-soft">
			<span class="inline-flex items-center gap-1.5">
				<svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
					<path d="M5 9 0.5 0h9z" class="fill-advisory" />
				</svg>{own ? nameOf(own) : event.address} message
			</span>
			{#if partner}
				<span class="inline-flex items-center gap-1.5">
					<svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
						<path d="M5 1 0.5 10h9z" class="fill-threat" />
					</svg>{nameOf({ callsign: partner.callsign, address: partner.address })} message
				</span>
			{/if}
			{#if event.cpa_utc !== null}
				<span class="inline-flex items-center gap-1.5">
					<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
						<rect
							x="2.5"
							y="2.5"
							width="7"
							height="7"
							transform="rotate(45 6 6)"
							class="fill-card stroke-foreground"
							stroke-width="1.6"
						/>
					</svg>Closest approach
				</span>
			{/if}
			<span class="inline-flex items-center gap-1.5">
				<span class="h-1.5 w-3.5 bg-advisory opacity-55"></span>Advisory event
			</span>
			{#if gaps.length > 0}
				<span class="inline-flex items-center gap-1.5">
					<svg width="14" height="8" aria-hidden="true">
						<rect width="14" height="8" fill="url(#gap-hatch)" />
					</svg>No data
				</span>
			{/if}
		</div>
		<WindowToggle {replay} />
	</div>

	<div class="flex flex-wrap items-center gap-1.5">
		<span class="text-[13px] text-muted-foreground">Jump to</span>
		{#each jumps as jump (jump.label)}
			<Button
				variant="outline"
				class="h-9 rounded-full px-2.5 text-[13px] font-normal"
				onclick={() => {
					replay.jump(jump.time);
				}}
			>
				{#if jump.kind === 'closest'}
					<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
						<rect
							x="2.5"
							y="2.5"
							width="7"
							height="7"
							transform="rotate(45 6 6)"
							class="fill-card stroke-foreground"
							stroke-width="1.6"
						/>
					</svg>
				{:else}
					<svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
						<path d="M5 9 0.5 0h9z" class="fill-advisory" />
					</svg>
				{/if}
				{jump.label}<span class="font-mono text-muted-foreground">{utcClock(jump.time)}</span>
			</Button>
		{/each}
	</div>

	<div class="flex flex-wrap gap-x-7 gap-y-2 border-t border-rule pt-2.5 text-[13px]">
		{#if threat !== undefined}
			<span>
				<span class="text-muted-foreground">Apart now</span>
				<span class="font-mono">{apartAt(view, tracks, replay.now, limit)}</span>
			</span>
		{/if}
		<span>
			<span class="text-muted-foreground">
				{own ? nameOf(own) : event.address}’s latest advisory
			</span>
			<span class="font-mono">{latest ?? 'none yet'}</span>
		</span>
	</div>
</section>
