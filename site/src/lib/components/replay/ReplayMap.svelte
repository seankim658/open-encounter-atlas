<script lang="ts">
	import { PUBLIC_BASEMAP_URL } from '$app/env/public';
	import type { Map as MapLibreMap, StyleSpecification } from 'maplibre-gl';
	import { untrack, type Snippet } from 'svelte';
	import { MediaQuery } from 'svelte/reactivity';
	import * as ToggleGroup from '#lib/components/ui/toggle-group/index.js';
	import type { DetectionConfig } from '#lib/data/detection-config.js';
	import { utcClock } from '#lib/format.js';
	import { basemapBaseUrl, fetchBasemap, type Basemap } from '#lib/map/basemap.js';
	import { glyphsUrl, loadMapLibre, type MapLibre } from '#lib/map/maplibre.js';
	import { basemapStyle, type MapPalette } from '#lib/map/map-style.js';
	import { readPalette } from '#lib/map/palette.js';
	import {
		CLOSEST_APPROACH_SOURCE,
		closestApproachFeatures,
		EDGES_SOURCE,
		edgeFeatures,
		emptySources,
		replayLayers,
		showFeatures,
		TRACKS_SOURCE,
		trackFeatures
	} from '#lib/map/replay-layers.js';
	import { nameOf, type EventView } from '#lib/replay/event-view.js';
	import {
		closestApproachLine,
		combinedBounds,
		DEFAULT_NM_PER_PIXEL,
		followedAddress,
		followedPosition,
		type FollowTarget,
		zoomForScale
	} from '#lib/replay/map-scene.js';
	import { MapTrack, type Bounds, type LngLat } from '#lib/replay/map-track.js';
	import { CoveredBoxes } from '#lib/replay/covered-boxes.svelte.js';
	import { closestApproachValues } from '#lib/replay/readouts.js';
	import type { ReplayState } from '#lib/replay/replay-state.svelte.js';
	import type { TrackEdge } from '#lib/replay/track-edges.js';
	import type { Track } from '#lib/replay/track.js';
	import InsetMap from './InsetMap.svelte';
	import MapOverlay from './MapOverlay.svelte';

	let {
		replay,
		view,
		tracks,
		edges,
		config,
		dataBase,
		fill = false,
		inset = {},
		covered = new CoveredBoxes(),
		leading,
		trailing
	}: {
		replay: ReplayState;
		view: EventView;
		tracks: ReadonlyMap<string, Track>;
		edges: readonly TrackEdge[];
		config: DetectionConfig;
		dataBase: URL;
		/** Fill the element the map is placed in, as the full-screen view does, rather than a card. */
		fill?: boolean;
		/** Pixels at each side of the map that panels cover, kept clear of what the map centres. */
		inset?: { bottom?: number; right?: number };
		/** Boxes of controls and panels laid over the map, which its labels keep clear of. */
		covered?: CoveredBoxes;
		/** Buttons shown before the follow buttons. */
		leading?: Snippet;
		/** Buttons shown after the follow buttons. */
		trailing?: Snippet;
	} = $props();

	const ATTRIBUTION = 'Data: adsb.lol contributors, ODbL';
	// The map's own controls, which its labels keep clear of like the buttons laid over it.
	const MAP_CORNERS = '.maplibregl-ctrl-top-left, .maplibregl-ctrl-bottom-left';
	const cornerCovers: (() => void)[] = [];
	// The map's buttons sit this far in from its edge, or from a panel covering its right side.
	const CONTROLS_MARGIN = 12;
	// The map never zooms in past the point where a street fills the screen.
	const MAX_ZOOM = 16;
	// With no drawn point at all, the map shows the contiguous United States.
	const NO_TRACKS = { centre: [-98.5, 39.5] as LngLat, zoom: 3 };

	let container: HTMLDivElement | undefined = $state();
	let map: MapLibreMap | undefined = $state.raw();
	let maplibre: MapLibre | undefined = $state.raw();
	let baseStyle: StyleSpecification | undefined = $state.raw();
	let palette: MapPalette | undefined = $state.raw();
	let problem: string | null = $state(null);
	let basemapMissing = $state(false);
	// The aircraft the map keeps at its centre, or null once the visitor has panned away.
	let followed: FollowTarget | null = $state('advisory');
	// Gliding to the followed aircraft, before keeping it at the centre.
	let gliding = $state(false);
	let shownBounds: Bounds | null = $state.raw(null);

	const wide = new MediaQuery('min-width: 1024px');
	// On a phone the map's buttons sit at its bottom, by the thumb and above the sheet.
	const phone = new MediaQuery('max-width: 639px');
	// The full-screen view has the sidebar and dock for this, so it leaves the inset out.
	const showInset = $derived(wide.current && !fill);
	const reducedMotion = new MediaQuery('prefers-reduced-motion: reduce');
	const threatAddress = $derived(followedAddress(view, 'threat'));
	const canFollowThreat = $derived(threatAddress !== undefined && tracks.has(threatAddress));
	const targets: FollowTarget[] = $derived(canFollowThreat ? ['advisory', 'threat'] : ['advisory']);
	const FOLLOW_LABELS: Record<FollowTarget, string> = {
		advisory: 'Follow advisory',
		threat: 'Follow threat'
	};
	// Each frame of the glide covers this share of the distance left, about half a second.
	const GLIDE_SHARE = 0.2;
	const GLIDE_DONE_PX = 1;
	const limit = $derived(config.ra.cpa_max_gap_seconds);
	const mapTracks = $derived(
		new Map([...tracks].map(([address, track]) => [address, new MapTrack(track, limit)]))
	);
	const markers = $derived(
		view.aircraft.flatMap((aircraft) => {
			const marker = mapTracks.get(aircraft.address)?.markerAt(replay.now) ?? null;
			return marker === null ? [] : [{ aircraft, marker }];
		})
	);
	const closest = $derived.by(() => {
		const line = closestApproachLine(view, tracks);
		const values = closestApproachValues(view.event);
		if (line === null || values === null || view.event.cpa_utc === null) return null;
		return { line, time: utcClock(view.event.cpa_utc), values };
	});

	$effect(() => {
		const element = container;
		if (element === undefined) return;
		let cancelled = false;
		let created: MapLibreMap | undefined;
		void untrack(() => createMap(element)).then((made) => {
			if (cancelled) made?.remove();
			else created = made;
		});
		return () => {
			cancelled = true;
			for (const uncover of cornerCovers.splice(0)) uncover();
			created?.remove();
			map = undefined;
		};
	});

	// Draw the tracks at the moment shown, and keep the followed aircraft at the centre.
	$effect(() => {
		const now = replay.now;
		if (map === undefined) return;
		showFeatures(map, TRACKS_SOURCE, trackFeatures(view, mapTracks, now));
		const centre =
			followed === null || gliding ? null : followedPosition(view, mapTracks, now, followed);
		if (centre !== null) map.jumpTo({ center: [centre[0], centre[1]] });
	});

	$effect(() => {
		if (map === undefined) return;
		showFeatures(map, CLOSEST_APPROACH_SOURCE, closestApproachFeatures(closest?.line ?? null));
		showFeatures(map, EDGES_SOURCE, edgeFeatures(view, edges));
	});

	// Playing counts as using the map, so a folding attribution folds then too.
	$effect(() => {
		if (map === undefined || !replay.playing) return;
		map
			.getContainer()
			.querySelector('.maplibregl-ctrl-attrib.maplibregl-compact')
			?.classList.remove('maplibregl-compact-show');
	});

	// What the map centres on sits in the part no panel covers, and its own controls stay above it.
	$effect(() => {
		map?.setPadding({ top: 0, right: inset.right ?? 0, bottom: inset.bottom ?? 0, left: 0 });
	});

	// Zooming while following keeps the aircraft at the centre rather than under the pointer.
	$effect(() => {
		const around = followed !== null ? ({ around: 'center' } as const) : undefined;
		map?.scrollZoom.enable(around);
		map?.touchZoomRotate.enable(around);
	});

	async function createMap(element: HTMLDivElement): Promise<MapLibreMap | undefined> {
		const colours = readPalette(element);
		let library: MapLibre;
		try {
			library = await loadMapLibre();
		} catch (error) {
			console.error(error);
			problem = 'The map could not be loaded. Reload the page to try again.';
			return undefined;
		}
		const style = basemapStyle(await loadBasemap(), glyphsUrl(new URL(location.href)), colours);
		let made: MapLibreMap;
		try {
			made = new library.Map({
				container: element,
				style: {
					...style,
					sources: {
						...style.sources,
						...emptySources([TRACKS_SOURCE, CLOSEST_APPROACH_SOURCE, EDGES_SOURCE])
					},
					layers: [...style.layers, ...replayLayers(colours)]
				},
				...startingView(),
				maxZoom: MAX_ZOOM,
				attributionControl: false,
				dragRotate: false,
				pitchWithRotate: false,
				touchPitch: false
			});
		} catch (error) {
			console.error(error);
			problem = 'This browser cannot draw the map, which needs WebGL.';
			return undefined;
		}
		made.touchZoomRotate.disableRotation();
		made.keyboard.disableRotation();
		// The attribution sits at the top, where nothing else is laid over the map, and the scale
		// at the bottom, lifted above any panel there.
		// On a phone it shows in full at first and folds into an info button once the map is used.
		made.addControl(
			new library.AttributionControl({ compact: phone.current, customAttribution: ATTRIBUTION }),
			'top-left'
		);
		made.addControl(new library.ScaleControl({ unit: 'nautical', maxWidth: 120 }), 'bottom-left');
		watch(made);
		made.on('load', () => {
			for (const corner of made.getContainer().querySelectorAll<HTMLElement>(MAP_CORNERS)) {
				cornerCovers.push(covered.cover(corner));
			}
			maplibre = library;
			baseStyle = style;
			palette = colours;
			map = made;
		});
		return made;
	}

	function watch(made: MapLibreMap): void {
		made.on('move', () => {
			const bounds = made.getBounds();
			shownBounds = [
				[bounds.getWest(), bounds.getSouth()],
				[bounds.getEast(), bounds.getNorth()]
			];
		});
		made.on('dragstart', (event) => {
			// A drag by the visitor, not one the map makes itself, stops following.
			if (event.originalEvent !== undefined) {
				followed = null;
				gliding = false;
			}
		});
	}

	/**
	 * Follow TARGET, gliding to it over a few frames first. Each frame aims at
	 * where the aircraft is then, so the glide ends on it even while the
	 * replay plays.
	 */
	function follow(target: FollowTarget): void {
		followed = target;
		if (reducedMotion.current) return;
		gliding = true;
		const glide = (): void => {
			if (!gliding || followed !== target || map === undefined) return;
			const position = followedPosition(view, mapTracks, replay.now, target);
			const here = map.project(map.getCenter());
			const there = position === null ? here : map.project([position[0], position[1]]);
			const [dx, dy] = [there.x - here.x, there.y - here.y];
			if (Math.hypot(dx, dy) <= GLIDE_DONE_PX) {
				gliding = false;
				return;
			}
			map.jumpTo({ center: map.unproject([here.x + dx * GLIDE_SHARE, here.y + dy * GLIDE_SHARE]) });
			requestAnimationFrame(glide);
		};
		requestAnimationFrame(glide);
	}

	async function loadBasemap(): Promise<Basemap | null> {
		try {
			return await fetchBasemap(fetch, basemapBaseUrl(PUBLIC_BASEMAP_URL, dataBase));
		} catch (error) {
			console.error(error);
			basemapMissing = true;
			return null;
		}
	}

	function followedName(target: FollowTarget): string {
		const address = followedAddress(view, target);
		const aircraft = view.aircraft.find((each) => each.address === address);
		return aircraft === undefined ? (address ?? '') : nameOf(aircraft);
	}

	function startingView(): { center: [number, number]; zoom: number } {
		const centre =
			followedPosition(view, mapTracks, replay.now, 'advisory') ??
			centreOf(combinedBounds([...mapTracks.values()].map((track) => track.bounds)));
		if (centre === null) {
			return { center: [...NO_TRACKS.centre], zoom: NO_TRACKS.zoom };
		}
		return { center: [centre[0], centre[1]], zoom: zoomForScale(DEFAULT_NM_PER_PIXEL, centre[1]) };
	}

	function centreOf(bounds: Bounds | null): LngLat | null {
		if (bounds === null) return null;
		return [(bounds[0][0] + bounds[1][0]) / 2, (bounds[0][1] + bounds[1][1]) / 2];
	}
