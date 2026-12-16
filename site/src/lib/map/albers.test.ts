import { describe, expect, it } from 'vitest';
import { albers } from './albers';

const EARTH_RADIUS_KM = 6371;

describe('albers', () => {
	it('puts the origin at 96° W, 23° N', () => {
		const [x, y] = albers(-96, 23);

		expect(x).toBeCloseTo(0, 12);
		expect(y).toBeCloseTo(0, 12);
	});

	it('draws east to the right and north up', () => {
		const [westX] = albers(-120, 40);
		const [eastX] = albers(-75, 40);
		const [, southY] = albers(-96, 30);
		const [, northY] = albers(-96, 45);

		expect(eastX).toBeGreaterThan(westX);
		expect(northY).toBeLessThan(southY);
	});

	it('keeps distance true along a standard parallel', () => {
		const [x1, y1] = albers(-100, 29.5);
		const [x2, y2] = albers(-99, 29.5);
		const km = Math.hypot(x2 - x1, y2 - y1) * EARTH_RADIUS_KM;
		const trueKm = EARTH_RADIUS_KM * Math.cos((29.5 * Math.PI) / 180) * ((1 * Math.PI) / 180);

		expect(km).toBeCloseTo(trueKm, 1);
	});
});
