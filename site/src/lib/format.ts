/**
 * Show published values in the forms the design uses: UTC clock times,
 * whole feet with thousands separators, and a true minus sign.
 */

const NUMBERS = new Intl.NumberFormat('en-US');
const MINUS = '−';
const MONTHS = [
	'January',
	'February',
	'March',
	'April',
	'May',
	'June',
	'July',
	'August',
	'September',
	'October',
	'November',
	'December'
];

/**
 * Show TIME, in milliseconds since the epoch, as a UTC clock time with
 * DECIMALS digits of seconds, truncated so a time never reads as later than
 * it was.
 */
export function utcClock(time: number, decimals = 0): string {
	const tenths = 10 ** decimals;
	const scaled = Math.floor((time / 1000) * tenths);
	const seconds = Math.floor(scaled / tenths);
	const fraction = scaled - seconds * tenths;
	const ofDay = ((seconds % 86_400) + 86_400) % 86_400;
	const parts = [Math.floor(ofDay / 3600), Math.floor((ofDay % 3600) / 60), ofDay % 60];
	const clock = parts.map((part) => String(part).padStart(2, '0')).join(':');
	return decimals === 0 ? clock : `${clock}.${String(fraction).padStart(decimals, '0')}`;
}

/** Show a YYYY-MM-DD date as 29 November 2026. */
export function longDate(date: string): string {
	const { year, month, day } = dateParts(date);
	return `${String(day)} ${month} ${String(year)}`;
}

/** Show a YYYY-MM-DD date as 29 Nov. */
export function shortDate(date: string): string {
	const { month, day } = dateParts(date);
	return `${String(day)} ${month.slice(0, 3)}`;
}

function dateParts(date: string): { year: number; month: string; day: number } {
	const [year, month, day] = date.split('-').map(Number);
	const name = MONTHS[(month ?? 0) - 1];
	if (year === undefined || name === undefined || day === undefined) {
		throw new RangeError(`a date must be in YYYY-MM-DD form, got ${date}`);
	}
	return { year, month: name, day };
}

/** Show a whole number with thousands separators and a true minus sign. */
export function wholeNumber(value: number): string {
	const text = NUMBERS.format(Math.round(value));
	return text.startsWith('-') ? MINUS + text.slice(1) : text;
}

/** Show a number to DECIMALS places, with a true minus sign. */
export function decimal(value: number, decimals: number): string {
	const text = value.toFixed(decimals);
	return text.startsWith('-') ? MINUS + text.slice(1) : text;
}

/** Show a position as 35.519° N, 80.994° W. */
export function position(lat: number, lon: number): string {
	return positionParts(lat, lon).join(', ');
}

/** Show a position's latitude and longitude apart, as 35.519° N and 80.994° W. */
export function positionParts(lat: number, lon: number): [string, string] {
	return [
		`${Math.abs(lat).toFixed(3)}° ${lat < 0 ? 'S' : 'N'}`,
		`${Math.abs(lon).toFixed(3)}° ${lon < 0 ? 'W' : 'E'}`
	];
}

/** Show a duration in seconds as 0.3 s, or 1 min 5 s from a minute up. */
export function duration(seconds: number): string {
	if (Math.abs(seconds) < 60) {
		return `${decimal(seconds, Number.isInteger(seconds) ? 0 : 1)} s`;
	}
	const whole = Math.round(seconds);
	return `${String(Math.trunc(whole / 60))} min ${String(Math.abs(whole % 60))} s`;
}
