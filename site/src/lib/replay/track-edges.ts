/**
 * Where an aircraft's track begins after its replay's clip begins, or ends
 * before the clip ends.
 *
 * A receiver can first hear an aircraft partway through an encounter, or
 * lose it before the end, so its track appears or vanishes mid-replay. The
 * replay marks those places, so a reader sees that the data stops there and
 * not that the aircraft did.
 */

import type { Span } from './timeline';
import type { Track } from './track';

export type EdgeSide = 'start' | 'end';

export interface TrackEdge {
	address: string;
	side: EdgeSide;
	/** When the track's data begins or ends, in milliseconds. */
	time: number;
	lat: number;
	lon: number;
	altitudeFt: number;
}

/**
 * Return where each of TRACKS begins or ends more than TOLERANCE_MS inside
 * CLIP. A track that begins or ends within that of the clip's own edges is
 * not marked, since the clip is cut there.
 */
export function trackEdges(
	tracks: ReadonlyMap<string, Track>,
	clip: Span,
	toleranceMs: number
): TrackEdge[] {
	const edges: TrackEdge[] = [];
	for (const [address, track] of tracks) {
		const { start, end } = track;
		if (start !== null && start - clip.start > toleranceMs) {
			edges.push(edgeAt(address, 'start', track, start));
		}
		if (end !== null && clip.end - end > toleranceMs) {
			edges.push(edgeAt(address, 'end', track, end));
		}
	}
	return edges;
}

function edgeAt(address: string, side: EdgeSide, track: Track, time: number): TrackEdge {
	const fix = track.fixAt(time);
	if (fix === null) {
		throw new RangeError(`a track must have a position at its own ${side}, ${String(time)}`);
	}
	return { address, side, time, lat: fix.lat, lon: fix.lon, altitudeFt: fix.altitudeFt };
}
