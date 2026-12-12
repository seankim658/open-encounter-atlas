import { describe, expect, it } from 'vitest';
import { distanceNm, EARTH_RADIUS_NM, FEET_PER_NM, separation, type Fix } from './geometry';

function fix(overrides: Partial<Fix> = {}): Fix {
	return { lat: 35, lon: -81, altitudeFt: 5000, gapS: 0, ...overrides };
}

describe('distanceNm', () => {
	it('measures one degree along a meridian as a 360th of the circumference', () => {
		expect(distanceNm(35, -81, 36, -81)).toBeCloseTo((2 * Math.PI * EARTH_RADIUS_NM) / 360, 9);
	});

	it('measures no distance between a position and itself', () => {
		expect(distanceNm(35.5, -81.3, 35.5, -81.3)).toBe(0);
	});

	it('measures the same distance either way', () => {
		expect(distanceNm(35.1, -81.2, 35.3, -80.9)).toBe(distanceNm(35.3, -80.9, 35.1, -81.2));
	});
});

describe('separation', () => {
	it('combines horizontal and vertical distance into slant distance in feet', () => {
		const result = separation(fix(), fix({ lat: 35 + 1 / 60, altitudeFt: 5500 }));

		expect(result.verticalFt).toBe(500);
		expect(result.slantFt).toBeCloseTo(Math.hypot(result.horizontalNm * FEET_PER_NM, 500), 9);
	});

	it('gives a purely vertical separation as its slant distance', () => {
		expect(separation(fix(), fix({ altitudeFt: 4300 })).slantFt).toBe(700);
	});

	it('keeps the longer of the two gaps', () => {
		expect(separation(fix({ gapS: 4 }), fix({ gapS: 12.5 })).maxGapS).toBe(12.5);
	});
});
