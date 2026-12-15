/**
 * Where a bottom sheet settles after it is dragged. Its top edge moves
 * between an open and a closed place, in pixels from the top of its frame.
 */

export interface SheetSpan {
	open: number;
	closed: number;
}

/** Speed, in pixels per millisecond, past which a flick decides where the sheet goes. */
const FLICK_SPEED = 0.4;

/** Keep TOP between the open and closed places. */
export function clampTop(top: number, span: SheetSpan): number {
	return Math.min(span.closed, Math.max(span.open, top));
}

/**
 * Whether a sheet let go with its top at TOP, moving at VELOCITY (negative
 * upwards), settles open. A flick goes its way; otherwise the nearer place wins.
 */
export function settlesOpen(top: number, velocity: number, span: SheetSpan): boolean {
	if (velocity <= -FLICK_SPEED) return true;
	if (velocity >= FLICK_SPEED) return false;
	return top < (span.open + span.closed) / 2;
}
