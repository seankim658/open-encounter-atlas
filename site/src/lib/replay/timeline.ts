/**
 * The replay's timeline: what time it shows, which stretch of the clip the
 * scrubber spans, and the moments a reader can jump between.
 *
 * Times are milliseconds since the epoch, as the published files give them.
 */

import type { ClipRow } from '#lib/data/published-columns.js';
import { duration } from '#lib/format.js';
import type { EventView } from './event-view';
import type { Track } from './track';

/** How far either side of its centre the scrubber's default window reaches. */
export const FOCUS_HALF_WIDTH_MS = 120_000;
export const SPEEDS = [1, 4, 16] as const;
export type Speed = (typeof SPEEDS)[number];
export type RangeMode = 'focus' | 'clip';

export interface Span {
	start: number;
	end: number;
}

/** One advisory message on the timeline, above the scrubber for the event's own aircraft. */
export interface Mark {
	time: number;
	address: string;
	advisory: string;
	own: boolean;
}

export interface Jump {
	label: string;
	time: number;
	kind: 'advisory' | 'closest';
}

export type KeyAction =
	| { kind: 'step'; seconds: number }
	| { kind: 'mark'; direction: -1 | 1 }
	| { kind: 'edge'; edge: 'start' | 'end' }
	| { kind: 'toggle' };

const MS = 1000;
const CLEAR_OF_CONFLICT = 'Clear of Conflict';

/** Return the span of every point in CLIPS, or null when there are none. */
export function clipSpan(clips: readonly ClipRow[]): Span | null {
	if (clips.length === 0) {
		return null;
	}
	let start = Infinity;
	let end = -Infinity;
	for (const clip of clips) {
		start = Math.min(start, clip.time_utc);
		end = Math.max(end, clip.time_utc);
	}
	return { start, end };
}

/** The moment the default window centres on: the closest approach, or the first message without one. */
export function focusCentre(view: EventView): number {
	return view.event.cpa_utc ?? view.event.start_utc;
}

/** How far in from an edge the moment lands when the window moves to follow it: a tenth of it. */
const FOLLOW_MARGIN_MS = FOCUS_HALF_WIDTH_MS / 5;

/**
 * Return the stretch of CLIP the scrubber first spans at NOW. The whole clip,
 * or four minutes about CENTRE. When NOW lies outside those four minutes, the
 * window starts a little before NOW instead, so playing runs forward into it.
 */
export function initialWindow(now: number, mode: RangeMode, clip: Span, centre: number): Span {
	if (mode === 'clip' || clip.end - clip.start <= 2 * FOCUS_HALF_WIDTH_MS) {
		return { ...clip };
	}
	const about = within(clip, centre - FOCUS_HALF_WIDTH_MS);
	return now >= about.start && now <= about.end ? about : within(clip, now - FOLLOW_MARGIN_MS);
}

/**
 * Return the stretch of CLIP the scrubber spans once the moment is NOW,
 * starting from CURRENT. The window stays where it is while NOW lies inside
 * it, so dragging the thumb moves the thumb and never the timeline. When NOW
 * leaves it, the window moves to put NOW a little in from the edge it
 * crossed, so playing pages through the clip instead of sliding under a
 * fixed thumb. The window never reaches past the clip.
 */
export function followWindow(current: Span, now: number, clip: Span): Span {
	if (now >= current.start && now <= current.end) {
		return current;
	}
	const width = current.end - current.start;
	const start = now > current.end ? now - FOLLOW_MARGIN_MS : now - width + FOLLOW_MARGIN_MS;
	return within(clip, start, width);
}

/** Return the window of WIDTH from START, moved as little as needed to lie inside CLIP. */
function within(clip: Span, start: number, width = 2 * FOCUS_HALF_WIDTH_MS): Span {
	const clamped = Math.min(Math.max(start, clip.start), clip.end - width);
	return { start: clamped, end: clamped + width };
}

/** Return the replay's advisory messages as marks, in time order. */
export function marksOf(view: EventView): Mark[] {
	return view.advisories.map((message) => ({
		time: message.time_utc,
		address: message.address,
		advisory: message.advisory,
		own: message.event_key === view.event.event_key
	}));
}

