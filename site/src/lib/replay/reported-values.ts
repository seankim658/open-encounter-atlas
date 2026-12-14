/**
 * Say what an aircraft's reported values mean, in words a reader can check.
 *
 * Every label describes what the aircraft sent, never what happened on board,
 * since a crew can set a code by mistake and the data cannot show the cause.
 */

import { decimal, duration, wholeNumber } from '#lib/format.js';

export interface SquawkMeaning {
	meaning: string;
	/** Whether the code reports a situation the data cannot confirm. */
	unconfirmed: boolean;
}

const SQUAWK_MEANINGS: Record<string, SquawkMeaning> = {
	'1200': { meaning: 'the US code for flight under visual flight rules', unconfirmed: false },
	'7500': { meaning: 'the code for unlawful interference', unconfirmed: true },
	'7600': { meaning: 'the code for radio failure', unconfirmed: true },
	'7700': { meaning: 'the code for an emergency', unconfirmed: true }
};

/** The emitter categories ADS-B defines. Codes left out are reserved or say nothing. */
const CATEGORY_MEANINGS: Record<string, string> = {
	A1: 'light, under 15,500 lb',
	A2: 'small, 15,500 to 75,000 lb',
	A3: 'large, 75,000 to 300,000 lb',
	A4: 'high-vortex large, such as a B757',
	A5: 'heavy, over 300,000 lb',
	A6: 'high performance',
	A7: 'rotorcraft',
	B1: 'glider or sailplane',
	B2: 'lighter than air',
	B3: 'parachutist or skydiver',
	B4: 'ultralight, hang glider or paraglider',
	B6: 'unmanned aerial vehicle',
	B7: 'space or transatmospheric vehicle',
	C1: 'emergency surface vehicle',
	C2: 'service surface vehicle',
	C3: 'point obstacle',
	C4: 'cluster obstacle',
	C5: 'line obstacle'
};

/** The bound on position error each NACp code from 1 to 11 stands for, in metres. */
const NACP_BOUNDS_M: Record<number, number> = {
	1: 18_520,
	2: 7_408,
	3: 3_704,
	4: 1_852,
	5: 926,
	6: 555.6,
	7: 185.2,
	8: 92.6,
	9: 30,
	10: 10,
	11: 3
};

const HPA_PER_INHG = 33.8639;

/** Return the standard meaning of SQUAWK, or null when it has none of note. */
export function squawkMeaning(squawk: string): SquawkMeaning | null {
	return SQUAWK_MEANINGS[squawk] ?? null;
}

/** Return what emitter category CODE stands for, or null when it is reserved or says nothing. */
export function categoryMeaning(code: string): string | null {
	return CATEGORY_MEANINGS[code] ?? null;
}

/** Say what position error NACp CODE bounds. */
export function nacpBound(code: number): string {
	const metres = NACP_BOUNDS_M[code];
	if (metres !== undefined) return `under ${wholeNumber(metres)} m`;
	if (code === 0) return '10 nm or more, or unknown';
	return 'a reserved code, bounding no error';
}

/** Show an altimeter setting in hectopascals, as reported, and in inches of mercury. */
export function altimeterSetting(hpa: number): string {
	return `${decimal(hpa, 1)} hPa · ${decimal(hpa / HPA_PER_INHG, 2)} inHg`;
}

/** Show the automation modes MODES names, or say that none were engaged. */
export function autopilotModes(modes: readonly string[]): string {
	return modes.length === 0 ? 'none engaged' : modes.join(', ');
}

/** Say how long before the moment shown a value was reported, AGE_MS milliseconds. */
export function ageText(ageMs: number): string {
	const seconds = Math.round(ageMs / 100) / 10;
	return seconds === 0 ? 'at this moment' : `${duration(seconds)} before`;
}
