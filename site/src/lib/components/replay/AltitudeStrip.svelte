<script lang="ts">
	import type { DetectionConfig } from '#lib/data/detection-config.js';
	import {
		altitudeRange,
		altitudeTicks,
		drawnWidth,
		linear,
		runsPath,
		SCRUBBER_PAD
	} from '#lib/replay/chart-scale.js';
	import type { EventView } from '#lib/replay/event-view.js';
	import type { ReplayState } from '#lib/replay/replay-state.svelte.js';
	import type { Track } from '#lib/replay/track.js';
	import { ROLE_STROKE } from './roles';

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

	const HEIGHT = 150;
	const TOP = 4;
	// The range drawn when no point of the window has an altitude.
	const NO_ALTITUDES: [number, number] = [0, 1000];

	// Drawn as wide as the scrubber above it, on the same time scale. Its height is fixed, so it
	// never changes once its width is measured, which a slide opening it would show as a jump.
	let measuredWidth = $state(860);
	const width = $derived(drawnWidth(measuredWidth));
	const limit = $derived(config.ra.cpa_max_gap_seconds);
	const shown = $derived(replay.window);
	const event = $derived(view.event);
	const lines = $derived(
		view.aircraft.flatMap((aircraft) => {
			const track = tracks.get(aircraft.address);
			return track ? [{ aircraft, runs: track.runs(limit) }] : [];
		})
	);
	// The advisory aircraft is drawn last, so its line stays on top.
	const drawOrder = $derived([...lines].reverse());
	const range = $derived(
		altitudeRange(
			lines.flatMap((line) => line.runs),
			shown
		) ?? NO_ALTITUDES
	);
	const ticks = $derived(altitudeTicks(range));
	const x = $derived(linear([shown.start, shown.end], [SCRUBBER_PAD, width - SCRUBBER_PAD]));
	const y = $derived(linear(range, [TOP + HEIGHT, TOP]));
	const inWindow = (time: number) => time >= shown.start && time <= shown.end;
	const band = $derived({
		start: x(Math.max(event.start_utc, shown.start)),
		end: x(Math.min(event.end_utc, shown.end))
	});
</script>

<div bind:clientWidth={measuredWidth}>
	<svg
		viewBox="0 0 {width} {HEIGHT + 2 * TOP}"
		height={HEIGHT + 2 * TOP}
		class="block w-full"
		role="img"
		aria-label="Altitude of each aircraft against time, on the scrubber's time scale, from {ticks[0]
			?.label ?? range[0]} to {ticks.at(-1)?.label ?? range[1]} ft"
	>
		<defs>
			<clipPath id="altitude-strip">
				<rect x={SCRUBBER_PAD} y={TOP} width={width - 2 * SCRUBBER_PAD} height={HEIGHT} />
			</clipPath>
		</defs>
		{#if band.end > band.start}
			<rect
				x={band.start}
				y={TOP}
				width={band.end - band.start}
				height={HEIGHT}
				class="fill-advisory"
				opacity="0.08"
			/>
		{/if}
		{#each ticks as tick, index (tick.value)}
			<line
				x1={SCRUBBER_PAD}
				x2={width - SCRUBBER_PAD}
				y1={y(tick.value)}
				y2={y(tick.value)}
				class="stroke-gridline"
			/>
			<text
				x={SCRUBBER_PAD + 4}
				y={y(tick.value) - 3}
				class="fill-muted-foreground font-mono text-[11px]"
			>
				{tick.label}{index === ticks.length - 1 ? ' ft' : ''}
			</text>
		{/each}
		<g clip-path="url(#altitude-strip)">
			{#each drawOrder as line (line.aircraft.address)}
				<path
					d={runsPath(line.runs, shown, (point) => [
						x(point.time_utc),
						y(point.baro_altitude_ft ?? 0)
					])}
					class={ROLE_STROKE[line.aircraft.role]}
					stroke-width={line.aircraft.role === 'advisory' ? 2.25 : 1.75}
					fill="none"
				/>
			{/each}
		</g>
		{#if event.cpa_utc !== null && inWindow(event.cpa_utc)}
			<line
				x1={x(event.cpa_utc)}
				x2={x(event.cpa_utc)}
				y1={TOP}
				y2={TOP + HEIGHT}
				class="stroke-foreground"
				stroke-dasharray="1 3"
			/>
		{/if}
		<line
			x1={x(replay.now)}
			x2={x(replay.now)}
			y1={0}
			y2={TOP + HEIGHT}
			class="stroke-foreground"
			stroke-width="1.5"
		/>
	</svg>
</div>