</script>

<!-- On a page, the map is as tall as the window allows while leaving room
	above it for the header and headline, and below it for the scrubber, so both
	are seen together without scrolling. -->
<section
	{@attach covered.frame}
	aria-label="Map of the aircraft tracks"
	style:--map-inset-bottom="{inset.bottom ?? 0}px"
	class={[
		'theme-light relative overflow-hidden bg-ground',
		fill
			? 'size-full'
			: 'h-[clamp(260px,calc(100dvh-480px),380px)] rounded-lg border border-border sm:h-[clamp(320px,calc(100dvh-340px),640px)]'
	]}
>
	{#if problem === null}
		<div bind:this={container} class="size-full"></div>
		{#if map === undefined}
			<p class="absolute inset-0 grid place-items-center text-sm text-muted-foreground">
				Loading the map…
			</p>
		{:else}
			<MapOverlay {map} aircraft={markers} {closest} covered={covered.all} />
			<!-- Below the attribution, clear of the closest-approach label and the buttons. -->
			<div
				class={[
					'pointer-events-none absolute top-14 right-3 left-3 flex flex-col items-start gap-1.5',
					showInset && 'sm:right-[174px]',
					fill && 'sm:right-[440px]'
				]}
			>
				{#if basemapMissing}
					<p
						{@attach covered.cover}
						class="m-0 rounded-md bg-card/90 px-2 py-1 text-xs text-ink-soft"
					>
						The basemap could not be loaded, so the tracks are drawn without the ground.
					</p>
				{/if}
			</div>
			<div
				{@attach covered.cover}
				class={[
					'absolute flex items-center gap-2 motion-safe:transition-[right,bottom] motion-safe:duration-200',
					fill && !phone.current && 'top-3'
				]}
				style:right="{(inset.right ?? 0) + CONTROLS_MARGIN}px"
				style:bottom={fill && !phone.current
					? undefined
					: `${String((inset.bottom ?? 0) + CONTROLS_MARGIN)}px`}
			>
				{@render leading?.()}
				<ToggleGroup.Root
					type="single"
					variant="outline"
					size="sm"
					aria-label="Keep an aircraft at the centre of the map"
					class="shadow-md"
					value={followed ?? ''}
					onValueChange={(value: string) => {
						if (value === 'advisory' || value === 'threat') follow(value);
						else followed = null;
					}}
				>
					{#each targets as target (target)}
						<ToggleGroup.Item
							value={target}
							aria-label="{FOLLOW_LABELS[target]} aircraft, {followedName(target)}"
							class={[
								'bg-card whitespace-nowrap data-[state=on]:bg-selected data-[state=on]:text-selected-foreground',
								phone.current ? 'h-8 px-2.5 text-[13px]' : 'h-9 px-3 text-sm'
							]}
						>
							{FOLLOW_LABELS[target]}
						</ToggleGroup.Item>
					{/each}
				</ToggleGroup.Root>
				{@render trailing?.()}
			</div>
			{#if showInset && maplibre && baseStyle && palette}
				<InsetMap
					{maplibre}
					{baseStyle}
					{palette}
					{view}
					tracks={mapTracks}
					frame={shownBounds}
					cover={covered.cover}
				/>
			{/if}
		{/if}
	{:else}
		<p class="absolute inset-0 grid place-items-center p-6 text-center text-sm text-ink-soft">
			{problem}
		</p>
	{/if}
</section>
