/**
 * Read an aircraft's database record as adsb.lol publishes it.
 *
 * Values are shown as the archive gives them. Only a US registration gets a
 * link, to the FAA's own registry entry, which loads nothing until followed.
 */

import type { AircraftRow } from '#lib/data/published-columns.js';

/** A US registration: N, then a digit from 1, then up to four digits or letters. */
const N_NUMBER = /^N[1-9][0-9A-Z]{0,4}$/;

const FAA_INQUIRY = 'https://registry.faa.gov/AircraftInquiry/Search/NNumberResult';

const FLAG_LABELS: Record<string, string> = {
	military: 'military',
	interesting: 'interesting, as adsb.lol marks it',
	pia: 'PIA (privacy ICAO address)',
	ladd: 'LADD (limiting aircraft data displayed)'
};

/** Return the FAA registry page of REGISTRATION, or null when it is not a US registration. */
export function faaRegistryUrl(registration: string | null): string | null {
	if (registration === null || !N_NUMBER.test(registration)) return null;
	const url = new URL(FAA_INQUIRY);
	url.searchParams.set('nNumberTxt', registration);
	return url.href;
}

/** Name a database flag in words, or as given when it is one this site does not know. */
export function flagLabel(flag: string): string {
	return FLAG_LABELS[flag] ?? flag;
}

/** Index ROWS by aircraft address. */
export function recordsByAddress(rows: readonly AircraftRow[]): Map<string, AircraftRow> {
	return new Map(rows.map((row) => [row.address, row]));
}

/** Return the address of each aircraft in ROWS that adsb.lol's database flags as military. */
export function militaryAddresses(rows: readonly AircraftRow[]): Set<string> {
	const flagged = rows.filter((row) => row.database_flags?.includes('military'));
	return new Set(flagged.map((row) => row.address));
}

/** Whether RECORD holds none of the values a replay shows. */
export function isEmptyRecord(record: AircraftRow): boolean {
	return (
		record.registration === null &&
		record.aircraft_type === null &&
		record.type_description === null &&
		record.owner_operator === null &&
		record.year_built === null &&
		(record.database_flags === null || record.database_flags.length === 0)
	);
}
