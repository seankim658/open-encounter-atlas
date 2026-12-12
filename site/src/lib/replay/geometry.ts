/**
 * Distances between aircraft, measured as the advisory stage measures them.
 *
 * A replay shows separations the browser computes from the published tracks,
 * so it must use the stage's earth radius and formulas for its values to
 * agree with the published closest approaches.
 */

export const EARTH_RADIUS_NM = 3440.065;
export const FEET_PER_NM = 1852 / 0.3048;

export interface LatLon {
	lat: number;
	lon: number;
}

/** An aircraft's position at a moment, and the time between the points it lies between. */
export interface Fix extends LatLon {
	altitudeFt: number;
	/** Seconds between the track points either side, or 0 at a track point. */
	gapS: number;
}

export interface Separation {
	horizontalNm: number;
	verticalFt: number;
	slantFt: number;
	/** The longer of the two fixes' gaps, in seconds. */
	maxGapS: number;
}

/** Return the great-circle distance between two positions, in nautical miles. */
export function distanceNm(lat1: number, lon1: number, lat2: number, lon2: number): number {
	const phi1 = toRadians(lat1);
	const phi2 = toRadians(lat2);
	const halfDeltaPhi = (phi2 - phi1) / 2;
	const halfDeltaLambda = toRadians(lon2 - lon1) / 2;
	const a =
		Math.sin(halfDeltaPhi) ** 2 + Math.cos(phi1) * Math.cos(phi2) * Math.sin(halfDeltaLambda) ** 2;
	return 2 * EARTH_RADIUS_NM * Math.asin(Math.sqrt(a));
}

/** Return the separation between two aircraft at the same moment. */
export function separation(first: Fix, second: Fix): Separation {
	const horizontalNm = distanceNm(first.lat, first.lon, second.lat, second.lon);
	const verticalFt = Math.abs(first.altitudeFt - second.altitudeFt);
	return {
		horizontalNm,
		verticalFt,
		slantFt: Math.hypot(horizontalNm * FEET_PER_NM, verticalFt),
		maxGapS: Math.max(first.gapS, second.gapS)
	};
}

/**
 * Return the initial great-circle bearing from the first position to the
 * second, in degrees clockwise from true north, or null when they are the
 * same position and no direction exists.
 */
export function bearingDeg(lat1: number, lon1: number, lat2: number, lon2: number): number | null {
	if (lat1 === lat2 && lon1 === lon2) {
		return null;
	}
	const phi1 = toRadians(lat1);
	const phi2 = toRadians(lat2);
	const deltaLambda = toRadians(lon2 - lon1);
	const east = Math.sin(deltaLambda) * Math.cos(phi2);
	const north =
		Math.cos(phi1) * Math.sin(phi2) - Math.sin(phi1) * Math.cos(phi2) * Math.cos(deltaLambda);
	return (toDegrees(Math.atan2(east, north)) + 360) % 360;
}

/** Return the position halfway along the great circle between FIRST and SECOND. */
export function midpoint(first: LatLon, second: LatLon): LatLon {
	if (first.lat === second.lat && first.lon === second.lon) {
		return { lat: first.lat, lon: first.lon };
	}
	const phi1 = toRadians(first.lat);
	const phi2 = toRadians(second.lat);
	const lambda1 = toRadians(first.lon);
	const deltaLambda = toRadians(second.lon - first.lon);
	const bx = Math.cos(phi2) * Math.cos(deltaLambda);
	const by = Math.cos(phi2) * Math.sin(deltaLambda);
	const phi = Math.atan2(Math.sin(phi1) + Math.sin(phi2), Math.hypot(Math.cos(phi1) + bx, by));
	const lambda = lambda1 + Math.atan2(by, Math.cos(phi1) + bx);
	return { lat: toDegrees(phi), lon: toDegrees(lambda) };
}

function toRadians(degrees: number): number {
	return (degrees * Math.PI) / 180;
}

function toDegrees(radians: number): number {
	return (radians * 180) / Math.PI;
}
