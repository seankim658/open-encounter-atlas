/**
 * A camera move between two views, frame by frame. MapLibre eases a
 * map's centre height only over terrain, so the 3D view moves the camera
 * itself to bring the height along with the tilt.
 */

import type { LngLat } from '#lib/replay/map-track.js';

export interface Camera {
	center: LngLat;
	/** The height of the centre drawn above the ground, in metres. */
	elevation: number;
	pitch: number;
	bearing: number;
}

/** Return the camera SHARE of the way from FROM to TO, turning the short way round. */
export function cameraBetween(from: Camera, to: Camera, share: number): Camera {
	const between = (a: number, b: number): number => a + (b - a) * share;
	const turn = ((((to.bearing - from.bearing) % 360) + 540) % 360) - 180;
	return {
		center: [between(from.center[0], to.center[0]), between(from.center[1], to.center[1])],
		elevation: between(from.elevation, to.elevation),
		pitch: between(from.pitch, to.pitch),
		bearing: from.bearing + turn * share
	};
}

/** Return how far along a move is at TIME_SHARE of its time, quick at first and gentle at the end. */
export function easeOut(timeShare: number): number {
	return 1 - (1 - timeShare) ** 3;
}
