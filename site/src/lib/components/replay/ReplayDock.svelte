<script lang="ts">
	import ChartLine from '@lucide/svelte/icons/chart-line';
	import { MediaQuery } from 'svelte/reactivity';
	import { slide } from 'svelte/transition';
	import ChevronUp from '@lucide/svelte/icons/chevron-up';
	import { Button } from '#lib/components/ui/button/index.js';
	import type { DetectionConfig } from '#lib/data/detection-config.js';
	import { utcClock } from '#lib/format.js';
	import type { EventView } from '#lib/replay/event-view.js';
	import { apartAt, measuredThreat } from '#lib/replay/readouts.js';
	import type { ReplayState } from '#lib/replay/replay-state.svelte.js';
	import { relativeLabel } from '#lib/replay/timeline.js';
	import type { Track } from '#lib/replay/track.js';
	import AltitudeStrip from './AltitudeStrip.svelte';
	import PlaybackButtons from './PlaybackButtons.svelte';
	import Scrubber from './Scrubber.svelte';
	import WindowToggle from './WindowToggle.svelte';

	let {
		replay,
		view,
		tracks,
		config,
		altitude = $bindable()
	}: {
		replay: ReplayState;
		view: EventView;
		tracks: ReadonlyMap<string, Track>;
		config: DetectionConfig;
		/** Whether the altitude strip shows under the scrubber. */
		altitude: boolean;
	} = $props();

	const reducedMotion = new MediaQuery('prefers-reduced-motion: reduce');
	const duration = $derived(reducedMotion.current ? 0 : 220);
	const limit = $derived(config.ra.cpa_max_gap_seconds);
	const threat = $derived(measuredThreat(view));
	const relative = $derived(relativeLabel(replay.now, view));
</script>

<section
	aria-label="Replay controls"
	class="rounded-[10px] border border-border bg-card px-4 pt-3 pb-1.5 shadow-lg"
>
	<div class="flex flex-wrap items-center gap-x-3.5 gap-y-2">
		<PlaybackButtons {replay} />
		<div class="flex flex-col leading-tight">
			<span class="font-mono text-xl font-medium">
				{utcClock(replay.now)} <span class="text-xs text-muted-foreground">UTC</span>
			</span>
			<span class="text-xs text-muted-foreground">{relative}</span>
		</div>
		{#if threat !== undefined}
			<div class="flex flex-col border-l border-rule pl-3.5 leading-tight">
				<span class="font-mono text-sm">{apartAt(view, tracks, replay.now, limit)}</span>
				<span class="text-xs text-muted-foreground">apart now</span>
			</div>
		{/if}
		<div class="ml-auto flex items-center gap-2">
			<WindowToggle {replay} />
			<Button
				variant="outline"
				class={['h-8.5 px-3 text-[13px]', altitude && 'bg-secondary']}
				aria-pressed={altitude}
				onclick={() => {
					altitude = !altitude;
				}}
			>
				<ChartLine />Altitude<ChevronUp
					class={['transition-transform', altitude && 'rotate-180']}
				/>
			</Button>
		</div>
	</div>
	<Scrubber {replay} {view} {tracks} {config} />
	{#if altitude}
		<div class="mt-0.5 border-t border-rule pt-1.5" transition:slide={{ duration }}>
			<AltitudeStrip {replay} {view} {tracks} {config} />
		</div>
	{/if}
</section>
