/**
 * The state of one replay: the moment it shows, whether it plays, how fast,
 * and how much of the clip the scrubber spans. Every part of the page reads
 * the same state, so the scrubber, chart and readouts always agree.
 *
 * The scrubber spans a fixed window: four minutes about the closest approach,
 * or the whole clip. The moment stays inside it, so playing stops at its end
 * and dragging never moves it. Jumping to a moment outside the four minutes
 * widens the window to the whole clip.
 */

import {
	adjacentMark,
	advance,
	clamp,
	windowFor,
	type KeyAction,
	type Mark,
	type RangeMode,
	type Span,
	type Speed
} from './timeline';

export class ReplayState {
	playing = $state(false);
	speed = $state<Speed>(4);
	readonly clip: Span;
	readonly marks: readonly Mark[];
	readonly #centre: number;
	#now = $state(0);
	#mode = $state<RangeMode>('focus');
	#window = $state<Span>({ start: 0, end: 0 });
	#frame: number | undefined;
	#lastFrameAt: number | undefined;

	/**
	 * Replay CLIP from START, with MARKS to step between and the four-minute
	 * window about CENTRE, or the whole clip when START lies outside it.
	 */
	constructor(clip: Span, marks: readonly Mark[], options: { start: number; centre: number }) {
		this.clip = clip;
		this.marks = marks;
		this.#centre = options.centre;
		const start = clamp(options.start, clip);
		const focus = windowFor('focus', clip, options.centre);
		this.#mode = start >= focus.start && start <= focus.end ? 'focus' : 'clip';
		this.#window = windowFor(this.#mode, clip, options.centre);
		this.#now = start;
		this.#frame = undefined;
		this.#lastFrameAt = undefined;
	}

	/** The moment the replay shows. */
	get now(): number {
		return this.#now;
	}

	/** The stretch of the clip the scrubber spans. */
	get window(): Span {
		return this.#window;
	}

	/** Whether the scrubber spans four minutes or the whole clip. */
	get mode(): RangeMode {
		return this.#mode;
	}

	set mode(mode: RangeMode) {
		this.#mode = mode;
		this.#window = windowFor(mode, this.clip, this.#centre);
		this.#now = clamp(this.#now, this.#window);
	}

	/** Move to TIME, kept inside the window, as dragging the scrubber or stepping does. */
	seek(time: number): void {
		this.#now = clamp(time, this.#window);
	}

	/** Move to TIME, widening the window to the whole clip when TIME lies outside it. */
	jump(time: number): void {
		if (time < this.#window.start || time > this.#window.end) this.mode = 'clip';
		this.seek(time);
	}

	play(): void {
		if (this.playing) return;
		if (this.#now >= this.#window.end) this.#now = this.#window.start;
		this.playing = true;
		this.#lastFrameAt = undefined;
		this.#frame = requestAnimationFrame(this.#tick);
	}

	pause(): void {
		this.playing = false;
		if (this.#frame !== undefined) cancelAnimationFrame(this.#frame);
		this.#frame = undefined;
	}

	toggle(): void {
		if (this.playing) this.pause();
		else this.play();
	}

	/** Carry out what a key on the scrubber asks for. */
	apply(action: KeyAction): void {
		switch (action.kind) {
			case 'step':
				this.seek(this.now + action.seconds * 1000);
				break;
			case 'mark': {
				const time = adjacentMark(this.marks, this.now, action.direction);
				if (time !== undefined) this.jump(time);
				break;
			}
			case 'edge':
				this.seek(action.edge === 'start' ? this.#window.start : this.#window.end);
				break;
			case 'toggle':
				this.toggle();
				break;
		}
	}

	/** Stop playing, for when the page showing this replay goes away. */
	destroy(): void {
		this.pause();
	}

	#tick = (timestamp: number): void => {
		const elapsed = this.#lastFrameAt === undefined ? 0 : timestamp - this.#lastFrameAt;
		this.#lastFrameAt = timestamp;
		const next = advance(this.#now, elapsed, this.speed, this.#window);
		this.#now = next.now;
		if (next.ended) {
			this.pause();
			return;
		}
		this.#frame = requestAnimationFrame(this.#tick);
	};
}
