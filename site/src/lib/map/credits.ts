/**
 * The credits a replay map shows over its corner.
 *
 * A phone has room for one short line, so there each credit drops the
 * words it can spare. OpenStreetMap's attribution guidelines allow
 * "contributors" to go when space is short, and ask for the credit to
 * link to their copyright page.
 */

/** A run of a credit's text, linked when it has an address. */
export interface CreditPart {
	text: string;
	href?: string;
}

const DATA_CREDIT = 'Data: adsb.lol contributors, ODbL';
const SHORT_DATA_CREDIT = 'adsb.lol, ODbL';
const SPARE_ENDING = ' contributors';
const OSM_NAME = /OpenStreetMap(?: contributors)?/;
const OSM_COPYRIGHT = 'https://www.openstreetmap.org/copyright';

/**
 * Return the map's credits in the order shown, the basemap's last, each as
 * its runs of text. BASEMAP is the basemap record's credit, or null when
 * there is no basemap.
 */
export function mapCredits(basemap: string | null, short: boolean): CreditPart[][] {
	const credits = [[{ text: short ? SHORT_DATA_CREDIT : DATA_CREDIT }]];
	if (basemap !== null) credits.push(linked(short ? shortened(basemap) : basemap));
	return credits;
}

function shortened(credit: string): string {
	return credit.endsWith(SPARE_ENDING) ? credit.slice(0, -SPARE_ENDING.length) : credit;
}

function linked(credit: string): CreditPart[] {
	const found = OSM_NAME.exec(credit);
	if (found === null) return [{ text: credit }];
	const end = found.index + found[0].length;
	const parts = [
		{ text: credit.slice(0, found.index) },
		{ text: found[0], href: OSM_COPYRIGHT },
		{ text: credit.slice(end) }
	];
	return parts.filter((part) => part.text !== '');
}
