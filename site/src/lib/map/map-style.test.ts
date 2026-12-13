import type { LayerSpecification } from 'maplibre-gl';
import { describe, expect, it } from 'vitest';
import { BASEMAP_SOURCE, basemapStyle, type MapPalette } from './map-style';

const GLYPHS = 'https://openencounteratlas.com/map/fonts/{fontstack}/{range}.pbf';
const PALETTE: MapPalette = {
	ground: '#eceae3',
	water: '#d3dee5',
	foreground: '#17212b',
	card: '#ffffff',
	advisory: '#b4530a',
	threat: '#1f4fbf',
	nearby: '#7a828e'
};
const BASEMAP = {
	tilesUrl: new URL('https://data.example.test/basemap/us48-z13-20261210.pmtiles'),
	attribution: 'Protomaps © <OpenStreetMap> contributors'
};

function layer(layers: LayerSpecification[], id: string): LayerSpecification | undefined {
	return layers.find((each) => each.id === id);
}

describe('basemapStyle', () => {
	const style = basemapStyle(BASEMAP, GLYPHS, PALETTE);

	it('reads the tiles through the pmtiles protocol, crediting them', () => {
		expect(style.sources[BASEMAP_SOURCE]).toEqual({
			type: 'vector',
			url: 'pmtiles://https://data.example.test/basemap/us48-z13-20261210.pmtiles',
			attribution: 'Protomaps © &lt;OpenStreetMap&gt; contributors'
		});
	});

	it('draws the ground and water in the site’s colours', () => {
		expect(layer(style.layers, 'background')).toMatchObject({
			paint: { 'background-color': '#eceae3' }
		});
		expect(layer(style.layers, 'water')).toMatchObject({ paint: { 'fill-color': '#d3dee5' } });
	});

	it('draws no icons, so it needs no sprite sheet', () => {
		expect(style.sprite).toBeUndefined();
		for (const each of style.layers) {
			const layout = 'layout' in each ? (each.layout ?? {}) : {};
			expect(Object.keys(layout).filter((key) => key.startsWith('icon-'))).toEqual([]);
		}
		expect(layer(style.layers, 'roads_shields')).toBeUndefined();
		expect(layer(style.layers, 'pois')).toBeUndefined();
	});

	it('keeps place names, in fonts the site serves', () => {
		const places = layer(style.layers, 'places_locality');

		expect(places?.type).toBe('symbol');
		expect(style.glyphs).toBe(GLYPHS);
		expect(JSON.stringify(places)).toContain('Noto Sans Regular');
	});

	it('draws a plain ground when there is no basemap', () => {
		expect(basemapStyle(null, GLYPHS, PALETTE)).toEqual({
			version: 8,
			glyphs: GLYPHS,
			sources: {},
			layers: [{ id: 'background', type: 'background', paint: { 'background-color': '#eceae3' } }]
		});
	});
});
