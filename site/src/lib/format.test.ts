import { describe, expect, it } from 'vitest';
import {
	decimal,
	duration,
	longDate,
	position,
	positionParts,
	shortDate,
	utcClock,
	wholeNumber
} from './format';

const CPA = Date.parse('2026-11-29T01:59:03.580Z');

describe('utcClock', () => {
	it('shows a UTC time of day', () => {
		expect(utcClock(CPA)).toBe('01:59:03');
	});

	it('truncates seconds rather than rounding them up', () => {
		expect(utcClock(CPA, 1)).toBe('01:59:03.5');
		expect(utcClock(Date.parse('2026-11-29T23:59:59.999Z'))).toBe('23:59:59');
	});

	it('shows a time on the hour with its zeros', () => {
		expect(utcClock(Date.parse('2026-11-29T00:00:00Z'), 1)).toBe('00:00:00.0');
	});
});

describe('longDate', () => {
	it('names the month in full', () => {
		expect(longDate('2026-11-29')).toBe('29 November 2026');
		expect(longDate('2027-01-05')).toBe('5 January 2027');
	});

	it('refuses a value that is not a date', () => {
		expect(() => longDate('2026-13-01')).toThrow('a date must be in YYYY-MM-DD form');
	});
});

describe('shortDate', () => {
	it('names the month in three letters, without the year', () => {
		expect(shortDate('2026-11-29')).toBe('29 Nov');
		expect(shortDate('2027-09-05')).toBe('5 Sep');
	});
});

describe('wholeNumber', () => {
	it('separates thousands and uses a true minus sign', () => {
		expect(wholeNumber(3147)).toBe('3,147');
		expect(wholeNumber(-1136)).toBe('−1,136');
	});
});

describe('decimal', () => {
	it('rounds to the places asked for', () => {
		expect(decimal(0.5167838, 2)).toBe('0.52');
		expect(decimal(-0.25, 1)).toBe('−0.3');
	});
});

describe('position', () => {
	it('names the hemispheres', () => {
		expect(position(35.5186, -80.9937)).toBe('35.519° N, 80.994° W');
		expect(position(-33.9, 151.2)).toBe('33.900° S, 151.200° E');
	});

	it('gives latitude and longitude apart, so a line can break between them', () => {
		expect(positionParts(35.5186, -80.9937)).toEqual(['35.519° N', '80.994° W']);
	});
});

describe('duration', () => {
	it('shows short durations in seconds', () => {
		expect(duration(0.3)).toBe('0.3 s');
		expect(duration(42)).toBe('42 s');
	});

	it('shows longer durations in minutes and seconds', () => {
		expect(duration(65)).toBe('1 min 5 s');
	});
});
