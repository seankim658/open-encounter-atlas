import { describe, expect, it } from 'vitest';
import { rgba } from './colour';

describe('rgba', () => {
	it('reads a six-digit colour with the opacity given', () => {
		expect(rgba('#b4530a', 1)).toEqual([180, 83, 10, 255]);
		expect(rgba('#1F4FBF', 0.35)).toEqual([31, 79, 191, 89]);
	});

	it('reads a three-digit colour', () => {
		expect(rgba('#fff', 0.5)).toEqual([255, 255, 255, 128]);
	});

	it('refuses a colour that is not hex, naming it', () => {
		expect(() => rgba('rgb(1, 2, 3)', 1)).toThrow(
			'a map colour must be a hex colour such as #b4530a, got rgb(1, 2, 3)'
		);
	});

	it('refuses an opacity outside 0 to 1, naming it', () => {
		expect(() => rgba('#000', 1.5)).toThrow('an opacity must be from 0 to 1, got 1.5');
	});
});
