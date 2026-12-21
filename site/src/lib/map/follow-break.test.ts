import { describe, expect, it } from 'vitest';
import { FollowBreak, PAN_THRESHOLD_PX } from './follow-break';

type Finger = readonly [number, number];

function fingers(...points: Finger[]): Event {
	const touches = points.map(([clientX, clientY]) => ({ clientX, clientY }));
	return { touches } as unknown as Event;
}

const mouse = {} as Event;

describe('FollowBreak', () => {
	it('stops following as soon as a mouse drag starts', () => {
		expect(new FollowBreak().begins(mouse)).toBe(true);
	});

	it('stops following as soon as a one-finger drag starts', () => {
		expect(new FollowBreak().begins(fingers([100, 100]))).toBe(true);
	});

	it('keeps following when two fingers start a drag', () => {
		expect(new FollowBreak().begins(fingers([100, 100], [200, 100]))).toBe(false);
	});

	it('keeps following while a pinch drifts less than the pan threshold', () => {
		const rule = new FollowBreak();
		rule.begins(fingers([100, 100], [200, 100]));
		const drift = PAN_THRESHOLD_PX - 1;

		expect(rule.moves(fingers([60, 100 + drift], [240, 100 + drift]))).toBe(false);
	});

	it('stops following once two fingers pan past the threshold', () => {
		const rule = new FollowBreak();
		rule.begins(fingers([100, 100], [200, 100]));

		expect(rule.moves(fingers([100 + PAN_THRESHOLD_PX, 100], [200 + PAN_THRESHOLD_PX, 100]))).toBe(
			true
		);
	});

	it('stops following only once for one drag', () => {
		const rule = new FollowBreak();
		rule.begins(fingers([100, 100], [200, 100]));
		rule.moves(fingers([200, 100], [300, 100]));

		expect(rule.moves(fingers([300, 100], [400, 100]))).toBe(false);
	});

	it('stops following when a two-finger drag carries on with one finger', () => {
		const rule = new FollowBreak();
		rule.begins(fingers([100, 100], [200, 100]));

		expect(rule.moves(fingers([110, 100]))).toBe(true);
	});

	it('ignores movement after the drag ends', () => {
		const rule = new FollowBreak();
		rule.begins(fingers([100, 100], [200, 100]));
		rule.ends();

		expect(rule.moves(fingers([300, 100], [400, 100]))).toBe(false);
	});
});
