import { describe, expect, it } from 'vitest';
import { basemapBaseUrl, fetchBasemap, parseBasemapRecord } from './basemap';

const DATA = new URL('https://data.example.test/');
const BASE = new URL('https://data.example.test/basemap/');
const RECORD_URL = new URL('basemap.json', BASE);

// The fields build_basemap writes, of which the site reads two.
const RECORD = {
	tiles: 'us48-z13-20261210.pmtiles',
	source: 'https://build.protomaps.com/20261210.pmtiles',
	max_zoom: 13,
	region_file: 'config/region.geojson',
	sha256: '0'.repeat(64),
	bytes: 4_000_000_000,
	attribution: 'Protomaps © OpenStreetMap contributors',
	licence: 'ODbL 1.0'
};

function respond(body: string, status = 200): (url: URL) => Promise<Response> {
	return () => Promise.resolve(new Response(body, { status }));
}

describe('basemapBaseUrl', () => {
	it('reads the basemap beside the data when the setting is empty', () => {
		expect(basemapBaseUrl(undefined, DATA).href).toBe('https://data.example.test/basemap/');
		expect(basemapBaseUrl('  ', DATA).href).toBe('https://data.example.test/basemap/');
	});

	it('reads the basemap from the address the setting names', () => {
		const url = basemapBaseUrl('https://data.openencounteratlas.com/basemap', DATA);

		expect(url.href).toBe('https://data.openencounteratlas.com/basemap/');
	});

	it('names the basemap setting when it refuses an address', () => {
		expect(() => basemapBaseUrl('basemap/', DATA)).toThrow(
			/PUBLIC_BASEMAP_URL must be an absolute URL/
		);
	});
});

describe('parseBasemapRecord', () => {
	it('reads the tiles and their credit', () => {
		const basemap = parseBasemapRecord(JSON.stringify(RECORD), BASE, RECORD_URL);

		expect(basemap).toEqual({
			tilesUrl: new URL('https://data.example.test/basemap/us48-z13-20261210.pmtiles'),
			attribution: 'Protomaps © OpenStreetMap contributors'
		});
	});

	it('refuses tiles that are not a file in the basemap folder', () => {
		const record = JSON.stringify({ ...RECORD, tiles: '../index.json' });

		expect(() => parseBasemapRecord(record, BASE, RECORD_URL)).toThrow(
			/tiles must be a file name, got "..\/index.json"/
		);
	});

	it('names every field it cannot use', () => {
		const record = Object.fromEntries(
			Object.entries({ ...RECORD, tiles: 42 }).filter(([key]) => key !== 'attribution')
		);

		expect(() => parseBasemapRecord(JSON.stringify(record), BASE, RECORD_URL)).toThrow(
			/tiles must be a string, got 42; attribution is missing/
		);
	});

	it('refuses a record that is not JSON', () => {
		expect(() => parseBasemapRecord('<html>', BASE, RECORD_URL)).toThrow(
			/basemap\/basemap.json must be JSON/
		);
	});
});

describe('fetchBasemap', () => {
	it('reads the record under the basemap address', async () => {
		const asked: string[] = [];
		const fetcher = (url: URL) => {
			asked.push(url.href);
			return Promise.resolve(new Response(JSON.stringify(RECORD)));
		};

		const basemap = await fetchBasemap(fetcher, BASE);

		expect(asked).toEqual(['https://data.example.test/basemap/basemap.json']);
		expect(basemap.attribution).toBe('Protomaps © OpenStreetMap contributors');
	});

	it('fails with the status when there is no record', async () => {
		await expect(fetchBasemap(respond('', 404), BASE)).rejects.toThrow(
			/basemap record at https:\/\/data.example.test\/basemap\/basemap.json must exist, but the server answered 404/
		);
	});

	it('fails when the record cannot be reached', async () => {
		const offline = () => Promise.reject(new TypeError('network down'));

		await expect(fetchBasemap(offline, BASE)).rejects.toThrow(/cannot reach the basemap record/);
	});
});
