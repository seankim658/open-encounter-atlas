<script lang="ts">
	import AircraftName from '#lib/components/day/AircraftName.svelte';
	import MapMarkDot from '#lib/components/day/MapMarkDot.svelte';
	import type { MapMark } from '#lib/day/day-map.js';
	import { encounterClosest, eventSummary } from '#lib/day/event-summary.js';
	import { utcClock } from '#lib/format.js';

	let {
		marks,
		military,
		onchoose,
		onpoint
	}: {
		marks: readonly MapMark[];
		military: ReadonlySet<string>;
		onchoose: (mark: MapMark) => void;
		/** Called with the mark of the row the visitor is on, or null when they leave it. */
		onpoint: (mark: MapMark | null) => void;
	} = $props();

	function timeOf(mark: MapMark): string {
		const [first] = mark.events;
		return first === undefined ? '' : utcClock(first.start_utc).slice(0, 5);
	}

	function distanceOf(mark: MapMark): string {
		const [first, second] = mark.events;
		if (first === undefined || mark.kind === 'no-threat') return 'no threat';
		const closest =
			second === undefined
				? eventSummary(first, mark.events).closest
				: encounterClosest([first, second]);
		return closest.kind === 'measured' ? closest.horizontal : 'not computed';
	}
</script>

<ul class="flex flex-col p-1 text-sm">
	{#each marks as mark (mark.key)}
		<li>
			<button
				type="button"
				class="grid min-h-11 w-full grid-cols-[18px_44px_minmax(0,1fr)_auto] items-center gap-2.5 rounded-md px-2.5 py-1.5 text-left hover:bg-muted focus-visible:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
				onclick={() => {
					onchoose(mark);
				}}
				onpointerenter={() => {
					onpoint(mark);
				}}
				onpointerleave={() => {
					onpoint(null);
				}}
				onfocus={() => {
					onpoint(mark);
				}}
				onblur={() => {
					onpoint(null);
				}}
			>
				<span class="justify-self-center" aria-hidden="true">
					<MapMarkDot kind={mark.kind} busy={false} />
				</span>
				<span class="font-mono text-[13px]">{timeOf(mark)}</span>
				<span class="flex flex-col">
					{#each mark.events as event (event.event_key)}
						<AircraftName callsign={event.callsign} military={military.has(event.address)} />
					{/each}
				</span>
				<span class="font-mono text-xs whitespace-nowrap text-muted-foreground">
					{distanceOf(mark)}
				</span>
			</button>
		</li>
	{/each}
</ul>
