/**
 * Whether the replay map shows 2D or 3D, and the switch between them.
 *
 * In 3D the map may be tilted and turned, and deck.gl draws the tracks at
 * their altitude in place of the flat track layers. deck.gl loads the first
 * time a visitor switches, so 2D replays never download it.
 */

import type { Map as MapLibreMap } from 'maplibre-gl';
import type { SceneFrame } from '#lib/replay/scene-3d.js';
import type { MapPalette } from './map-style';
import { setReplayLayersVisible } from './replay-layers';

export type Dimension = '2d' | '3d';
type Layers3d = typeof import('./replay-layers-3d');
type Overlay = ReturnType<Layers3d['createOverlay']>;

/** The tilt 3D opens at and Reset view returns to, in degrees from looking straight down. */
export const TILT_3D_DEG = 50;
/** The steepest tilt allowed, so the horizon never fills the view. */
export const MAX_TILT_DEG = 60;
const TURN_MS = 400;

let loading: Promise<Layers3d> | undefined;

function loadLayers3d(): Promise<Layers3d> {
	loading ??= import('./replay-layers-3d').catch((error: unknown) => {
		// Let a later switch try again.
		loading = undefined;
		throw error;
	});
	return loading;
}

export class View3d {
	dimension: Dimension = $state('2d');
	/** Loading deck.gl, after the switch to 3D and before the tracks are drawn. */
	loading = $state(false);
	problem: string | null = $state(null);
	#layers: Layers3d | undefined;
	// Counts switches, so a switch made while deck.gl loads wins over the one that loaded it.
	#switches = 0;
	#overlay: Overlay | undefined;
	readonly #reducedMotion: () => boolean;

	/** Switch views, moving the camera at once when REDUCED_MOTION says so. */
	constructor(reducedMotion: () => boolean) {
		this.#reducedMotion = reducedMotion;
	}

	/** Show MAP in 3D, loading deck.gl the first time. */
	async enter(map: MapLibreMap): Promise<void> {
		const switchedAt = ++this.#switches;
		this.dimension = '3d';
		this.problem = null;
		if (this.#layers === undefined) {
			this.loading = true;
			try {
				this.#layers = await loadLayers3d();
			} catch (error) {
				console.error(error);
				this.problem = 'The 3D view could not be loaded. Reload the page to try again.';
				this.dimension = '2d';
				return;
			} finally {
				this.loading = false;
			}
		}
		if (switchedAt !== this.#switches) return;
		this.#overlay ??= this.#attach(map, this.#layers);
		setReplayLayersVisible(map, false);
		allowTurning(map, true);
		map.easeTo({ pitch: TILT_3D_DEG, duration: this.#duration() });
	}

	/** Show MAP flat and north up again. */
	leave(map: MapLibreMap): void {
		this.#switches++;
		this.dimension = '2d';
		this.#overlay?.setProps({ layers: [] });
		setReplayLayersVisible(map, true);
		allowTurning(map, false);
		map.easeTo({ pitch: 0, bearing: 0, duration: this.#duration() });
	}

	/** Turn MAP north up at the tilt 3D opens at. */
	reset(map: MapLibreMap): void {
		map.easeTo({ pitch: TILT_3D_DEG, bearing: 0, duration: this.#duration() });
	}

	/** Draw FRAME in PALETTE's colours, while 3D is shown. */
	draw(frame: SceneFrame, palette: MapPalette): void {
		if (this.dimension !== '3d' || this.#layers === undefined) return;
		this.#overlay?.setProps({ layers: this.#layers.sceneLayers(frame, palette) });
	}

	/** Forget the map's overlay and view, for when the map is removed, which removes the overlay. */
	forget(): void {
		this.#switches++;
		this.#overlay = undefined;
		this.dimension = '2d';
		this.loading = false;
	}

	#attach(map: MapLibreMap, layers: Layers3d): Overlay {
		const overlay = layers.createOverlay();
		map.addControl(overlay);
		return overlay;
	}

	#duration(): number {
		return this.#reducedMotion() ? 0 : TURN_MS;
	}
}

/** Let the visitor tilt and turn MAP, or keep it flat and north up. */
function allowTurning(map: MapLibreMap, allow: boolean): void {
	const handlers = [map.dragRotate, map.touchPitch];
	for (const handler of handlers) {
		if (allow) handler.enable();
		else handler.disable();
	}
	if (allow) {
		map.touchZoomRotate.enableRotation();
		map.keyboard.enableRotation();
	} else {
		map.touchZoomRotate.disableRotation();
		map.keyboard.disableRotation();
	}
}
