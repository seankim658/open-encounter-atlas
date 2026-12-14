<script lang="ts">
	import type { Map as MapLibreMap } from 'maplibre-gl';
	import { createSubscriber } from 'svelte/reactivity';
	import { nameOf, type Aircraft } from '#lib/replay/event-view.js';
	import { altitudeLabel, closestApproachLabel } from '#lib/replay/map-scene.js';
	import type { LngLat, Marker } from '#lib/replay/map-track.js';
	import { ROLE_FILL, ROLE_STROKE } from './roles';

	let {
		map,
		aircraft,
		closest
	}: {
		map: MapLibreMap;
		aircraft: { aircraft: Aircraft; marker: Marker }[];
		closest: { line: readonly [LngLat, LngLat]; time: string; values: string } | null;
	} = $props();

	const LEADER_START = 10;
	const LEADER_END = { x: 38, y: -22 };
	const LABEL_GAP = 30;
	// Baselines of the closest approach label's two lines, below or above its point.
	const BELOW_BASELINE = 10;
	const ABOVE_BASELINE = -15;

	// Positions on screen change whenever the map moves, so reading one follows its moves.
	// The cleanup keeps the map it subscribed to, since the prop reads as undefined once the
	// page that passed it is gone.
	const followMoves = createSubscriber((update) => {
		const subscribed = map;
		subscribed.on('move', update);
		return () => subscribed.off('move', update);
	});

	function project(position: LngLat): { x: number; y: number } {
		followMoves();
		return map.project([position[0], position[1]]);
	}

	const placed = $derived(
		aircraft.map((each) => ({
			...each,
			point: project(each.marker.position),
			// The event's own aircraft is labelled to the left, every other to the right.
			side: each.aircraft.role === 'advisory' ? -1 : 1
		}))
	);
	const closestLabel = $derived.by(() => {
		if (closest === null) return null;
		const [first, second] = closest.line.map(project);
		if (first === undefined || second === undefined) return null;
		const avoid = placed.flatMap(({ point, side }) => [
			point,
			{ x: point.x + side * (LEADER_END.x + 30), y: point.y + LEADER_END.y }
		]);
		const label = closestApproachLabel([first, second], avoid, LABEL_GAP);
		return { ...label, y: label.y + (label.above ? ABOVE_BASELINE : BELOW_BASELINE) };
	});
</script>

<svg class="pointer-events-none absolute inset-0 size-full overflow-visible" aria-hidden="true">
	{#if closest !== null && closestLabel !== null}
		<g transform="translate({closestLabel.x},{closestLabel.y})" text-anchor="middle" class="halo">
			<text class="fill-ink-soft text-[11px]">Closest approach {closest.time}</text>
			<text y="15" class="fill-foreground font-mono text-xs font-semibold">{closest.values}</text>
		</g>
	{/if}
	{#each placed as { aircraft: plane, marker, point, side } (plane.address)}
		<g transform="translate({point.x},{point.y})">
			<line
				x1={side * LEADER_START}
				y1={-LEADER_START / 2}
				x2={side * LEADER_END.x}
				y2={LEADER_END.y}
				class={ROLE_STROKE[plane.role]}
				stroke-width="1"
			/>
			<circle r="9" class="fill-card" opacity="0.9" />
			{#if marker.headingDeg === null}
				<circle r="3.5" class={ROLE_FILL[plane.role]} />
			{:else}
				<!-- The arrow is drawn pointing south, so it turns half a circle past its heading. -->
				<path
					d="M0,7 L-5.5,-5 L0,-2.5 L5.5,-5 Z"
					transform="rotate({marker.headingDeg + 180})"
					class={ROLE_FILL[plane.role]}
				/>
			{/if}
			<g
				transform="translate({side * (LEADER_END.x + 4)},{LEADER_END.y - 4})"
				text-anchor={side < 0 ? 'end' : 'start'}
				class="halo font-mono"
			>
				<text class="{ROLE_FILL[plane.role]} text-xs font-semibold">{nameOf(plane)}</text>
				<text y="15" class="fill-muted-foreground text-[11px]">{altitudeLabel(marker)}</text>
			</g>
		</g>
	{/each}
</svg>

<style>
	/* A light outline keeps labels readable over roads and water. */
	.halo text {
		paint-order: stroke;
		stroke: var(--card);
		stroke-width: 3px;
		stroke-linejoin: round;
	}
</style>
