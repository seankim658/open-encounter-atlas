/** How far two fingers' midpoint must travel before their drag counts as a pan, in CSS pixels. */
export const PAN_THRESHOLD_PX = 48;

type Point = { x: number; y: number };

/**
 * Decide when the visitor's drag stops following an aircraft.
 *
 * A mouse or one-finger drag stops it at once. Two fingers stop it only
 * once their midpoint has moved far enough to be a pan, since a pinch
 * always drifts a little.
 */
export class FollowBreak {
	#start: Point | null = null;

	/** Return whether a drag that starts with EVENT stops following. */
	begins(event: Event): boolean {
		this.#start = midpoint(event);
		return this.#start === null;
	}

	/** Return whether a drag that moves with EVENT stops following. */
	moves(event: Event): boolean {
		if (this.#start === null) return false;
		const now = midpoint(event);
		const isPan =
			now === null || Math.hypot(now.x - this.#start.x, now.y - this.#start.y) >= PAN_THRESHOLD_PX;
		if (isPan) this.#start = null;
		return isPan;
	}

	ends(): void {
		this.#start = null;
	}
}

/** Return the midpoint of two or more fingers, or null for a mouse or one finger. */
function midpoint(event: Event): Point | null {
	if (!('touches' in event)) return null;
	const touches = Array.from((event as TouchEvent).touches);
	if (touches.length < 2) return null;
	let x = 0;
	let y = 0;
	for (const touch of touches) {
		x += touch.clientX;
		y += touch.clientY;
	}
	return { x: x / touches.length, y: y / touches.length };
}
