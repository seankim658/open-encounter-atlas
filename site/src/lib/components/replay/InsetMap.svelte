<script lang="ts">
	import type { Map as MapLibreMap, StyleSpecification } from 'maplibre-gl';
	import type { MapLibre } from '#lib/map/maplibre.js';
	import type { MapPalette } from '#lib/map/map-style.js';
	import {
		emptySources,
		FRAME_SOURCE,
		frameFeatures,
		insetLayers,
		showFeatures,
		TRACKS_SOURCE,
		trackFeatures
	} from '#lib/map/replay-layers.js';
	import type { Attachment } from 'svelte/attachments';
	import type { EventView } from '#lib/replay/event-view.js';
	import { combinedBounds } from '#lib/replay/map-scene.js';
	import type { Bounds, MapTrack } from '#lib/replay/map-track.js';

	let {
		maplibre,
		baseStyle,
		palette,
		view,
		tracks,
		frame,
		cover
	}: {
		maplibre: MapLibre;
		baseStyle: StyleSpecification;
		palette: MapPalette;
		view: EventView;
		tracks: ReadonlyMap<string, MapTrack>;
		/** The part of the ground the main map shows. */
		frame: Bounds | null;
		/** Records the box the inset covers on the main map. */
		cover: Attachment<HTMLElement>;
	} = $props();

	const PADDING_PX = 14;

	let container: HTMLDivElement | undefined = $state();
	let map: MapLibreMap | undefined = $state.raw();

	$effect(() => {
		if (container === undefined) return;
		const bounds = combinedBounds([...tracks.values()].map((track) => track.bounds));
		const inset = new maplibre.Map({
			container,
			style: insetStyle(),
			interactive: false,
			attributionControl: false,
			...(bounds === null
				? {}
				: {
						bounds: [bounds[0][0], bounds[0][1], bounds[1][0], bounds[1][1]],
						fitBoundsOptions: { padding: PADDING_PX }
					})
		});
		inset.on('load', () => {
			// The whole clip is drawn, as if every point had been flown.
			showFeatures(inset, TRACKS_SOURCE, trackFeatures(view, tracks, Number.POSITIVE_INFINITY));
			map = inset;
		});
		return () => {
			map = undefined;
			inset.remove();
		};
	});

	$effect(() => {
		if (map !== undefined) showFeatures(map, FRAME_SOURCE, frameFeatures(frame));
	});

	// Place names are too small to read at the inset's size, so it draws the ground alone.
	function insetStyle(): StyleSpecification {
		return {
			...baseStyle,
			sources: { ...baseStyle.sources, ...emptySources([TRACKS_SOURCE, FRAME_SOURCE]) },
			layers: [
				...baseStyle.layers.filter((layer) => layer.type !== 'symbol'),
				...insetLayers(palette)
			]
		};
	}
</script>

<figure
	{@attach cover}
	class="absolute top-3 right-3 m-0 w-[150px] overflow-hidden rounded-md border border-border bg-card shadow-sm"
>
	<div bind:this={container} class="h-[140px] w-full" aria-hidden="true"></div>
	<figcaption class="px-2 py-1 text-[11px] text-muted-foreground">Whole clip</figcaption>
</figure>
