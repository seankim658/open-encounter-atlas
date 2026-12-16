/**
 * The credits a replay map shows over its corner.
 *
 * A phone has room for one short line, so there each credit drops the
 * words it can spare. OpenStreetMap's attribution guidelines allow
 * "contributors" to go when space is short.
 */

const DATA_CREDIT = 'Data: adsb.lol contributors, ODbL';
const SHORT_DATA_CREDIT = 'adsb.lol, ODbL';
const SPARE_ENDING = ' contributors';

/**
 * Return the map's credits in the order shown, the basemap's last. BASEMAP is
 * the basemap record's credit, or null when there is no basemap.
 */
export function mapCredits(basemap: string | null, short: boolean): string[] {
	const credits = [short ? SHORT_DATA_CREDIT : DATA_CREDIT];
	if (basemap !== null) credits.push(short ? shortened(basemap) : basemap);
	return credits;
}

function shortened(credit: string): string {
	return credit.endsWith(SPARE_ENDING) ? credit.slice(0, -SPARE_ENDING.length) : credit;
}
