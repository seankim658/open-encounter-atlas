import { SvelteMap } from 'svelte/reactivity';
import type { Box } from './map-scene';

/**
 * The boxes that controls and panels laid over the map cover, in pixels from
 * the map's top left corner, so labels drawn on the map can keep clear of them.
 * An element counts wherever it sits in the page, as long as it overlaps the map.
 */
export class CoveredBoxes {
	readonly #boxes = new SvelteMap<HTMLElement, Box>();
	// Measuring needs no reactivity, so this is a plain list.
	#measures: { element: HTMLElement; measure: () => void }[] = [];
	#frame: HTMLElement | null = null;
	#frameObserver: ResizeObserver | null = null;

	get all(): Box[] {
		return [...this.#boxes.values()];
	}

	/** Attach to the element the map is drawn in. Boxes are measured from its corner. */
	readonly frame = (element: HTMLElement): (() => void) => {
		this.#frame = element;
		this.#frameObserver = new ResizeObserver(() => {
			this.#measureAll();
		});
		this.#frameObserver.observe(element);
		this.#measureAll();
		return () => {
			this.#frameObserver?.disconnect();
			this.#frameObserver = null;
			this.#frame = null;
		};
	};

	/**
	 * Attach to an element laid over the map to keep its box while it is
	 * shown. The box is measured again whenever the element or the map is resized.
	 */
	readonly cover = (element: HTMLElement): (() => void) => {
		const measure = (): void => {
			if (this.#frame !== null) this.#boxes.set(element, boxWithin(element, this.#frame));
		};
		const observer = new ResizeObserver(measure);
		observer.observe(element);
		this.#measures.push({ element, measure });
		measure();
		return () => {
			observer.disconnect();
			this.#measures = this.#measures.filter((each) => each.element !== element);
			this.#boxes.delete(element);
		};
	};

	#measureAll(): void {
		for (const { measure } of this.#measures) measure();
	}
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
