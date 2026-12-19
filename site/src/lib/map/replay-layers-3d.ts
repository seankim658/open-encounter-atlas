/**
 * The 3D view's layers, drawn by deck.gl into the replay map's own canvas,
 * so the tracks share the map's camera and its tiles lie under them.
 *
 * This module and deck.gl load only when a visitor first switches to 3D.
 */

import { LayerExtension, WebMercatorViewport, type Layer } from '@deck.gl/core';
import { PathLayer, ScatterplotLayer } from '@deck.gl/layers';
import { MapLibreOverlay } from '@deck.gl/maplibre';
import type { Map as MapLibreMap } from 'maplibre-gl';
import type { Role } from '#lib/replay/event-view.js';
import type { ScreenProjector } from '#lib/replay/map-scene.js';
import {
	heightDrawnM,
	type EdgeRing,
	type Part,
	type Point3d,
	type SceneDot,
	type SceneFrame,
	type ScenePath,
	type Shadow,
	type Upright
} from '#lib/replay/scene-3d.js';
import { rgba, type Rgba } from './colour';
import type { MapPalette } from './map-style';

// Lines face the camera, so a track keeps its width however steeply it is seen, and each sits
// on a pale casing that keeps it clear of the basemap under it.
const STROKE: Record<Part, { widthPx: number; opacity: number }> = {
	flown: { widthPx: 3.5, opacity: 1 },
	ahead: { widthPx: 2, opacity: 0.55 }
};
// A narrow casing keeps the 25 ft steps of a reported altitude from looking larger than they are.
const CASING_PX = 1.5;
const CASING_OPACITY: Record<Part, number> = { flown: 0.9, ahead: 0.6 };
const DOT_RADIUS_PX: Record<Part, number> = { flown: 3, ahead: 2.5 };
const DOT_OUTLINE_PX = 1.5;
// Each aircraft's shadow and uprights take its colour, so they read as its own.
const UPRIGHT = { widthPx: 1, opacity: { flown: 0.5, ahead: 0.25 } satisfies Record<Part, number> };
const SHADOW = { widthPx: 2, opacity: 0.35 };
// Discs and the closest-approach line face the camera, so they stay round and even however the
// map is tilted.
const CLOSEST = { widthPx: 2, endRadiusPx: 6, endStrokePx: 2 };
const EDGE = { radiusPx: 6, strokePx: 2.5 };
// Lines, their casings and the discs draw in order without a depth test, since a casing and its
// line lie at the same depth and would otherwise break each other up.
const IN_DRAWING_ORDER = { depthCompare: 'always', depthWriteEnabled: false } as const;

/**
 * Keep camera-facing discs at their pixel size wherever they are.
 *
 * deck.gl sizes a camera-facing disc for the distance the camera is aimed
 * at, so a disc nearer the camera is drawn larger. Stretched heights put
 * tracks far nearer the camera than the ground it is aimed at. Paths
 * already correct for this, and this does the same for discs.
 */
class FixedPixelSize extends LayerExtension {
	static override extensionName = 'FixedPixelSize';

	override getShaders(): { inject: Record<string, string> } {
		// The disc's centre is already in gl_Position when its size is filtered.
		return {
			inject: { 'vs:DECKGL_FILTER_SIZE': 'size.xy *= gl_Position.w / project.focalDistance;' }
		};
	}
}

const FIXED_PIXEL_SIZE = [new FixedPixelSize()];

/** Return an overlay that draws deck.gl layers into the map's canvas, interleaved with its own. */
export function createOverlay(): MapLibreOverlay {
	return new MapLibreOverlay({ interleaved: true, layers: [] });
}

/**
 * Return a projector that places points on MAP's screen as the overlay
 * draws them, heights stretched, from the camera MAP shows now. It reads
 * only MAP's public camera, as the overlay does.
 */
export function screenProjector(map: MapLibreMap): ScreenProjector {
	const { lng, lat } = map.getCenter();
	const container = map.getContainer();
	const viewport = new WebMercatorViewport({
		width: container.clientWidth,
		height: container.clientHeight,
		longitude: lng,
		latitude: lat,
		zoom: map.getZoom(),
		pitch: map.getPitch(),
		bearing: map.getBearing(),
		padding: map.getPadding(),
		// The camera looks at a centre raised to the followed aircraft, as the overlay's does.
		position: [0, 0, map.getCenterElevation()]
	});
	return (position, altitudeFt) => {
		const [x = NaN, y = NaN] = viewport.project([
			position[0],
			position[1],
			heightDrawnM(altitudeFt)
		]);
		return { x, y };
	};
}

/** Return the layers that draw FRAME in PALETTE's colours. */
export function sceneLayers(frame: SceneFrame, palette: MapPalette): Layer[] {
	return [...trackLayers(frame, palette), ...markLayers(frame, palette)];
}

