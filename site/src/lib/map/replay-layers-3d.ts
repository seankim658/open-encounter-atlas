/**
 * The 3D view's layers, drawn by deck.gl into the replay map's own canvas,
 * so the tracks share the map's camera and its tiles lie under them.
 *
 * This module and deck.gl load only when a visitor first switches to 3D.
 */

import { WebMercatorViewport, type Layer } from '@deck.gl/core';
import { LineLayer, PathLayer, ScatterplotLayer } from '@deck.gl/layers';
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

// Matches the flat map's lines, so switching view changes only the height.
const STROKE: Record<Part, { widthPx: number; opacity: number }> = {
	flown: { widthPx: 2.5, opacity: 1 },
	ahead: { widthPx: 1.5, opacity: 0.35 }
};
const DOT_RADIUS_PX: Record<Part, number> = { flown: 2, ahead: 1.5 };
const UPRIGHT_OPACITY: Record<Part, number> = { flown: 0.4, ahead: 0.18 };
const SHADOW = { widthPx: 1.5, opacity: 0.25 };
// Matches the flat map's closest approach and track edge marks.
const CLOSEST = { widthPx: 1.5, endRadiusPx: 4, endStrokePx: 1.5 };
const EDGE = { radiusPx: 4.5, strokePx: 2 };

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
	const shadow = rgba(palette.foreground, SHADOW.opacity);
	return [
		new PathLayer<Shadow>({
			id: 'shadows-3d',
			data: frame.shadows,
			getPath: (each) => each.path.map(copy),
			getColor: shadow,
			getWidth: SHADOW.widthPx,
			widthUnits: 'pixels',
			jointRounded: true
		}),
		new LineLayer<Upright>({
			id: 'uprights-3d',
			data: frame.uprights,
			getSourcePosition: (each) => copy(each.top),
			getTargetPosition: (each) => copy(each.foot),
			getColor: (each) => colour(each.role, UPRIGHT_OPACITY[each.part]),
			getWidth: 0.75,
			widthUnits: 'pixels'
		}),
		new PathLayer<ScenePath>({
			id: 'tracks-3d',
			data: frame.paths,
			getPath: (each) => each.path.map(copy),
			getColor: (each) => colour(each.role, STROKE[each.part].opacity),
			getWidth: (each) => STROKE[each.part].widthPx,
			widthUnits: 'pixels',
			jointRounded: true,
			capRounded: true
		}),
		new ScatterplotLayer<SceneDot>({
			id: 'track-dots-3d',
			data: frame.dots,
			getPosition: (each) => copy(each.position),
			getFillColor: (each) => colour(each.role, STROKE[each.part].opacity),
			getRadius: (each) => DOT_RADIUS_PX[each.part],
			radiusUnits: 'pixels'
		})
	];
}

function markLayers(frame: SceneFrame, palette: MapPalette): Layer[] {
	const colour = roleColours(palette);
	const ink = rgba(palette.foreground, 1);
	const card = rgba(palette.card, 1);
	const ends = frame.closest === null ? [] : [...frame.closest];
	return [
		new LineLayer<readonly [Point3d, Point3d]>({
			id: 'closest-approach-3d',
			data: frame.closest === null ? [] : [frame.closest],
			getSourcePosition: (line) => copy(line[0]),
			getTargetPosition: (line) => copy(line[1]),
			getColor: ink,
			getWidth: CLOSEST.widthPx,
			widthUnits: 'pixels'
		}),
		new ScatterplotLayer<Point3d>({
			id: 'closest-approach-ends-3d',
			data: ends,
			getPosition: copy,
			getFillColor: card,
			getLineColor: ink,
			getRadius: CLOSEST.endRadiusPx,
			radiusUnits: 'pixels',
			stroked: true,
			getLineWidth: CLOSEST.endStrokePx,
			lineWidthUnits: 'pixels'
		}),
		new ScatterplotLayer<EdgeRing>({
			id: 'track-edges-3d',
			data: frame.edges,
			getPosition: (each) => copy(each.position),
			getFillColor: card,
			getLineColor: (each) => colour(each.role, 1),
			getRadius: EDGE.radiusPx,
			radiusUnits: 'pixels',
			stroked: true,
			getLineWidth: EDGE.strokePx,
			lineWidthUnits: 'pixels'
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
