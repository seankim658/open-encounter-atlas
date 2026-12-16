<script lang="ts">
	import type { Map as MapLibreMap } from 'maplibre-gl';
	import { createSubscriber } from 'svelte/reactivity';
	import { nameOf, type Aircraft } from '#lib/replay/event-view.js';
	import {
		altitudeLabel,
		closestApproachLabel,
		pointAhead,
		screenHeadingDeg,
		trendArrow,
		type Box,
		type ScreenProjector
	} from '#lib/replay/map-scene.js';
	import type { Marker, Position } from '#lib/replay/map-track.js';
	import { ROLE_FILL, ROLE_STROKE } from './roles';

	let {
		map,
		projector,
		aircraft,
		closest,
		covered
	}: {
		map: MapLibreMap;
		/** Return how the map places points on screen now, flat or in 3D. */
		projector: () => ScreenProjector;
		aircraft: { aircraft: Aircraft; marker: Marker }[];
		closest: { line: readonly [Position, Position]; time: string; values: string } | null;
		/** Boxes that controls and notes laid over the map cover. */
		covered: readonly Box[];
	} = $props();

	const LEADER_START = 10;
	const LEADER_END = { x: 38, y: -22 };
	const MARKER_RADIUS = 10;
	const LABEL_GAP = 16;
	// The closest approach label's two lines: their baselines from its top, and its height.
	const CLOSEST_BASELINES = [10, 25] as const;
	const CLOSEST_HEIGHT = 30;
	// Widths of a character in each label font, in pixels, generous so labels never touch.
	const SANS_11 = 6.2;
	const MONO_11 = 6.8;
	const MONO_12 = 7.4;
	// The trend arrow's own slot beside the altitude, so the altitude never moves when it changes.
	const ARROW_SLOT = 12;
	// An arrow points along its line as the screen shows it, judged over this far ahead.
	const ARROW_LOOK_AHEAD_M = 200;

	// Positions on screen change whenever the map moves, so reading one follows its moves.
	// The cleanup keeps the map it subscribed to, since the prop reads as undefined once the
	// page that passed it is gone.
	const followMoves = createSubscriber((update) => {
		const subscribed = map;
		subscribed.on('move', update);
		return () => subscribed.off('move', update);
	});

	function screen(): ScreenProjector {
		followMoves();
		return projector();
	}

	const placed = $derived.by(() => {
		const project = screen();
		return aircraft.map((each) => {
			const { position, altitudeFt, headingDeg } = each.marker;
			const point = project(position, altitudeFt);
			const ahead =
				headingDeg === null
					? null
					: project(pointAhead(position, headingDeg, ARROW_LOOK_AHEAD_M), altitudeFt);
			return {
				...each,
				point,
				turnDeg: ahead === null ? null : screenHeadingDeg(point, ahead),
				// The event's own aircraft is labelled to the left, every other to the right.
				side: each.aircraft.role === 'advisory' ? -1 : 1
			};
		});
	});
	// The place the label last took, so it stays there while that place stays clear. A plain
	// variable, not state: reading it must not make the label depend on itself.
	let closestPlace: number | undefined;
	const closestLabel = $derived.by(() => {
		if (closest === null) return null;
		const project = screen();
		const [first, second] = closest.line.map(([lon, lat, altitudeFt]) =>
			project([lon, lat], altitudeFt)
		);
		if (first === undefined || second === undefined) return null;
		const size = {
			width: Math.max(
				`Closest approach ${closest.time}`.length * SANS_11,
				closest.values.length * MONO_12
			),
			height: CLOSEST_HEIGHT
		};
		const { box, place } = closestApproachLabel(
			[first, second],
			size,
			[...placed.flatMap(aircraftBoxes), ...covered],
			LABEL_GAP,
			closestPlace
		);
		closestPlace = place;
		return { x: (box.left + box.right) / 2, y: box.top };
	});

	/** The boxes an aircraft's marker and its label cover on screen. */
	function aircraftBoxes({ aircraft: plane, marker, point, side }: (typeof placed)[number]): Box[] {
		const width = Math.max(
			nameOf(plane).length * MONO_12,
			altitudeLabel(marker).length * MONO_11 + ARROW_SLOT
		);
		const near = point.x + side * LEADER_START;
		const far = point.x + side * (LEADER_END.x + 4 + width);
		return [
			{
				left: point.x - MARKER_RADIUS,
				top: point.y - MARKER_RADIUS,
				right: point.x + MARKER_RADIUS,
				bottom: point.y + MARKER_RADIUS
			},
			{
				left: Math.min(near, far),
				top: point.y + LEADER_END.y - 18,
				right: Math.max(near, far),
				bottom: point.y + LEADER_END.y + 15
			}
		];
	}
</script>

<svg class="pointer-events-none absolute inset-0 size-full overflow-visible" aria-hidden="true">
	{#if closest !== null && closestLabel !== null}
		<g transform="translate({closestLabel.x},{closestLabel.y})" text-anchor="middle" class="halo">
			<text y={CLOSEST_BASELINES[0]} class="fill-ink-soft text-[11px]">
				Closest approach {closest.time}
			</text>
			<text y={CLOSEST_BASELINES[1]} class="fill-foreground font-mono text-xs font-semibold">
				{closest.values}
			</text>
		</g>
	{/if}
	{#each placed as { aircraft: plane, marker, point, side, turnDeg } (plane.address)}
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
			{#if turnDeg === null}
				<circle r="3.5" class={ROLE_FILL[plane.role]} />
			{:else}
				<!-- The arrow is drawn pointing down the screen, so it turns half a circle past the
					way its line runs on screen. -->
				<path
					d="M0,7 L-5.5,-5 L0,-2.5 L5.5,-5 Z"
					transform="rotate({turnDeg + 180})"
					class={ROLE_FILL[plane.role]}
				/>
			{/if}
			<g
				transform="translate({side * (LEADER_END.x + 4)},{LEADER_END.y - 4})"
				text-anchor={side < 0 ? 'end' : 'start'}
				class="halo font-mono"
			>
				<text class="{ROLE_FILL[plane.role]} text-xs font-semibold">{nameOf(plane)}</text>
				<text x={side < 0 ? -ARROW_SLOT : 0} y="15" class="fill-muted-foreground text-[11px]">
					{altitudeLabel(marker)}
				</text>
				<text
					x={side < 0 ? -ARROW_SLOT + 2 : altitudeLabel(marker).length * MONO_11 + 2}
					y="15"
					text-anchor="start"
					class="fill-muted-foreground text-[11px]"
				>
					{trendArrow(marker)}
				</text>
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
