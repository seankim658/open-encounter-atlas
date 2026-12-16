<script lang="ts">
	import type { DetectionConfig } from '#lib/data/detection-config.js';
	import {
		altitudeRange,
		altitudeTicks,
		drawnWidth,
		linear,
		runsPath,
		timeTicks
	} from '#lib/replay/chart-scale.js';
	import type { EventView } from '#lib/replay/event-view.js';
	import type { ReplayState } from '#lib/replay/replay-state.svelte.js';
	import type { TrackEdge } from '#lib/replay/track-edges.js';
	import type { Track } from '#lib/replay/track.js';
	import { ROLE_FILL, ROLE_STROKE } from './roles';

	let {
		replay,
		view,
		tracks,
		edges,
		config
	}: {
		replay: ReplayState;
		view: EventView;
		tracks: ReadonlyMap<string, Track>;
		edges: readonly TrackEdge[];
		config: DetectionConfig;
	} = $props();

	const LEFT = 52;
	const PLOT_HEIGHT = 220;
	const LANE_ROW = 13;
	// The range drawn when no point of the window has an altitude.
	const NO_ALTITUDES: [number, number] = [0, 1000];

	const limit = $derived(config.ra.cpa_max_gap_seconds);
	const event = $derived(view.event);
	const shown = $derived(replay.window);
	// The chart is as wide as the page gives it, so its text keeps its size on a phone.
	let measuredWidth = $state(860);
	const width = $derived(drawnWidth(measuredWidth));
	const plotWidth = $derived(width - LEFT - 12);
	const lane = $derived(LANE_ROW * replay.marks.length + 10);
	const height = $derived(lane + PLOT_HEIGHT + 24);
	const lines = $derived(
		view.aircraft.flatMap((aircraft) => {
			const track = tracks.get(aircraft.address);
			return track ? [{ aircraft, runs: track.runs(limit) }] : [];
		})
	);
	const range = $derived(
		altitudeRange(
			lines.flatMap((line) => line.runs),
			shown
		) ?? NO_ALTITUDES
	);
	const x = $derived(linear([shown.start, shown.end], [0, plotWidth]));
	const y = $derived(linear(range, [PLOT_HEIGHT, 0]));
	const inWindow = (time: number) => time >= shown.start && time <= shown.end;
	const band = $derived({
		start: x(Math.max(event.start_utc, shown.start)),
		end: x(Math.min(event.end_utc, shown.end))
	});
	const label = $derived(
		replay.mode === 'clip'
			? 'whole clip'
			: `±2 min around the ${event.cpa_utc === null ? 'first advisory' : 'closest approach'}`
	);
	// The advisory aircraft is drawn last, so its line stays on top.
	const drawOrder = $derived([...lines].reverse());
	const roles = $derived(
		new Map(view.aircraft.map((aircraft) => [aircraft.address, aircraft.role]))
	);
</script>

<section
	aria-labelledby="altitude-heading"
	class="rounded-lg border border-border bg-card px-5 py-4"
>
	<h2
		id="altitude-heading"
		class="mb-0.5 text-xs font-medium tracking-[0.06em] text-muted-foreground uppercase"
	>
		Altitude, ft · {label}
	</h2>
	<div bind:clientWidth={measuredWidth}>
		<svg
			viewBox="0 0 {width} {height}"
			class="block h-auto w-full"
			role="img"
			aria-label="Altitude of each aircraft against time, with its advisory messages marked"
		>
			<defs>
				<clipPath id="altitude-plot"><rect width={plotWidth} height={PLOT_HEIGHT} /></clipPath>
			</defs>
			<g transform="translate({LEFT},{lane})">
				{#if band.end > band.start}
					<rect
						x={band.start}
						width={band.end - band.start}
						height="6"
						class="fill-advisory"
						opacity="0.25"
					/>
				{/if}
				{#each altitudeTicks(range) as tick (tick.value)}
					<line
						x1="0"
						x2={plotWidth}
						y1={y(tick.value)}
						y2={y(tick.value)}
						class="stroke-gridline"
					/>
					<text
						x="-8"
						y={y(tick.value) + 4}
						text-anchor="end"
						class="fill-muted-foreground font-mono text-[11px]"
					>
						{tick.label}
					</text>
				{/each}
				{#each timeTicks(shown, plotWidth) as tick (tick.value)}
					<text
						x={x(tick.value)}
						y={PLOT_HEIGHT + 17}
						text-anchor="middle"
						class="fill-muted-foreground font-mono text-[11px]"
					>
						{tick.label}
					</text>
				{/each}
				{#if event.cpa_utc !== null && inWindow(event.cpa_utc)}
					<line
						x1={x(event.cpa_utc)}
						x2={x(event.cpa_utc)}
						y1="0"
						y2={PLOT_HEIGHT}
						class="stroke-foreground"
						stroke-dasharray="1 3"
					/>
				{/if}
				<g clip-path="url(#altitude-plot)">
					{#each drawOrder as line (line.aircraft.address)}
						<path
							d={runsPath(line.runs, shown, (point) => [
								x(point.time_utc),
								y(point.baro_altitude_ft ?? 0)
							])}
							class={ROLE_STROKE[line.aircraft.role]}
							stroke-width={line.aircraft.role === 'advisory'
								? 2.5
								: line.aircraft.role === 'threat'
									? 2
									: 1.25}
							fill="none"
						/>
					{/each}
					{#each edges as edge (`${edge.address}-${edge.side}`)}
						{#if inWindow(edge.time)}
							<circle
								cx={x(edge.time)}
								cy={y(edge.altitudeFt)}
								r="4"
								class="fill-card {ROLE_STROKE[roles.get(edge.address) ?? 'nearby']}"
								stroke-width="2"
							>
								<title>Data {edge.side === 'start' ? 'starts' : 'stops'} here</title>
							</circle>
						{/if}
					{/each}
				</g>
				<line
					x1={x(replay.now)}
					x2={x(replay.now)}
					y1="-6"
					y2={PLOT_HEIGHT}
					class="stroke-foreground"
					stroke-width="1.5"
				/>
			</g>
			{#each replay.marks as mark, index (mark.time)}
				{#if inWindow(mark.time)}
					{@const markX = LEFT + x(mark.time)}
					{@const markY = 10 + LANE_ROW * index}
					<line
						x1={markX}
						x2={markX}
						y1={markY}
						y2={lane}
						class={ROLE_STROKE[mark.own ? 'advisory' : 'threat']}
						opacity="0.6"
					/>
					<circle
						cx={markX}
						cy={markY}
						r="2.5"
						class={ROLE_FILL[mark.own ? 'advisory' : 'threat']}
					/>
					<text x={markX + 5} y={markY + 4} class="fill-foreground text-[11px]">
						{mark.advisory}
					</text>
				{/if}
			{/each}
		</svg>
	</div>
</section>
