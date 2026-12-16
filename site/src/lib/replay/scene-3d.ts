/**
 * The replay's tracks as the 3D view draws them: each aircraft's lines at
 * their barometric altitude, a shadow of each line on the ground, and an
 * upright from the line down to its shadow every ten seconds.
 *
 * Heights are stretched, since a few hundred feet beside miles of track
 * would not show at true scale. Ground distances stay true.
 */

import type { EventView, Role } from './event-view';
import type { LineSet, MapTrack, Position, TimedPosition } from './map-track';

/** How many times taller than true the 3D view draws heights. */
export const HEIGHT_STRETCH = 3;
const UPRIGHT_STEP_MS = 10_000;
const METRES_PER_FOOT = 0.3048;
const ROLE_ORDER: Record<Role, number> = { nearby: 0, threat: 1, advisory: 2 };

/** Longitude, latitude and the height drawn above the ground, in metres. */
export type Point3d = readonly [number, number, number];

export type Part = 'flown' | 'ahead';

export interface ScenePath {
	role: Role;
	part: Part;
	path: Point3d[];
}

export interface Shadow {
	role: Role;
	path: Point3d[];
}

export interface SceneDot {
	role: Role;
	part: Part;
	position: Point3d;
}

export interface Upright {
	role: Role;
	part: Part;
	top: Point3d;
	foot: Point3d;
}

/** What the 3D view draws at one moment, each list ordered so the event's own aircraft is last. */
export interface SceneFrame {
	paths: ScenePath[];
	dots: SceneDot[];
	shadows: Shadow[];
	uprights: Upright[];
}

interface Drawn {
	role: Role;
	track: MapTrack;
	shadows: Point3d[][];
	fixes: TimedPosition[];
}

/** Return the height the 3D view draws ALTITUDE_FT at, in metres. */
export function heightDrawnM(altitudeFt: number): number {
	return altitudeFt * METRES_PER_FOOT * HEIGHT_STRETCH;
}

export class Scene3d {
	readonly #drawn: readonly Drawn[];

	/** Draw the tracks of VIEW's aircraft, keyed by address in TRACKS. */
	constructor(view: Pick<EventView, 'aircraft'>, tracks: ReadonlyMap<string, MapTrack>) {
		this.#drawn = view.aircraft
			.flatMap((aircraft) => {
				const track = tracks.get(aircraft.address);
				if (track === undefined) return [];
				// Before the first point, every line is whole and still to fly.
				const whole = track.pathsAt(Number.NEGATIVE_INFINITY).ahead.lines;
				return [
					{
						role: aircraft.role,
						track,
						shadows: whole.map((line) => line.map(onGround)),
						fixes: track.fixesEvery(UPRIGHT_STEP_MS)
					}
				];
			})
			.sort((a, b) => ROLE_ORDER[a.role] - ROLE_ORDER[b.role]);
	}

	/** Return what the 3D view draws at NOW. */
	at(now: number): SceneFrame {
		const frame: SceneFrame = { paths: [], dots: [], shadows: [], uprights: [] };
		for (const { role, track, shadows, fixes } of this.#drawn) {
			const { flown, ahead } = track.pathsAt(now);
			addParts(frame, role, 'ahead', ahead);
			addParts(frame, role, 'flown', flown);
			frame.shadows.push(...shadows.map((path) => ({ role, path })));
			frame.uprights.push(
				...fixes.map((fix) => ({
					role,
					part: fix.time <= now ? ('flown' as const) : ('ahead' as const),
					top: raised(fix.position),
					foot: onGround(fix.position)
				}))
			);
		}
		return frame;
	}
}

function addParts(frame: SceneFrame, role: Role, part: Part, set: LineSet<Position>): void {
	frame.paths.push(...set.lines.map((line) => ({ role, part, path: line.map(raised) })));
	frame.dots.push(...set.dots.map((dot) => ({ role, part, position: raised(dot) })));
}

function raised([lon, lat, altitudeFt]: Position): Point3d {
	return [lon, lat, heightDrawnM(altitudeFt)];
}

function onGround([lon, lat]: Position): Point3d {
	return [lon, lat, 0];
}
