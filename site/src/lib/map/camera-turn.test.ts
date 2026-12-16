import { describe, expect, it } from 'vitest';
import { cameraBetween, easeOut, type Camera } from './camera-turn';

const flat: Camera = { center: [-81, 35], elevation: 0, pitch: 0, bearing: 0 };
const raised: Camera = { center: [-80, 36], elevation: 6000, pitch: 50, bearing: 90 };

describe('cameraBetween', () => {
	it('starts where it starts and ends where it ends', () => {
		expect(cameraBetween(flat, raised, 0)).toEqual(flat);
		expect(cameraBetween(flat, raised, 1)).toEqual(raised);
	});

	it('moves the centre, its height, the tilt and the bearing together', () => {
		expect(cameraBetween(flat, raised, 0.5)).toEqual({
			center: [-80.5, 35.5],
			elevation: 3000,
			pitch: 25,
			bearing: 45
		});
	});

	it('turns the short way round', () => {
		const from = { ...flat, bearing: 170 };
		const to = { ...flat, bearing: -170 };

		expect(cameraBetween(from, to, 0.5).bearing).toBeCloseTo(180, 9);
	});
});

describe('easeOut', () => {
	it('runs from 0 to 1, fast at first and slow at the end', () => {
		expect(easeOut(0)).toBe(0);
		expect(easeOut(1)).toBe(1);
		expect(easeOut(0.5)).toBeGreaterThan(0.5);
	});
});
