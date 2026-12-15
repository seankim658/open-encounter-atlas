import { describe, expect, it } from 'vitest';
import { clampTop, settlesOpen } from './sheet';

const SPAN = { open: 200, closed: 600 };

describe('clampTop', () => {
	it('keeps the sheet between its open and closed places', () => {
		expect(clampTop(100, SPAN)).toBe(200);
		expect(clampTop(450, SPAN)).toBe(450);
		expect(clampTop(700, SPAN)).toBe(600);
	});
});

describe('settlesOpen', () => {
	it('opens when let go nearer the open place', () => {
		expect(settlesOpen(350, 0, SPAN)).toBe(true);
	});

	it('closes when let go nearer the closed place', () => {
		expect(settlesOpen(450, 0, SPAN)).toBe(false);
	});

	it('follows a flick whichever place is nearer', () => {
		expect(settlesOpen(550, -0.8, SPAN)).toBe(true);
		expect(settlesOpen(250, 0.8, SPAN)).toBe(false);
	});
});
