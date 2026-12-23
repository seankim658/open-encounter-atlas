import type { MapMark } from '#lib/day/day-map.js';

/**
 * What a visitor has open on the date map: the marks a click picked up, then
 * the one whose card shows. A lone mark opens its card at once.
 */
export class MapSelection {
	/** The marks of the date shown, which a visitor can pick from. */
	readonly marks: readonly MapMark[];
	/** The marks under the pointer, which a click would pick up. */
	hovered: readonly MapMark[] = $state.raw([]);
	/** The marks picked up, none when nothing is open. */
	picked: readonly MapMark[] = $state.raw([]);
	/** The mark whose card shows, or null while the picked marks are listed. */
	chosen: MapMark | null = $state.raw(null);
	/** Where the list's top was when a card opened from it, so the card opens in the same place. */
	listTop: number | null = $state(null);
	/** The mark of the list row the visitor is on. */
	pointed: MapMark | null = $state.raw(null);

	constructor(marks: readonly MapMark[]) {
		this.marks = marks;
	}

	/** Open what MARKS hold, or close what is open when there are none. */
	pick(marks: readonly MapMark[]): void {
		this.picked = marks;
		this.chosen = marks.length === 1 ? (marks[0] ?? null) : null;
		this.listTop = null;
		this.pointed = null;
	}

	/** Show the card of MARK, chosen from the list whose top was at LIST_TOP. */
	choose(mark: MapMark, listTop: number): void {
		this.chosen = mark;
		this.listTop = listTop;
		this.pointed = null;
	}

	/** Go back from a card to the list it was chosen from, or close when there is none. */
	back(): void {
		this.pick(this.chosen !== null && this.picked.length > 1 ? this.picked : []);
	}

	close(): void {
		this.pick([]);
	}
}