/** Return the moments the jump buttons offer: the first advisory, the closest approach and Clear of Conflict. */
export function jumpsOf(view: EventView): Jump[] {
	const jumps: Jump[] = [{ label: 'First advisory', time: view.event.start_utc, kind: 'advisory' }];
	if (view.event.cpa_utc !== null) {
		jumps.push({ label: 'Closest approach', time: view.event.cpa_utc, kind: 'closest' });
	}
	const clear = marksOf(view).find((mark) => mark.own && mark.advisory === CLEAR_OF_CONFLICT);
	if (clear !== undefined) {
		jumps.push({ label: CLEAR_OF_CONFLICT, time: clear.time, kind: 'advisory' });
	}
	return jumps.sort((a, b) => a.time - b.time);
}

/** Return the time of the mark before or after NOW, or undefined at either end. */
export function adjacentMark(
	marks: readonly Mark[],
	now: number,
	direction: -1 | 1
): number | undefined {
	const times = marks.map((mark) => mark.time);
	if (direction === 1) {
		return times.find((time) => time > now);
	}
	return times.filter((time) => time < now).at(-1);
}

/**
 * Return the mark drawn nearest POINTER_X, or undefined when none is within
 * REACH pixels. TO_X places a time on the same axis as the pointer.
 */
export function markNear(
	marks: readonly Mark[],
	pointerX: number,
	toX: (time: number) => number,
	reach: number
): Mark | undefined {
	let nearest: Mark | undefined;
	let nearestDistance = Infinity;
	for (const mark of marks) {
		const distance = Math.abs(toX(mark.time) - pointerX);
		if (distance < nearestDistance) {
			nearest = mark;
			nearestDistance = distance;
		}
	}
	return nearestDistance <= reach ? nearest : undefined;
}

/** Return what a key pressed on the scrubber does, or undefined to leave it to the browser. */
export function keyAction(key: string, shiftKey: boolean): KeyAction | undefined {
	switch (key) {
		case 'ArrowLeft':
		case 'ArrowDown':
			return { kind: 'step', seconds: shiftKey ? -10 : -1 };
		case 'ArrowRight':
		case 'ArrowUp':
			return { kind: 'step', seconds: shiftKey ? 10 : 1 };
		case 'PageUp':
			return { kind: 'mark', direction: -1 };
		case 'PageDown':
			return { kind: 'mark', direction: 1 };
		case 'Home':
			return { kind: 'edge', edge: 'start' };
		case 'End':
			return { kind: 'edge', edge: 'end' };
		case ' ':
			return { kind: 'toggle' };
		default:
			return undefined;
	}
}

/** Return NOW moved on by ELAPSED real milliseconds at SPEED, stopping at the clip's end. */
export function advance(
	now: number,
	elapsed: number,
	speed: Speed,
	clip: Span
): { now: number; ended: boolean } {
	const next = now + elapsed * speed;
	return next >= clip.end ? { now: clip.end, ended: true } : { now: next, ended: false };
}

/** Return NOW kept inside CLIP. */
export function clamp(now: number, clip: Span): number {
	return Math.min(Math.max(now, clip.start), clip.end);
}

/** Say where NOW sits against the closest approach, or the first advisory without one. */
export function relativeLabel(now: number, view: EventView): string {
	const anchor = view.event.cpa_utc ?? view.event.start_utc;
	const name = view.event.cpa_utc === null ? 'the first advisory' : 'closest approach';
	const seconds = Math.round((now - anchor) / MS);
	if (seconds === 0) {
		return `at ${name}`;
	}
	return `${duration(Math.abs(seconds))} ${seconds < 0 ? 'before' : 'after'} ${name}`;
}

/**
 * Return the stretches inside WINDOW where any of TRACKS has no line drawn
 * between two of its runs, so the scrubber can show them as gaps.
 */
export function gapsOf(tracks: readonly Track[], window: Span, maxGapSeconds: number): Span[] {
	const gaps: Span[] = [];
	for (const track of tracks) {
		const runs = track.runs(maxGapSeconds);
		for (let index = 1; index < runs.length; index++) {
			const before = runs[index - 1]?.at(-1);
			const after = runs[index]?.[0];
			if (before === undefined || after === undefined) continue;
			const start = Math.max(before.time_utc, window.start);
			const end = Math.min(after.time_utc, window.end);
			if (start < end) gaps.push({ start, end });
		}
	}
	return mergeSpans(gaps);
}

function mergeSpans(spans: Span[]): Span[] {
	const merged: Span[] = [];
	for (const span of [...spans].sort((a, b) => a.start - b.start)) {
		const last = merged.at(-1);
		if (last !== undefined && span.start <= last.end) {
			last.end = Math.max(last.end, span.end);
		} else {
			merged.push({ ...span });
		}
	}
	return merged;
}
