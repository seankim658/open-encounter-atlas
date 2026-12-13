/**
 * The replay map's style: the basemap's ground, water, roads and place
 * names, drawn quietly in the site's colours so the aircraft stand out.
 *
 * The style draws no icons, so it needs no sprite sheet. Its place names
 * use the glyph files the site serves itself.
 */

import { layers, namedFlavor, type Flavor } from '@protomaps/basemaps';
import type { LayerSpecification, StyleSpecification } from 'maplibre-gl';
import type { Basemap } from './basemap';

export const BASEMAP_SOURCE = 'basemap';

/** The site's colours the map draws in, read from its design tokens. */
export interface MapPalette {
	ground: string;
	water: string;
	foreground: string;
	card: string;
	advisory: string;
	threat: string;
	nearby: string;
}

// Layers that draw only icons, such as road shields and one-way arrows.
const ICON_LAYERS = new Set(['roads_oneway', 'roads_shields']);

/**
 * Return the style for BASEMAP, or a plain ground with no basemap. GLYPHS is
 * the absolute URL template of the label glyph files.
 */
export function basemapStyle(
	basemap: Basemap | null,
	glyphs: string,
	palette: MapPalette
): StyleSpecification {
	const background: LayerSpecification = {
		id: 'background',
		type: 'background',
		paint: { 'background-color': palette.ground }
	};
	if (basemap === null) {
		return { version: 8, glyphs, sources: {}, layers: [background] };
	}
	return {
		version: 8,
		glyphs,
		sources: {
			[BASEMAP_SOURCE]: {
				type: 'vector',
				url: `pmtiles://${basemap.tilesUrl.href}`,
				attribution: escapeHtml(basemap.attribution)
			}
		},
		layers: basemapLayers(palette)
	};
}

function basemapLayers(palette: MapPalette): LayerSpecification[] {
	const flavor: Flavor = {
		...namedFlavor('light'),
		background: palette.ground,
		earth: palette.ground,
		water: palette.water,
		pois: undefined
	};
	return layers(BASEMAP_SOURCE, flavor, { lang: 'en' })
		.filter((layer) => !ICON_LAYERS.has(layer.id))
		.map(withoutIcons);
}

function withoutIcons(layer: LayerSpecification): LayerSpecification {
	if (layer.type !== 'symbol' || layer.layout === undefined) return layer;
	const layout = Object.fromEntries(
		Object.entries(layer.layout).filter(([property]) => !property.startsWith('icon-'))
	);
	return { ...layer, layout };
}

// MapLibre shows a source's attribution as HTML.
function escapeHtml(text: string): string {
	return text
		.replaceAll('&', '&amp;')
		.replaceAll('<', '&lt;')
		.replaceAll('>', '&gt;')
		.replaceAll('"', '&quot;');
}