function trackLayers(frame: SceneFrame, palette: MapPalette): Layer[] {
	const colour = roleColours(palette);
	const casing = (part: Part): Rgba => rgba(palette.card, CASING_OPACITY[part]);
	return [
		new PathLayer<Shadow>({
			id: 'shadows-3d',
			data: frame.shadows,
			getPath: (each) => each.path.map(copy),
			getColor: (each) => colour(each.role, SHADOW.opacity),
			getWidth: SHADOW.widthPx,
			widthUnits: 'pixels',
			jointRounded: true
		}),
		new PathLayer<Upright>({
			id: 'uprights-3d',
			data: frame.uprights,
			getPath: (each) => [copy(each.top), copy(each.foot)],
			getColor: (each) => colour(each.role, UPRIGHT.opacity[each.part]),
			getWidth: UPRIGHT.widthPx,
			widthUnits: 'pixels',
			billboard: true
		}),
		new PathLayer<ScenePath>({
			id: 'track-casings-3d',
			parameters: IN_DRAWING_ORDER,
			data: frame.paths,
			getPath: (each) => each.path.map(copy),
			getColor: (each) => casing(each.part),
			getWidth: (each) => STROKE[each.part].widthPx + 2 * CASING_PX,
			widthUnits: 'pixels',
			billboard: true,
			jointRounded: true,
			capRounded: true
		}),
		new PathLayer<ScenePath>({
			id: 'tracks-3d',
			parameters: IN_DRAWING_ORDER,
			data: frame.paths,
			getPath: (each) => each.path.map(copy),
			getColor: (each) => colour(each.role, STROKE[each.part].opacity),
			getWidth: (each) => STROKE[each.part].widthPx,
			widthUnits: 'pixels',
			billboard: true,
			jointRounded: true,
			capRounded: true
		}),
		new ScatterplotLayer<SceneDot>({
			id: 'track-dots-3d',
			parameters: IN_DRAWING_ORDER,
			data: frame.dots,
			getPosition: (each) => copy(each.position),
			getFillColor: (each) => colour(each.role, STROKE[each.part].opacity),
			getLineColor: (each) => casing(each.part),
			getRadius: (each) => DOT_RADIUS_PX[each.part],
			radiusUnits: 'pixels',
			stroked: true,
			getLineWidth: DOT_OUTLINE_PX,
			lineWidthUnits: 'pixels',
			billboard: true,
			extensions: FIXED_PIXEL_SIZE
		})
	];
}

function markLayers(frame: SceneFrame, palette: MapPalette): Layer[] {
	const colour = roleColours(palette);
	const ink = rgba(palette.foreground, 1);
	const card = rgba(palette.card, 1);
	const ends = frame.closest === null ? [] : [...frame.closest];
	return [
		new PathLayer<readonly [Point3d, Point3d]>({
			id: 'closest-approach-casing-3d',
			parameters: IN_DRAWING_ORDER,
			data: frame.closest === null ? [] : [frame.closest],
			getPath: (line) => [copy(line[0]), copy(line[1])],
			getColor: card,
			getWidth: CLOSEST.widthPx + 2 * CASING_PX,
			widthUnits: 'pixels',
			billboard: true
		}),
		new PathLayer<readonly [Point3d, Point3d]>({
			id: 'closest-approach-3d',
			parameters: IN_DRAWING_ORDER,
			data: frame.closest === null ? [] : [frame.closest],
			getPath: (line) => [copy(line[0]), copy(line[1])],
			getColor: ink,
			getWidth: CLOSEST.widthPx,
			widthUnits: 'pixels',
			billboard: true
		}),
		new ScatterplotLayer<Point3d>({
			id: 'closest-approach-ends-3d',
			parameters: IN_DRAWING_ORDER,
			data: ends,
			getPosition: copy,
			getFillColor: card,
			getLineColor: ink,
			getRadius: CLOSEST.endRadiusPx,
			radiusUnits: 'pixels',
			stroked: true,
			getLineWidth: CLOSEST.endStrokePx,
			lineWidthUnits: 'pixels',
			billboard: true,
			extensions: FIXED_PIXEL_SIZE
		}),
		new ScatterplotLayer<EdgeRing>({
			id: 'track-edges-3d',
			parameters: IN_DRAWING_ORDER,
			data: frame.edges,
			getPosition: (each) => copy(each.position),
			getFillColor: card,
			getLineColor: (each) => colour(each.role, 1),
			getRadius: EDGE.radiusPx,
			radiusUnits: 'pixels',
			stroked: true,
			getLineWidth: EDGE.strokePx,
			lineWidthUnits: 'pixels',
			billboard: true,
			extensions: FIXED_PIXEL_SIZE
		})
	];
}

function roleColours(palette: MapPalette): (role: Role, opacity: number) => Rgba {
	const hex: Record<Role, string> = {
		advisory: palette.advisory,
		threat: palette.threat,
		nearby: palette.nearby
	};
	return (role, opacity) => rgba(hex[role], opacity);
}

// deck.gl takes positions as mutable arrays.
function copy(point: Point3d): [number, number, number] {
	return [point[0], point[1], point[2]];
}
