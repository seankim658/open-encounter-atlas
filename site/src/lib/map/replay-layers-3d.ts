/**
 * The 3D view's layers, drawn by deck.gl into the replay map's own canvas,
 * so the tracks share the map's camera and its tiles lie under them.
 *
 * This module and deck.gl load only when a visitor first switches to 3D.
 */

import type { Layer } from '@deck.gl/core';
import { LineLayer, PathLayer, ScatterplotLayer } from '@deck.gl/layers';
import { MapLibreOverlay } from '@deck.gl/maplibre';
import type { Role } from '#lib/replay/event-view.js';
import type {
	Part,
	SceneDot,
	SceneFrame,
	ScenePath,
	Shadow,
	Upright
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

/** Return an overlay that draws deck.gl layers into the map's canvas, interleaved with its own. */
export function createOverlay(): MapLibreOverlay {
	return new MapLibreOverlay({ interleaved: true, layers: [] });
}

/** Return the layers that draw FRAME in PALETTE's colours. */
export function sceneLayers(frame: SceneFrame, palette: MapPalette): Layer[] {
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

function roleColours(palette: MapPalette): (role: Role, opacity: number) => Rgba {
	const hex: Record<Role, string> = {
		advisory: palette.advisory,
		threat: palette.threat,
		nearby: palette.nearby
	};
	return (role, opacity) => rgba(hex[role], opacity);
}

// deck.gl takes positions as mutable arrays.
function copy(point: readonly [number, number, number]): [number, number, number] {
	return [point[0], point[1], point[2]];
}
