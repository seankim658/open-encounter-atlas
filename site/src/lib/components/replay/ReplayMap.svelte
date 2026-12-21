<script lang="ts">
	import { PUBLIC_BASEMAP_URL } from '$app/env/public';
	import type { Map as MapLibreMap, StyleSpecification } from 'maplibre-gl';
	import Compass from '@lucide/svelte/icons/compass';
	import { untrack, type Snippet } from 'svelte';
	import { MediaQuery } from 'svelte/reactivity';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as ToggleGroup from '#lib/components/ui/toggle-group/index.js';
	import type { DetectionConfig } from '#lib/data/detection-config.js';
	import { utcClock } from '#lib/format.js';
	import { basemapBaseUrl, fetchBasemap, type Basemap } from '#lib/map/basemap.js';
	import { glyphsUrl, loadMapLibre, type MapLibre } from '#lib/map/maplibre.js';
	import { mapCredits } from '#lib/map/credits.js';
	import { FollowBreak } from '#lib/map/follow-break.js';
	import { basemapStyle, type MapPalette } from '#lib/map/map-style.js';
	import { readPalette } from '#lib/map/palette.js';
	import {
		CLOSEST_APPROACH_SOURCE,
		closestApproachFeatures,
		EDGES_SOURCE,
		edgeFeatures,
		emptySources,
		REPLAY_SOURCES,
		replayLayers,
		showFeatures,
		TRACKS_SOURCE,
		trackFeatures
	} from '#lib/map/replay-layers.js';
	import { MAX_TILT_DEG, View3d, type Aim, type Dimension } from '#lib/map/view-3d.svelte.js';
	import { nameOf, type EventView } from '#lib/replay/event-view.js';
	import { distanceNm } from '#lib/replay/geometry.js';
	import {
		closestApproachLine,
		combinedBounds,
		DEFAULT_NM_PER_PIXEL,
		followedAddress,
		followedMarker,
		followedPosition,
		metresPerPixel,
		type FollowTarget,
		type ScreenProjector,
		zoomForScale
	} from '#lib/replay/map-scene.js';
	import { MapTrack, type Bounds, type LngLat } from '#lib/replay/map-track.js';
	import { CoveredBoxes } from '#lib/replay/covered-boxes.svelte.js';
	import { closestApproachValues } from '#lib/replay/readouts.js';
	import { heightDrawnM, Scene3d } from '#lib/replay/scene-3d.js';
	import type { ReplayState } from '#lib/replay/replay-state.svelte.js';
	import type { TrackEdge } from '#lib/replay/track-edges.js';
	import type { Track } from '#lib/replay/track.js';
	import InsetMap from './InsetMap.svelte';
	import MapCredits from './MapCredits.svelte';
	import MapOverlay from './MapOverlay.svelte';
	import { MAP_BUTTON } from './map-button';
	import StretchNote from './StretchNote.svelte';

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

	// The map's scale, which its labels keep clear of like the buttons laid over it.
	const MAP_CORNERS = '.maplibregl-ctrl-bottom-left';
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
	let basemapCredit: string | null = $state(null);
	// On a phone the credits fold away once the map is dragged or the replay plays.
	let creditsOpen = $state(true);
	let stretchOpen = $state(true);
	const followBreak = new FollowBreak();
	// The aircraft the map keeps at its centre, or null once the visitor has panned away.
	let followed: FollowTarget | null = $state('advisory');
	// Gliding to the followed aircraft, before keeping it at the centre.
	let gliding = $state(false);
	let shownBounds: Bounds | null = $state.raw(null);
	let buttonRowHeight = $state(0);

	const wide = new MediaQuery('min-width: 1024px');
	// On a phone the map's buttons sit at its bottom, by the thumb and above the sheet.
	const phone = new MediaQuery('max-width: 639px');
	// The full-screen view has the sidebar and dock for this, so it leaves the inset out.
	const showInset = $derived(wide.current && !fill);
	const reducedMotion = new MediaQuery('prefers-reduced-motion: reduce');
	const view3d = new View3d(() => reducedMotion.current);
	const is3d = $derived(view3d.dimension === '3d');
	// The map's buttons sit at its top in full screen on a wider screen, and at its bottom
	// otherwise. Reset view sits beside them on the side away from the map's edge, except on a
	// phone, where the row has no room and it sits at the top right.
	const buttonsAtTop = $derived(fill && !phone.current);
	// The scale sits clear of any panel over the map's bottom, and on a phone above the button row
	// too, which there reaches the map's left side.
	const scaleBottom = $derived(
		(inset.bottom ?? 0) + (phone.current ? CONTROLS_MARGIN + buttonRowHeight + CONTROLS_MARGIN : 0)
	);
	const DIMENSIONS: { value: Dimension; label: string; name: string }[] = [
		{ value: '2d', label: '2D', name: 'Flat map' },
		{ value: '3d', label: '3D', name: '3D view, heights stretched' }
	];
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
	const METRES_PER_NM = 1852;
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
	const scene3d = $derived(new Scene3d(view, mapTracks, { closest: closest?.line ?? null, edges }));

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
			view3d.forget();
			created?.remove();
			map = undefined;
		};
	});

	// Draw the tracks at the moment shown, and keep the followed aircraft at the centre.
	$effect(() => {
		const now = replay.now;
		if (map === undefined) return;
		showFeatures(map, TRACKS_SOURCE, trackFeatures(view, mapTracks, now));
		const aim = followed === null || gliding || view3d.turning ? null : followAim(followed, now);
		if (aim !== null) map.jumpTo({ center: [...aim.center], elevation: aim.elevation });
	});

	// Draw the tracks in 3D at the moment shown, once deck.gl has loaded.
	$effect(() => {
		const now = replay.now;
		if (map === undefined || palette === undefined || !is3d || view3d.loading) return;
		view3d.draw(scene3d.at(now), palette);
	});

	$effect(() => {
		if (map === undefined) return;
		showFeatures(map, CLOSEST_APPROACH_SOURCE, closestApproachFeatures(closest?.line ?? null));
		showFeatures(map, EDGES_SOURCE, edgeFeatures(view, edges));
	});

	$effect(() => {
		if (replay.playing) foldNotes();
	});

	// Each switch to 3D shows the whole stretch note again.
	$effect(() => {
		if (is3d) stretchOpen = true;
	});

	// What the map centres on sits in the part no panel covers, and its own controls stay above it.
	$effect(() => {
		map?.setPadding({ top: 0, right: inset.right ?? 0, bottom: inset.bottom ?? 0, left: 0 });
	});

	// Zooming while following keeps the aircraft at the centre rather than under the pointer. In 3D,
	// two fingers turn and zoom about the centre too. A point under them can be far off on a tilted
	// map, so turning about it swings the whole view away.
	$effect(() => {
		const around = followed !== null || is3d ? ({ around: 'center' } as const) : undefined;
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
		const basemap = await loadBasemap();
		basemapCredit = basemap?.attribution ?? null;
		const style = basemapStyle(basemap, glyphsUrl(new URL(location.href)), colours);
		let made: MapLibreMap;
		try {
			made = new library.Map({
				container: element,
				style: {
					...style,
					sources: {
						...style.sources,
						...emptySources(REPLAY_SOURCES)
					},
					layers: [...style.layers, ...replayLayers(colours)]
				},
				...startingView(),
				maxZoom: MAX_ZOOM,
				maxPitch: MAX_TILT_DEG,
				attributionControl: false,
				// Tilting and turning wait for the 3D view, which turns them on. Dragging with the
				// right button then tilts as well as turns.
				dragRotate: false,
				// In 3D the map centres on a followed aircraft at its drawn height, so it turns about
				// the aircraft and the camera always stays above it.
				centerClampedToGround: false,
				pitchWithRotate: true,
				touchPitch: false
			});
		} catch (error) {
			console.error(error);
			problem = 'This browser cannot draw the map, which needs WebGL.';
			return undefined;
		}
		made.touchZoomRotate.disableRotation();
		made.keyboard.disableRotation();
		// The scale sits at the bottom, lifted above any panel there. The credits are drawn by
		// the page at the top, where nothing else is laid over the map.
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

	/** Fold the notes over the map, as a phone does once the visitor plays or moves it. */
	function foldNotes(): void {
		creditsOpen = false;
		stretchOpen = false;
	}

	function watch(made: MapLibreMap): void {
		made.on('move', () => {
			const bounds = made.getBounds();
			shownBounds = [
				[bounds.getWest(), bounds.getSouth()],
				[bounds.getEast(), bounds.getNorth()]
			];
		});
		// A drag by the visitor, not one the map makes itself, stops following once it is a pan.
		made.on('dragstart', (event) => {
			if (event.originalEvent === undefined) return;
			gliding = false;
			foldNotes();
			if (followBreak.begins(event.originalEvent)) followed = null;
		});
		made.on('drag', (event) => {
			if (event.originalEvent !== undefined && followBreak.moves(event.originalEvent))
				followed = null;
		});
		made.on('dragend', () => {
			followBreak.ends();
		});
	}

	/**
	 * Return where the map looks to keep TARGET at the centre at NOW: the
	 * aircraft on the ground in 2D, and at its drawn height in 3D. Null when
	 * the aircraft is not drawn then.
	 */
	function followAim(
		target: FollowTarget,
		now: number,
		dimension: Dimension = view3d.dimension
	): Aim | null {
		const marker = followedMarker(view, mapTracks, now, target);
		if (marker === null) return null;
		return {
			center: marker.position,
			elevation: dimension === '3d' ? heightDrawnM(marker.altitudeFt) : 0
		};
	}

	/** Return how the map places points on screen now: flat, or in 3D once deck.gl has loaded. */
	function projector(): ScreenProjector {
		const shown = map;
		if (shown === undefined) return () => ({ x: NaN, y: NaN });
		const raised = is3d && !view3d.loading ? view3d.projector(shown) : null;
		return raised ?? ((position) => shown.project([position[0], position[1]]));
	}

	/**
	 * Follow TARGET, gliding to it over a few frames first. Each frame aims at
	 * where the aircraft is then, so the glide ends on it even while the
	 * replay plays.
	 */
	function follow(target: FollowTarget): void {
		followed = target;
		if (reducedMotion.current) {
			const aim = followAim(target, replay.now);
			if (aim !== null) map?.jumpTo({ center: [...aim.center], elevation: aim.elevation });
			return;
		}
		gliding = true;
		const glide = (): void => {
			if (!gliding || followed !== target || map === undefined) return;
			const aim = followAim(target, replay.now);
			const { lng, lat } = map.getCenter();
			const elevation = map.getCenterElevation();
			if (aim === null || closeEnough(map, [lng, lat], elevation, aim)) {
				gliding = false;
				return;
			}
			map.jumpTo({
				center: [
					lng + (aim.center[0] - lng) * GLIDE_SHARE,
					lat + (aim.center[1] - lat) * GLIDE_SHARE
				],
				elevation: elevation + (aim.elevation - elevation) * GLIDE_SHARE
			});
			requestAnimationFrame(glide);
		};
		requestAnimationFrame(glide);
	}

	// Whether the map's centre at CENTRE and ELEVATION lies within a pixel of AIM.
	function closeEnough(shown: MapLibreMap, centre: LngLat, elevation: number, aim: Aim): boolean {
		const pixelM = metresPerPixel(shown.getZoom(), centre[1]);
		const groundM = distanceNm(centre[1], centre[0], aim.center[1], aim.center[0]) * METRES_PER_NM;
		return Math.hypot(groundM, aim.elevation - elevation) <= GLIDE_DONE_PX * pixelM;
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

	function switchView(dimension: Dimension): void {
		if (map === undefined || dimension === view3d.dimension) return;
		if (dimension === '3d') {
			void view3d.enter(map, () =>
				followed === null ? null : followAim(followed, replay.now, '3d')
			);
		} else {
			view3d.leave(map, followed === null ? null : followAim(followed, replay.now, '2d'));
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
	style:--map-inset-bottom="{scaleBottom}px"
	class={[
		'theme-light relative overflow-hidden bg-ground',
		// One scale is wrong across a tilted view, where a pixel spans more ground further back.
		is3d && '[&_.maplibregl-ctrl-scale]:hidden',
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
			<MapOverlay {map} {projector} aircraft={markers} {closest} covered={covered.all} />
			<!-- Clear of the closest-approach label and the buttons. -->
			<div
				class={[
					'pointer-events-none absolute top-2.5 right-3 left-2.5 flex flex-col items-start gap-1.5',
					showInset && 'sm:right-[174px]',
					fill && 'sm:right-[440px]',
					phone.current && is3d && 'right-16'
				]}
			>
				<MapCredits
					credits={mapCredits(basemapCredit, phone.current)}
					foldable={phone.current}
					bind:open={creditsOpen}
					cover={covered.cover}
				/>
				{#if basemapMissing}
					<p
						{@attach covered.cover}
						class="m-0 rounded-md bg-card/90 px-2 py-1 text-xs text-ink-soft"
					>
						The basemap could not be loaded, so the tracks are drawn without the ground.
					</p>
				{/if}
				{#if is3d}
					<StretchNote
						loading={view3d.loading}
						foldable={phone.current}
						bind:open={stretchOpen}
						cover={covered.cover}
					/>
				{/if}
				{#if view3d.problem !== null}
					<p
						{@attach covered.cover}
						class="m-0 rounded-md bg-card/90 px-2 py-1 text-xs text-ink-soft"
						role="alert"
					>
						{view3d.problem}
					</p>
				{/if}
			</div>
			{#snippet resetView()}
				<Button
					variant="outline"
					class="{MAP_BUTTON} px-3"
					aria-label="Reset view: north up, standard tilt"
					onclick={() => {
						if (map !== undefined) view3d.reset(map);
					}}
				>
					<Compass />Reset view
				</Button>
			{/snippet}
			{#if is3d && phone.current}
				<Button
					variant="outline"
					size="icon"
					class="absolute top-2.5 right-3 size-11 rounded-full bg-card shadow-md"
					aria-label="Reset view: north up, standard tilt"
					onclick={() => {
						if (map !== undefined) view3d.reset(map);
					}}
				>
					<Compass class="size-5" />
				</Button>
			{/if}
			<div
				{@attach covered.cover}
				class={[
					'absolute flex flex-col items-end gap-2 motion-safe:transition-[right,bottom] motion-safe:duration-200',
					buttonsAtTop && 'top-3'
				]}
				style:right="{(inset.right ?? 0) + CONTROLS_MARGIN}px"
				style:bottom={buttonsAtTop
					? undefined
					: `${String((inset.bottom ?? 0) + CONTROLS_MARGIN)}px`}
			>
				{#if is3d && !buttonsAtTop && !phone.current}
					{@render resetView()}
				{/if}
				<div bind:offsetHeight={buttonRowHeight} class="flex items-center gap-2">
					{@render leading?.()}
					<ToggleGroup.Root
						type="single"
						variant="outline"
						size="sm"
						aria-label="Map view"
						class="shadow-md"
						value={view3d.dimension}
						onValueChange={(value: string) => {
							if (value === '2d' || value === '3d') switchView(value);
						}}
					>
						{#each DIMENSIONS as dimension (dimension.value)}
							<ToggleGroup.Item
								value={dimension.value}
								aria-label={dimension.name}
								class={[
									'bg-card data-[state=on]:bg-selected data-[state=on]:text-selected-foreground',
									phone.current ? 'h-8 min-w-10 px-2.5 text-[13px]' : 'h-9 min-w-11 px-3 text-sm'
								]}
							>
								{dimension.label}
							</ToggleGroup.Item>
						{/each}
					</ToggleGroup.Root>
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
				{#if is3d && buttonsAtTop}
					{@render resetView()}
				{/if}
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
