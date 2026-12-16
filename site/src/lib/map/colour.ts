/** Colours as WebGL layers take them, from the site's hex design tokens. */

export type Rgba = [number, number, number, number];

const HEX = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i;

/** Return COLOUR, a hex colour, as red, green, blue and alpha from 0 to 255 at OPACITY. */
export function rgba(colour: string, opacity: number): Rgba {
	const match = HEX.exec(colour.trim());
	if (match?.[1] === undefined) {
		throw new Error(`a map colour must be a hex colour such as #b4530a, got ${colour}`);
	}
	if (!(opacity >= 0 && opacity <= 1)) {
		throw new RangeError(`an opacity must be from 0 to 1, got ${String(opacity)}`);
	}
	const six = match[1].length === 3 ? match[1].replace(/./g, '$&$&') : match[1];
	const channel = (at: number): number => parseInt(six.slice(at, at + 2), 16);
	return [channel(0), channel(2), channel(4), Math.round(opacity * 255)];
}
