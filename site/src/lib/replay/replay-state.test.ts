import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ReplayState } from './replay-state.svelte';
import type { Mark } from './timeline';

const T0 = Date.parse('2026-11-29T01:58:34Z');
const CLIP = { start: T0 - 300_000, end: T0 + 300_000 };
const MARKS: Mark[] = [
	{ time: T0, address: 'a71aa5', advisory: 'Climb', own: true },
	{ time: T0 + 20_000, address: 'a71aa5', advisory: 'Clear of Conflict', own: true }
];

let frames: FrameRequestCallback[];

beforeEach(() => {
	frames = [];
	vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => frames.push(callback));
	vi.stubGlobal('cancelAnimationFrame', () => undefined);
});

afterEach(() => {
	vi.unstubAllGlobals();
});

function replay(start = T0): ReplayState {
	return new ReplayState(CLIP, MARKS, { start, centre: T0 });
}

/** Run the next animation frame at TIMESTAMP milliseconds. */
function frame(timestamp: number): void {
	const next = frames.shift();
	if (next === undefined) throw new Error('no frame was requested');
	next(timestamp);
}

describe('ReplayState', () => {
	it('starts paused at the given moment', () => {
		const state = replay();

		expect([state.now, state.playing, state.speed]).toEqual([T0, false, 4]);
	});

	it('plays at its speed by the real time between frames', () => {
		const state = replay();

		state.play();
		frame(1000);
		frame(1100);

		expect(state.now).toBe(T0 + 400);
	});

	it('stops at the end of the clip, and starts again from the beginning', () => {
		const state = replay(CLIP.end - 100);
		state.play();
		frame(0);
		frame(1000);

		expect([state.now, state.playing]).toEqual([CLIP.end, false]);
		state.play();
		expect(state.now).toBe(CLIP.start);
	});

	it('steps, jumps between marks and goes to either end from the keyboard', () => {
		const state = replay(T0 + 5000);

		state.apply({ kind: 'step', seconds: -10 });
		expect(state.now).toBe(T0 - 5000);
		state.apply({ kind: 'mark', direction: 1 });
		expect(state.now).toBe(T0);
		state.apply({ kind: 'edge', edge: 'end' });
		expect(state.now).toBe(CLIP.end);
	});

	it('never seeks outside the clip', () => {
		const state = replay();

		state.seek(CLIP.start - 60_000);

		expect(state.now).toBe(CLIP.start);
	});

	it('keeps its window while the moment moves inside it', () => {
		const state = new ReplayState(CLIP, [], { start: T0, centre: T0 });
		const before = state.window;

		state.seek(T0 + 100_000);
		state.seek(T0 - 100_000);

		expect(state.window).toEqual(before);
	});

	it('starts with a window that shows the start, even far from the centre', () => {
		const state = new ReplayState(CLIP, [], { start: T0, centre: T0 + 200_000 });

		expect(state.window.start).toBeLessThanOrEqual(T0);
		expect(state.window.end).toBeGreaterThanOrEqual(T0);
		const before = state.window;
		state.seek(T0 + 10_000);
		expect(state.window).toEqual(before);
	});

	it('spans the window about its centre, or the whole clip', () => {
		const state = replay();

		expect(state.window).toEqual({ start: T0 - 120_000, end: T0 + 120_000 });
		state.mode = 'clip';
		expect(state.window).toEqual(CLIP);
	});
});
