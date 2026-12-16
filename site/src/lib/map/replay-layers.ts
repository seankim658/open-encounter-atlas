/**
 * The replay drawn on the map: each aircraft's track, flown and still to
 * fly, and the closest approach line. Aircraft markers and labels are drawn
 * over the map in the site's own fonts, so they are not here.
 */

import type { Feature, FeatureCollection, Geometry } from 'geojson';
import type {
	ExpressionSpecification,
	GeoJSONSource,
	GeoJSONSourceSpecification,
	LayerSpecification,
	Map as MapLibreMap
} from 'maplibre-gl';
import type { EventView, Role } from '#lib/replay/event-view.js';
import type { Bounds, LineSet, LngLat, MapTrack, Position } from '#lib/replay/map-track.js';
import type { TrackEdge } from '#lib/replay/track-edges.js';
import type { MapPalette } from './map-style';

export const TRACKS_SOURCE = 'replay-tracks';
export const CLOSEST_APPROACH_SOURCE = 'replay-closest-approach';
export const FRAME_SOURCE = 'replay-frame';
export const EDGES_SOURCE = 'replay-track-edges';
/** The sources the main map draws the replay from, filled in as it plays. */
export const REPLAY_SOURCES = [TRACKS_SOURCE, CLOSEST_APPROACH_SOURCE, EDGES_SOURCE] as const;

type Part = 'flown' | 'ahead';

interface TrackProperties {
	role: Role;
	part: Part;
	/** Draws the event's own aircraft above its threat, and both above nearby traffic. */
	order: number;
}

const ROLE_ORDER: Record<Role, number> = { nearby: 0, threat: 1, advisory: 2 };
const AHEAD_OPACITY = 0.35;

/** Return empty GeoJSON sources for SOURCE_IDS, filled in as the replay plays. */
export function emptySources(
	sourceIds: readonly string[]
): Record<string, GeoJSONSourceSpecification> {
	return Object.fromEntries(
		sourceIds.map((id) => [id, { type: 'geojson', data: collection([]) }] as const)
	);
}

/** Replace the features of MAP's GeoJSON source SOURCE_ID, reporting a failure to apply them. */
export function showFeatures(map: MapLibreMap, sourceId: string, data: FeatureCollection): void {
	map
		.getSource<GeoJSONSource>(sourceId)
		?.setData(data)
		.catch((error: unknown) => {
			console.error(`the map could not draw ${sourceId}`, error);
		});
}

/** Show or hide every layer MAP draws from the replay's sources, as the 3D view draws its own. */
export function setReplayLayersVisible(map: MapLibreMap, visible: boolean): void {
	const sources: readonly string[] = REPLAY_SOURCES;
	for (const layer of map.getStyle().layers) {
		if ('source' in layer && sources.includes(layer.source)) {
			map.setLayoutProperty(layer.id, 'visibility', visible ? 'visible' : 'none');
		}
	}
}

/** Return every clipped aircraft's track at NOW, split into the part flown and the part to fly. */
export function trackFeatures(
	view: Pick<EventView, 'aircraft'>,
	tracks: ReadonlyMap<string, MapTrack>,
	now: number
): FeatureCollection<Geometry, TrackProperties> {
	const features = view.aircraft.flatMap((aircraft) => {
		const lines = tracks.get(aircraft.address)?.linesAt(now);
		if (lines === undefined) return [];
		const order = ROLE_ORDER[aircraft.role];
		return [
			...lineSetFeatures(lines.ahead, { role: aircraft.role, part: 'ahead', order }),
			...lineSetFeatures(lines.flown, { role: aircraft.role, part: 'flown', order })
		];
	});
	return collection(features.sort((a, b) => a.properties.order - b.properties.order));
}

/** Return the closest approach line on the ground, with a point at each end, or nothing without one. */
export function closestApproachFeatures(
	line: readonly [LngLat | Position, LngLat | Position] | null
): FeatureCollection {
	if (line === null) return collection([]);
	const [from, to] = line.map(([lon, lat]) => [lon, lat]);
	if (from === undefined || to === undefined) return collection([]);
	return collection([
		feature({ type: 'LineString', coordinates: [from, to] }, {}),
		feature({ type: 'Point', coordinates: from }, {}),
		feature({ type: 'Point', coordinates: to }, {})
	]);
}

/** Return a point at each place where an aircraft's track data begins or ends inside its clip. */
export function edgeFeatures(
	view: Pick<EventView, 'aircraft'>,
	edges: readonly TrackEdge[]
): FeatureCollection {
	const roles = new Map(view.aircraft.map((aircraft) => [aircraft.address, aircraft.role]));
	return collection(
		edges.map((edge) =>
			feature(
				{ type: 'Point', coordinates: [edge.lon, edge.lat] },
				{ role: roles.get(edge.address) ?? 'nearby' }
			)
		)
	);
}

