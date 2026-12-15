import { SvelteMap } from 'svelte/reactivity';
import type { Box } from './map-scene';

/** The attribute that marks the element the map and everything over it are placed in. */
const FRAME = 'data-map-frame';

/**
 * The boxes that controls and notes laid over the map cover, in pixels from
 * the frame's top left corner, so labels drawn on the map can keep clear of them.
 */
export class CoveredBoxes {
	readonly #boxes = new SvelteMap<HTMLElement, Box>();

	get all(): Box[] {
		return [...this.#boxes.values()];
	}

	/**
	 * Attach to an element laid over the map to keep its box while it is
	 * shown. The box is measured again whenever the element or the frame is resized.
	 */
	readonly cover = (element: HTMLElement): (() => void) => {
		const frame = element.closest<HTMLElement>(`[${FRAME}]`);
		if (frame === null) throw new Error(`an element laid over the map must be inside [${FRAME}]`);
		const measure = (): void => {
			this.#boxes.set(element, boxWithin(element, frame));
		};
		const observer = new ResizeObserver(measure);
		observer.observe(element);
		observer.observe(frame);
		measure();
		return () => {
			observer.disconnect();
			this.#boxes.delete(element);
		};
	};
}

function boxWithin(element: HTMLElement, frame: HTMLElement): Box {
	const box = element.getBoundingClientRect();
	const origin = frame.getBoundingClientRect();
	return {
		left: box.left - origin.left,
		top: box.top - origin.top,
		right: box.right - origin.left,
		bottom: box.bottom - origin.top
	};
}
