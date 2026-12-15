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

	it('stops at the end of the four-minute window, and starts again from its beginning', () => {
		const state = replay(T0 + 119_900);
		state.play();
		frame(0);
		frame(1000);

		expect([state.now, state.playing]).toEqual([T0 + 120_000, false]);
		state.play();
		expect(state.now).toBe(T0 - 120_000);
	});

	it('stops at the end of the whole clip in that view', () => {
		const state = replay(CLIP.end - 100);
		state.mode = 'clip';
		state.play();
		frame(0);
		frame(1000);

		expect([state.now, state.playing]).toEqual([CLIP.end, false]);
	});

	it('steps, jumps between marks and goes to either end of the window from the keyboard', () => {
		const state = replay(T0 + 5000);

		state.apply({ kind: 'step', seconds: -10 });
		expect(state.now).toBe(T0 - 5000);
		state.apply({ kind: 'mark', direction: 1 });
		expect(state.now).toBe(T0);
		state.apply({ kind: 'edge', edge: 'end' });
		expect(state.now).toBe(T0 + 120_000);
	});

	it('keeps a drag or step inside the window, which never moves', () => {
		const state = replay();
		const before = state.window;

		state.seek(T0 + 200_000);
		expect(state.now).toBe(T0 + 120_000);
		state.apply({ kind: 'step', seconds: 10 });
		expect(state.now).toBe(T0 + 120_000);
		expect([state.window, state.mode]).toEqual([before, 'focus']);
	});

	it('widens to the whole clip to jump outside the window', () => {
		const state = replay();

		state.jump(T0 - 200_000);

		expect([state.now, state.mode, state.window]).toEqual([T0 - 200_000, 'clip', CLIP]);
	});

	it('keeps the four-minute view for a jump inside it', () => {
		const state = replay();

		state.jump(T0 + 60_000);

		expect([state.now, state.mode]).toEqual([T0 + 60_000, 'focus']);
	});

	it('opens on the whole clip when it starts outside the four minutes', () => {
		const state = new ReplayState(CLIP, [], { start: T0 - 200_000, centre: T0 + 100_000 });

		expect([state.mode, state.window, state.now]).toEqual(['clip', CLIP, T0 - 200_000]);
	});

	it('brings the moment back inside the window on returning to the four-minute view', () => {
		const state = replay();
		state.mode = 'clip';
		state.seek(CLIP.start);

		state.mode = 'focus';

		expect([state.now, state.window]).toEqual([
			T0 - 120_000,
			{ start: T0 - 120_000, end: T0 + 120_000 }
		]);
	});

	it('spans the window about its centre, or the whole clip', () => {
		const state = replay();

		expect(state.window).toEqual({ start: T0 - 120_000, end: T0 + 120_000 });
		state.mode = 'clip';
		expect(state.window).toEqual(CLIP);
	});
});
