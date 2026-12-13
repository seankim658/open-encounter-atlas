import type { MapPalette } from './map-style';

/** Read the map's colours from the design tokens in effect at ELEMENT. */
export function readPalette(element: Element): MapPalette {
	const style = getComputedStyle(element);
	const token = (name: string) => style.getPropertyValue(`--${name}`).trim();
	return {
		ground: token('ground'),
		water: token('water'),
		foreground: token('foreground'),
		card: token('card'),
		advisory: token('advisory'),
		threat: token('threat'),
		nearby: token('nearby')
	};
}
