/**
 * The Albers equal-area projection for the contiguous US, with the standard
 * parallels and origin of EPSG:5070, on a unit sphere.
 *
 * It keeps areas true and shapes close to true across the 48 states, so a
 * cluster of events reads the same size wherever it is.
 */

const RADIANS = Math.PI / 180;
const FIRST_PARALLEL = 29.5 * RADIANS;
const SECOND_PARALLEL = 45.5 * RADIANS;
const ORIGIN_LATITUDE = 23 * RADIANS;
const CENTRAL_MERIDIAN = -96;

const N = (Math.sin(FIRST_PARALLEL) + Math.sin(SECOND_PARALLEL)) / 2;
const C = Math.cos(FIRST_PARALLEL) ** 2 + 2 * N * Math.sin(FIRST_PARALLEL);
const RHO_ORIGIN = Math.sqrt(C - 2 * N * Math.sin(ORIGIN_LATITUDE)) / N;

/**
 * Project LON and LAT, in degrees, to x east and y south of the origin, in Earth radii.
 * The y axis points down, as a drawing's does.
 */
export function albers(lon: number, lat: number): [number, number] {
	const theta = N * (lon - CENTRAL_MERIDIAN) * RADIANS;
	const rho = Math.sqrt(C - 2 * N * Math.sin(lat * RADIANS)) / N;
	return [rho * Math.sin(theta), rho * Math.cos(theta) - RHO_ORIGIN];
}
