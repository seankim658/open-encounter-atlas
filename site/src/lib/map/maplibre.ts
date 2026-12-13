/**
 * Load MapLibre and the PMTiles protocol only when a page shows a map, so
 * other pages never download them.
 */

import { asset } from '$app/paths';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url';

export type MapLibre = typeof import('maplibre-gl');

let loading: Promise<MapLibre> | undefined;

/**
 * Load MapLibre once, with its styles and the pmtiles:// protocol the basemap
 * is read through. MapLibre would look for its worker beside its own module,
 * which the site's bundler moves, so it is told where the site serves it.
 */
export function loadMapLibre(): Promise<MapLibre> {
	loading ??= (async () => {
		const [maplibre, { Protocol }] = await Promise.all([
			import('maplibre-gl'),
			import('pmtiles'),
			import('maplibre-gl/dist/maplibre-gl.css')
		]);
		maplibre.setWorkerUrl(new URL(workerUrl, location.href).href);
		maplibre.addProtocol('pmtiles', new Protocol().tile);
		return maplibre;
	})();
	return loading;
}

/** Return the absolute URL template of the label glyph files the site serves. */
export function glyphsUrl(page: URL): string {
	// The licence must sit beside the glyph files, so it names their folder.
	const folder = new URL('./', new URL(asset('map/fonts/OFL.txt'), page));
	return `${folder.href}{fontstack}/{range}.pbf`;
}
