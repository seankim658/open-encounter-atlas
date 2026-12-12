import { describe, expect, it } from 'vitest';
import { eventKeyOf, eventParams, isAddressParam, isDateParam, isTimeParam } from './event-address';

const CHARLOTTE = '2026-11-29:a71aa5:01:58:34.2';

describe('eventParams', () => {
	it('splits a key into the date, address and time of its replay page', () => {
		expect(eventParams(CHARLOTTE)).toEqual({
			date: '2026-11-29',
			address: 'a71aa5',
			time: '01:58:34.2'
		});
	});

	it('reads back to the same key', () => {
		const { date, address, time } = eventParams(CHARLOTTE);

		expect(eventKeyOf(date, address, time)).toBe(CHARLOTTE);
	});

	it('keeps the tilde of a TIS-B address', () => {
		expect(eventParams('2026-11-29:~a1b2c3:12:00:00.0').address).toBe('~a1b2c3');
	});

	it('refuses a value that is not an event key', () => {
		expect(() => eventParams('a71aa5')).toThrow('an event key must be DATE:ADDRESS:TIME');
	});
});

describe('route parameters', () => {
	it('accept the parts of an event key', () => {
		expect(isDateParam('2026-11-29')).toBe(true);
		expect(isAddressParam('a71aa5')).toBe(true);
		expect(isAddressParam('~a71aa5')).toBe(true);
		expect(isTimeParam('01:58:34.2')).toBe(true);
		expect(isTimeParam('01:58:34')).toBe(true);
	});

	it('refuse anything else', () => {
		expect(isDateParam('2026-13-45')).toBe(false);
		expect(isDateParam('2026-02-30')).toBe(false);
		expect(isDateParam('about')).toBe(false);
		expect(isAddressParam('A71AA5')).toBe(false);
		expect(isAddressParam('a71aa')).toBe(false);
		expect(isTimeParam('1:58:34')).toBe(false);
	});
});
