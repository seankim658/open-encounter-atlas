/**
 * The state of one replay: the moment it shows, whether it plays, how fast,
 * and how much of the clip the scrubber spans. Every part of the page reads
 * the same state, so the scrubber, chart and readouts always agree.
 */

import {
	adjacentMark,
	advance,
	clamp,
	followWindow,
	initialWindow,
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

	/** Replay CLIP from START, with MARKS to step between and the default window about CENTRE. */
	constructor(clip: Span, marks: readonly Mark[], options: { start: number; centre: number }) {
		this.clip = clip;
		this.marks = marks;
		this.#centre = options.centre;
		this.#now = clamp(options.start, clip);
		this.#window = initialWindow(this.#now, this.#mode, clip, this.#centre);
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
		this.#window = initialWindow(this.#now, mode, this.clip, this.#centre);
	}

	seek(time: number): void {
		this.#moveTo(clamp(time, this.clip));
	}

	play(): void {
		if (this.playing) return;
		if (this.#now >= this.clip.end) this.#moveTo(this.clip.start);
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
				if (time !== undefined) this.seek(time);
				break;
			}
			case 'edge':
				this.seek(action.edge === 'start' ? this.clip.start : this.clip.end);
				break;
			case 'toggle':
				this.toggle();
				break;
		}
	}

	#moveTo(time: number): void {
		this.#now = time;
		this.#window = followWindow(this.#window, time, this.clip);
	}

	/** Stop playing, for when the page showing this replay goes away. */
	destroy(): void {
		this.pause();
	}

	#tick = (timestamp: number): void => {
		const elapsed = this.#lastFrameAt === undefined ? 0 : timestamp - this.#lastFrameAt;
		this.#lastFrameAt = timestamp;
		const next = advance(this.#now, elapsed, this.speed, this.clip);
		this.#moveTo(next.now);
		if (next.ended) {
			this.pause();
			return;
		}
		this.#frame = requestAnimationFrame(this.#tick);
	};
}