/** Return the outline of BOUNDS, which the overview inset draws round the main map's view. */
export function frameFeatures(bounds: Bounds | null): FeatureCollection {
	if (bounds === null) return collection([]);
	const [[west, south], [east, north]] = bounds;
	const ring = [
		[west, south],
		[east, south],
		[east, north],
		[west, north],
		[west, south]
	];
	return collection([feature({ type: 'Polygon', coordinates: [ring] }, {})]);
}

/** Return the layers that draw the tracks and closest approach on the main map. */
export function replayLayers(palette: MapPalette): LayerSpecification[] {
	const colour = roleColour(palette);
	return [
		lineLayer('tracks-ahead', 'ahead', { colour, width: 1.5, opacity: AHEAD_OPACITY }),
		dotLayer('track-dots-ahead', 'ahead', { colour, radius: 1.5, opacity: AHEAD_OPACITY }),
		lineLayer('tracks-flown', 'flown', { colour, width: 2.5, opacity: 1 }),
		dotLayer('track-dots-flown', 'flown', { colour, radius: 2, opacity: 1 }),
		{
			id: 'track-edges',
			type: 'circle',
			source: EDGES_SOURCE,
			paint: {
				'circle-radius': 4.5,
				'circle-color': palette.card,
				'circle-stroke-color': colour,
				'circle-stroke-width': 2
			}
		},
		{
			id: 'closest-approach-line',
			type: 'line',
			source: CLOSEST_APPROACH_SOURCE,
			filter: ['==', ['geometry-type'], 'LineString'],
			paint: { 'line-color': palette.foreground, 'line-width': 1.5 }
		},
		{
			id: 'closest-approach-ends',
			type: 'circle',
			source: CLOSEST_APPROACH_SOURCE,
			filter: ['==', ['geometry-type'], 'Point'],
			paint: {
				'circle-radius': 4,
				'circle-color': palette.card,
				'circle-stroke-color': palette.foreground,
				'circle-stroke-width': 1.5
			}
		}
	];
}

/** Return the layers that draw the whole tracks and the main map's frame on the overview inset. */
export function insetLayers(palette: MapPalette): LayerSpecification[] {
	return [
		lineLayer('inset-tracks', 'flown', { colour: roleColour(palette), width: 1.25, opacity: 1 }),
		{
			id: 'inset-frame',
			type: 'line',
			source: FRAME_SOURCE,
			paint: { 'line-color': palette.foreground, 'line-width': 1.25 }
		}
	];
}

interface Stroke {
	colour: ExpressionSpecification;
	width: number;
	opacity: number;
}

function lineLayer(id: string, part: Part, stroke: Stroke): LayerSpecification {
	return {
		id,
		type: 'line',
		source: TRACKS_SOURCE,
		filter: ['all', ['==', ['geometry-type'], 'LineString'], ['==', ['get', 'part'], part]],
		layout: { 'line-join': 'round', 'line-cap': 'round', 'line-sort-key': ['get', 'order'] },
		paint: {
			'line-color': stroke.colour,
			'line-width': stroke.width,
			'line-opacity': stroke.opacity
		}
	};
}

function dotLayer(
	id: string,
	part: Part,
	dot: { colour: ExpressionSpecification; radius: number; opacity: number }
): LayerSpecification {
	return {
		id,
		type: 'circle',
		source: TRACKS_SOURCE,
		filter: ['all', ['==', ['geometry-type'], 'Point'], ['==', ['get', 'part'], part]],
		layout: { 'circle-sort-key': ['get', 'order'] },
		paint: {
			'circle-color': dot.colour,
			'circle-radius': dot.radius,
			'circle-opacity': dot.opacity
		}
	};
}

function roleColour(palette: MapPalette): ExpressionSpecification {
	return [
		'match',
		['get', 'role'],
		'advisory',
		palette.advisory,
		'threat',
		palette.threat,
		palette.nearby
	];
}

function lineSetFeatures(
	set: LineSet,
	properties: TrackProperties
): Feature<Geometry, TrackProperties>[] {
	return [
		...set.lines.map((line) =>
			feature({ type: 'LineString', coordinates: line.map((point) => [...point]) }, properties)
		),
		...set.dots.map((dot) => feature({ type: 'Point', coordinates: [...dot] }, properties))
	];
}

function feature<P>(geometry: Geometry, properties: P): Feature<Geometry, P> {
	return { type: 'Feature', geometry, properties };
}

function collection<P>(features: Feature<Geometry, P>[]): FeatureCollection<Geometry, P> {
	return { type: 'FeatureCollection', features };
}
