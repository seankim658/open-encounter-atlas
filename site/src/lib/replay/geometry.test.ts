import { describe, expect, it } from 'vitest';
import {
	bearingDeg,
	distanceNm,
	EARTH_RADIUS_NM,
	FEET_PER_NM,
	midpoint,
	separation,
	type Fix
} from './geometry';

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

describe('bearingDeg', () => {
	it('gives the four compass points along meridians and the equator', () => {
		expect(bearingDeg(35, -81, 36, -81)).toBeCloseTo(0, 9);
		expect(bearingDeg(0, -81, 0, -80)).toBeCloseTo(90, 9);
		expect(bearingDeg(36, -81, 35, -81)).toBeCloseTo(180, 9);
		expect(bearingDeg(0, -80, 0, -81)).toBeCloseTo(270, 9);
	});

	it('starts a course due east away from the equator slightly north of east', () => {
		// A great circle heading east from 35° N curves back toward the equator.
		expect(bearingDeg(35, -81, 35, -80)).toBeCloseTo(89.7132, 4);
	});

	it('gives no bearing between a position and itself', () => {
		expect(bearingDeg(35, -81, 35, -81)).toBeNull();
	});
});

describe('midpoint', () => {
	it('lies halfway along the great circle between two positions', () => {
		const middle = midpoint({ lat: 35, lon: -81 }, { lat: 35.2, lon: -80.6 });

		expect(distanceNm(35, -81, middle.lat, middle.lon)).toBeCloseTo(
			distanceNm(middle.lat, middle.lon, 35.2, -80.6),
			9
		);
		expect(middle.lat).toBeCloseTo(35.100164, 6);
		expect(middle.lon).toBeCloseTo(-80.800245, 6);
	});

	it('is the position itself when both are the same', () => {
		expect(midpoint({ lat: 35, lon: -81 }, { lat: 35, lon: -81 })).toEqual({ lat: 35, lon: -81 });
	});
});
