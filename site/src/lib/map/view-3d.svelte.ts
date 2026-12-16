/**
 * Whether the replay map shows 2D or 3D, and the switch between them.
 *
 * In 3D the map may be tilted and turned, and deck.gl draws the tracks at
 * their altitude in place of the flat track layers. deck.gl loads the first
 * time a visitor switches, so 2D replays never download it.
 */

import type { Map as MapLibreMap, MapMovementEvent } from 'maplibre-gl';
import { cameraBetween, easeOut, type Camera } from './camera-turn';
import type { ScreenProjector } from '#lib/replay/map-scene.js';
import type { SceneFrame } from '#lib/replay/scene-3d.js';
import type { MapPalette } from './map-style';
import { setReplayLayersVisible } from './replay-layers';

export type Dimension = '2d' | '3d';

/** Where the camera turns to look: a point and its height drawn above the ground, in metres. */
export interface Aim {
	center: readonly [number, number];
	elevation: number;
}
type Layers3d = typeof import('./replay-layers-3d');
type Overlay = ReturnType<Layers3d['createOverlay']>;

/** The tilt 3D opens at and Reset view returns to, in degrees from looking straight down. */
export const TILT_3D_DEG = 50;
/**
 * The steepest tilt allowed, close to looking along the ground. The map centres on a followed
 * aircraft at its drawn height, so the camera stays above it however far it tilts.
 */
export const MAX_TILT_DEG = 85;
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
	/** Turning the camera into or out of 3D, which moving the map would cut short. */
	turning = $state(false);
	problem: string | null = $state(null);
	#layers: Layers3d | undefined;
	// Counts switches, so a switch made while deck.gl loads wins over the one that loaded it.
	#switches = 0;
	// The camera turn under way, which a later turn, or the visitor, takes over from.
	#turns = 0;
	#activeTurn: number | null = null;
	#overlay: Overlay | undefined;
	readonly #reducedMotion: () => boolean;

	/** Switch views, moving the camera at once when REDUCED_MOTION says so. */
	constructor(reducedMotion: () => boolean) {
		this.#reducedMotion = reducedMotion;
	}

	/** Show MAP in 3D, loading deck.gl the first time, turning to AIM once loaded when given. */
	async enter(map: MapLibreMap, aim: () => Aim | null): Promise<void> {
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
		this.#turn(map, { pitch: TILT_3D_DEG }, aim());
	}

	/** Show MAP flat and north up again, turning to AIM when given. */
	leave(map: MapLibreMap, aim: Aim | null): void {
		this.#switches++;
		this.dimension = '2d';
		this.#overlay?.setProps({ layers: [] });
		setReplayLayersVisible(map, true);
		allowTurning(map, false);
		this.#turn(map, { pitch: 0, bearing: 0 }, aim ?? { center: centreOf(map), elevation: 0 });
	}

	/** Turn MAP north up at the tilt 3D opens at. */
	reset(map: MapLibreMap): void {
		this.#turn(map, { pitch: TILT_3D_DEG, bearing: 0 }, null);
	}

	/** Return how MAP places points on screen in 3D now, or null until deck.gl has loaded. */
	projector(map: MapLibreMap): ScreenProjector | null {
		return this.#layers?.screenProjector(map) ?? null;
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
		this.turning = false;
		this.#activeTurn = null;
	}

	#turn(map: MapLibreMap, view: { pitch: number; bearing?: number }, aim: Aim | null): void {
		const turn = ++this.#turns;
		const from = cameraOf(map);
		const to: Camera = {
			center: aim?.center ?? from.center,
			elevation: aim?.elevation ?? from.elevation,
			pitch: view.pitch,
			bearing: view.bearing ?? from.bearing
		};
		const duration = this.#duration();
		this.#activeTurn = turn;
		this.turning = true;
		const stop = (): void => {
			map.off('movestart', interrupted);
			if (this.#activeTurn !== turn) return;
			this.#activeTurn = null;
			this.turning = false;
		};
		// A drag, zoom or turn by the visitor takes over from the camera's own turn.
		const interrupted = (event: MapMovementEvent): void => {
			if (event.originalEvent !== undefined) stop();
		};
		map.on('movestart', interrupted);
		const started = performance.now();
		const step = (time: number): void => {
			if (this.#activeTurn !== turn) {
				map.off('movestart', interrupted);
				return;
			}
			const timeShare = duration === 0 ? 1 : Math.min(1, (time - started) / duration);
			jumpTo(map, cameraBetween(from, to, easeOut(timeShare)));
			if (timeShare < 1) requestAnimationFrame(step);
			else stop();
		};
		requestAnimationFrame(step);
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

function centreOf(map: MapLibreMap): [number, number] {
	const { lng, lat } = map.getCenter();
	return [lng, lat];
}

function cameraOf(map: MapLibreMap): Camera {
	return {
		center: centreOf(map),
		elevation: map.getCenterElevation(),
		pitch: map.getPitch(),
		bearing: map.getBearing()
	};
}

function jumpTo(map: MapLibreMap, camera: Camera): void {
	map.jumpTo({
		center: [camera.center[0], camera.center[1]],
		elevation: camera.elevation,
		pitch: camera.pitch,
		bearing: camera.bearing
	});
}
