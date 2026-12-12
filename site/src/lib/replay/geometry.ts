/**
 * Distances between aircraft, measured as the advisory stage measures them.
 *
 * A replay shows separations the browser computes from the published tracks,
 * so it must use the stage's earth radius and formulas for its values to
 * agree with the published closest approaches.
 */

export const EARTH_RADIUS_NM = 3440.065;
export const FEET_PER_NM = 1852 / 0.3048;

/** An aircraft's position at a moment, and the time between the points it lies between. */
export interface Fix {
	lat: number;
	lon: number;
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

function toRadians(degrees: number): number {
	return (degrees * Math.PI) / 180;
}
