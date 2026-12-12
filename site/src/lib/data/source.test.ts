import { describe, expect, it } from 'vitest';
import { DataSourceError, dataBaseUrl, dataFileUrl } from './source';

describe('dataBaseUrl', () => {
	it('accepts the public data domain as a folder', () => {
		expect(dataBaseUrl('https://data.openencounteratlas.com').href).toBe(
			'https://data.openencounteratlas.com/'
		);
	});

	it('keeps a folder path and adds its closing slash', () => {
		expect(dataBaseUrl(' http://localhost:5173/staging ').href).toBe(
			'http://localhost:5173/staging/'
		);
	});

	it.each([undefined, '', '   '])('refuses an empty setting %j', (setting) => {
		expect(() => dataBaseUrl(setting)).toThrow(/PUBLIC_DATA_URL must name the data address/);
	});

	it('refuses a relative address', () => {
		expect(() => dataBaseUrl('data/staging')).toThrow(DataSourceError);
	});

	it('refuses an address that is not http or https', () => {
		expect(() => dataBaseUrl('file:///tmp/staging')).toThrow(/must use http or https/);
	});

	it('refuses an address with a query', () => {
		expect(() => dataBaseUrl('https://data.openencounteratlas.com/?v=1')).toThrow(
			/must not carry a query/
		);
	});
});

describe('dataFileUrl', () => {
	const base = dataBaseUrl('https://data.openencounteratlas.com/');

	it('places a published path under the data address', () => {
		expect(dataFileUrl(base, 'ra/events/2026-11-29.parquet').href).toBe(
			'https://data.openencounteratlas.com/ra/events/2026-11-29.parquet'
		);
	});

	it.each(['', '/index.json', '../secret', 'ra/../../x'])('refuses the path %j', (path) => {
		expect(() => dataFileUrl(base, path)).toThrow(/must be relative and stay under/);
	});
});
