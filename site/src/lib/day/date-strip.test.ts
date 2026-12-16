import { describe, expect, it } from 'vitest';
import { tilePlans, type TilePlan } from './date-strip';

// Twenty dates in a row, 2026-11-01 to 2026-11-20.
const DATES = Array.from(
	{ length: 20 },
	(_, index) => `2026-11-${String(index + 1).padStart(2, '0')}`
);

function window(shown: string): string[] {
	const at = DATES.indexOf(shown);
	const start = Math.max(0, Math.min(at - 4, DATES.length - 10));
	return DATES.slice(start, start + 10);
}

function shows(plans: TilePlan[], screen: 'wide' | 'phone'): string {
	return plans
		.map((plan) => (plan[screen] === 'latest' ? 'L' : plan[screen] === null ? '-' : 'd'))
		.join('');
}

describe('tilePlans', () => {
	it('shows only dates when the strip holds the latest date', () => {
		const plans = tilePlans(window('2026-11-18'), '2026-11-18', '2026-11-20');

		expect(shows(plans, 'wide')).toBe('dddddddddd');
		expect(shows(plans, 'phone')).toBe('-----ddddd');
	});

	it('leads the last tile to the latest date when the strip leaves it out', () => {
		const plans = tilePlans(window('2026-11-05'), '2026-11-05', '2026-11-20');

		expect(shows(plans, 'wide')).toBe('dddddddddL');
		expect(shows(plans, 'phone')).toBe('--ddddL---');
	});

	it('leads only a phone to the latest date when only the phone leaves it out', () => {
		const plans = tilePlans(window('2026-11-12'), '2026-11-12', '2026-11-16');

		expect(shows(plans, 'wide')).toBe('dddddddddd');
		expect(shows(plans, 'phone')).toBe('--ddddL---');
	});

	it('never gives up the tile of the date being shown', () => {
		const plans = tilePlans(window('2026-11-20'), '2026-11-20', '2026-11-02');

		expect(shows(plans, 'wide')).toBe('dddddddddd');
		expect(shows(plans, 'phone')).toBe('-----ddddd');
	});

	it('shows only dates when no date has data', () => {
		const plans = tilePlans(window('2026-11-05'), '2026-11-05', null);

		expect(shows(plans, 'wide')).toBe('dddddddddd');
	});
});
