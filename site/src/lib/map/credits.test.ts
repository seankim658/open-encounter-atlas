import { describe, expect, it } from 'vitest';
import { mapCredits } from './credits';

const BASEMAP = 'Protomaps © OpenStreetMap contributors';

describe('mapCredits', () => {
	it('gives the full credits on a wide screen', () => {
		expect(mapCredits(BASEMAP, false)).toEqual([
			'Data: adsb.lol contributors, ODbL',
			'Protomaps © OpenStreetMap contributors'
		]);
	});

	it('shortens both credits on a phone', () => {
		expect(mapCredits(BASEMAP, true)).toEqual(['adsb.lol, ODbL', 'Protomaps © OpenStreetMap']);
	});

	it('keeps a basemap credit that has no words to spare', () => {
		expect(mapCredits('Tiles © Someone', true)).toEqual(['adsb.lol, ODbL', 'Tiles © Someone']);
	});

	it('leaves the basemap credit out when there is no basemap', () => {
		expect(mapCredits(null, false)).toEqual(['Data: adsb.lol contributors, ODbL']);
	});
});
