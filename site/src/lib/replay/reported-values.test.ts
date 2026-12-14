import { describe, expect, it } from 'vitest';
import {
	ageText,
	altimeterSetting,
	autopilotModes,
	categoryMeaning,
	nacpBound,
	squawkMeaning
} from './reported-values';

describe('squawkMeaning', () => {
	it('names the codes of an emergency, a radio failure and unlawful interference as unconfirmed', () => {
		expect(squawkMeaning('7700')).toEqual({
			meaning: 'the code for an emergency',
			unconfirmed: true
		});
		expect(squawkMeaning('7600')?.meaning).toBe('the code for radio failure');
		expect(squawkMeaning('7500')?.meaning).toBe('the code for unlawful interference');
	});

	it('names the US code for visual flight as a plain fact', () => {
		expect(squawkMeaning('1200')?.unconfirmed).toBe(false);
	});

	it('has nothing to say of any other code', () => {
		expect(squawkMeaning('2155')).toBeNull();
	});
});

describe('categoryMeaning', () => {
	it('names a defined emitter category', () => {
		expect(categoryMeaning('A3')).toBe('large, 75,000 to 300,000 lb');
	});

	it('has nothing to say of a reserved or empty category', () => {
		expect(categoryMeaning('A0')).toBeNull();
		expect(categoryMeaning('D3')).toBeNull();
	});
});

describe('nacpBound', () => {
	it('gives codes 1 to 11 as a distance in metres', () => {
		expect(nacpBound(1)).toBe('under 18,520 m');
		expect(nacpBound(6)).toBe('under 556 m');
		expect(nacpBound(11)).toBe('under 3 m');
	});

	it('gives no distance for code 0 or the reserved codes', () => {
		expect(nacpBound(0)).toBe('10 nm or more, or unknown');
		expect(nacpBound(12)).toBe('a reserved code, bounding no error');
		expect(nacpBound(15)).toBe('a reserved code, bounding no error');
	});
});

describe('altimeterSetting', () => {
	it('shows hectopascals as reported, and inches of mercury', () => {
		expect(altimeterSetting(1013.2)).toBe('1013.2 hPa · 29.92 inHg');
	});
});

describe('autopilotModes', () => {
	it('lists the modes engaged, or says none were', () => {
		expect(autopilotModes(['autopilot', 'lnav'])).toBe('autopilot, lnav');
		expect(autopilotModes([])).toBe('none engaged');
	});
});

describe('ageText', () => {
	it('says a value under a twentieth of a second old was reported at the moment', () => {
		expect(ageText(40)).toBe('at this moment');
	});

	it('gives older values to a tenth of a second, then in minutes and seconds', () => {
		expect(ageText(300)).toBe('0.3 s before');
		expect(ageText(9_000)).toBe('9 s before');
		expect(ageText(125_000)).toBe('2 min 5 s before');
	});
});
