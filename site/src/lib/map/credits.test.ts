import { describe, expect, it } from 'vitest';
import { mapCredits } from './credits';

const BASEMAP = 'Protomaps © OpenStreetMap contributors';
const OSM_COPYRIGHT = 'https://www.openstreetmap.org/copyright';

describe('mapCredits', () => {
	it('gives the full credits on a wide screen', () => {
		expect(mapCredits(BASEMAP, false)).toEqual([
			[{ text: 'Data: adsb.lol contributors, ODbL' }],
			[{ text: 'Protomaps © ' }, { text: 'OpenStreetMap contributors', href: OSM_COPYRIGHT }]
		]);
	});

	it('shortens both credits on a phone', () => {
		expect(mapCredits(BASEMAP, true)).toEqual([
			[{ text: 'adsb.lol, ODbL' }],
			[{ text: 'Protomaps © ' }, { text: 'OpenStreetMap', href: OSM_COPYRIGHT }]
		]);
	});

	it('links OpenStreetMap wherever the basemap credit names it', () => {
		expect(mapCredits('© OpenStreetMap contributors, Protomaps', false)[1]).toEqual([
			{ text: '© ' },
			{ text: 'OpenStreetMap contributors', href: OSM_COPYRIGHT },
			{ text: ', Protomaps' }
		]);
	});

	it('keeps a basemap credit that names no one it links or shortens', () => {
		expect(mapCredits('Tiles © Someone', true)).toEqual([
			[{ text: 'adsb.lol, ODbL' }],
			[{ text: 'Tiles © Someone' }]
		]);
	});

	it('leaves the basemap credit out when there is no basemap', () => {
		expect(mapCredits(null, false)).toEqual([[{ text: 'Data: adsb.lol contributors, ODbL' }]]);
	});
});
