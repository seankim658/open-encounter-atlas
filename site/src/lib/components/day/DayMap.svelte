<script lang="ts">
	import { MediaQuery } from 'svelte/reactivity';
	import MapEventPanel from '#lib/components/day/MapEventPanel.svelte';
	import MapMarkDot from '#lib/components/day/MapMarkDot.svelte';
	import { MapSelection } from '#lib/components/day/map-selection.svelte.js';
	import type { EventRow } from '#lib/data/published-columns.js';
	import {
		AIRPORT_MARKS,
		DAY_MAP,
		mapMarks,
		placeAirportCodes,
		placeMapLabels,
		type MapMark
	} from '#lib/day/day-map.js';
	import { pickMarks, ringAround } from '#lib/day/map-pick.js';
	import { MAX_MARKS } from '#lib/day/hour-band.js';
	import { utcClock, wholeNumber } from '#lib/format.js';

	let {
		events,
		military,
		class: className = ''
	}: {
		events: readonly EventRow[] | null;
		/** The addresses adsb.lol's database flags as military. */
		military: ReadonlySet<string>;
		class?: string;
	} = $props();

	const id = $props.id();
	// Before the map is measured, labels are placed as if it were a phone's width.
	let width = $state(340);

	const height = $derived((width * DAY_MAP.height) / DAY_MAP.width);
	const marks = $derived(events === null ? [] : mapMarks(events));
	const busy = $derived(marks.length > MAX_MARKS);
	const labels = $derived(busy ? [] : placeMapLabels(marks, width, height));
	// On a busy day the codes lie over the marks, which are too many to keep clear of.
	const codes = $derived(
		placeAirportCodes(AIRPORT_MARKS, busy ? { marks: [], labels: [] } : { marks, labels }, {
			width,
			height
		})
	);
	// Marks are too small to tap, so only a wide screen with a mouse opens events from the map.
	// The event list reaches the same replays everywhere, and from the keyboard.
	const clickable = new MediaQuery('(min-width: 1024px) and (hover: hover) and (pointer: fine)');
	const drawn = $derived({ width, height, busy });
	// Another date's marks start with nothing open.
	const selection = $derived(new MapSelection(marks));
	const open = $derived(clickable.current && selection.picked.length > 0);
	const ringed = $derived(selection.hovered.length > 0 ? selection.hovered : selection.picked);
	const ring = $derived(ringed.length > 0 ? ringAround(ringed, drawn) : null);
	const highlighted = $derived(
		selection.pointed ?? (selection.picked.length > 1 ? selection.chosen : null)
	);
	// The panel already names what is picked, so only other marks get a label then.
	const labelled = $derived(
		selection.hovered.length > 0 &&
			!(
				selection.hovered.length === selection.picked.length &&
				selection.hovered.every((mark) => selection.picked.includes(mark))
			)
	);
	const TIP_HEIGHT = 28;
	/** Half the widest hover label, which keeps it inside the map. */
	const TIP_HALF = 130;

	function marksAt(event: MouseEvent & { currentTarget: HTMLElement }): MapMark[] {
		const box = event.currentTarget.getBoundingClientRect();
		return pickMarks(
			selection.marks,
			{ x: event.clientX - box.left, y: event.clientY - box.top },
			drawn
		);
	}

	function onKeydown(event: KeyboardEvent): void {
		if (event.key === 'Escape' && open && !event.defaultPrevented) selection.back();
	}

	function hoverLabel(hovered: readonly MapMark[]): string {
		const found = hovered.flatMap((mark) => mark.events);
		const [first] = found;
		if (first === undefined) return '';
		if (hovered.length > 1) return `${String(found.length)} events here`;
		const names = found.map((event) => event.callsign ?? event.address).join(' and ');
		return `${utcClock(first.start_utc).slice(0, 5)} · ${names}`;
	}

	const summary = $derived.by(() => {
		const map = 'Map of the contiguous US with state lines and large hub airports';
		if (events === null) return `${map}, hatched: no data for this date.`;
		if (events.length === 0) return `${map}, with no advisory events.`;
		const count = events.length === 1 ? '1 event' : `${wholeNumber(events.length)} events`;
		return `${map}, marking where each of the date's ${count} began.`;
	});
</script>

<svelte:window onkeydown={onKeydown} />

<section
	aria-label="Where"
	class="flex flex-col overflow-hidden rounded-lg border border-border bg-card {className}"
>
	<p class="sr-only">{summary}</p>
	<div class="flex flex-1 items-center bg-water">
		<div
			class="relative w-full"
			style:aspect-ratio="{DAY_MAP.width} / {DAY_MAP.height}"
			bind:clientWidth={width}
		>
			<div
				class={[
					'absolute inset-0',
					clickable.current && selection.hovered.length > 0 && 'cursor-pointer'
				]}
				aria-hidden="true"
				onpointermove={(event) => {
					if (clickable.current) selection.hovered = marksAt(event);
				}}
				onpointerleave={() => {
					selection.hovered = [];
				}}
				onclick={(event) => {
					if (clickable.current) selection.pick(marksAt(event));
				}}
			>
				<svg
					viewBox="0 0 {DAY_MAP.width} {DAY_MAP.height}"
					class="absolute inset-0 size-full"
					role="presentation"
				>
					<defs>
						<pattern
							id="{id}-hatch"
							width="8"
							height="8"
							patternUnits="userSpaceOnUse"
							patternTransform="rotate(45)"
						>
							<rect width="8" height="8" class="fill-ground" />
							<line x1="0" y1="0" x2="0" y2="8" class="stroke-hatch" stroke-width="2.5" />
						</pattern>
					</defs>
					<path
						d={DAY_MAP.path}
						fill-rule="evenodd"
						class={events === null ? 'stroke-input' : 'fill-ground stroke-input'}
						fill={events === null ? `url(#${id}-hatch)` : undefined}
						stroke-width="1"
					/>
					<path
						d={DAY_MAP.statesPath}
						fill="none"
						class="stroke-input"
						stroke-width="0.75"
						stroke-linejoin="round"
						vector-effect="non-scaling-stroke"
					/>
				</svg>
				{#each AIRPORT_MARKS as airport (airport.code)}
					<span
						class="absolute size-[5px] -translate-1/2 bg-muted-foreground"
						style:left="{airport.x * 100}%"
						style:top="{airport.y * 100}%"
					></span>
				{/each}
				{#each marks as mark, index (mark.key)}
					{@const label = labels[index]}
					<span
						class={[
							'absolute -translate-1/2 rounded-full transition-opacity',
							open && !selection.picked.includes(mark) && 'opacity-40',
							open && mark === highlighted && 'z-1 outline-2 outline-offset-2 outline-foreground'
						]}
						style:left="{mark.x * 100}%"
						style:top="{mark.y * 100}%"
					>
						<MapMarkDot kind={mark.kind} {busy} />
					</span>
					{#if label !== undefined}
						<span
							class={[
								'absolute -translate-y-1/2 text-xs whitespace-nowrap [text-shadow:0_0_3px_var(--card),0_0_3px_var(--card),0_0_3px_var(--card)]',
								label.anchor === 'end' && '-translate-x-full'
							]}
							style:left="{label.x}px"
							style:top="{label.y}px"
						>
							{mark.label}
						</span>
					{/if}
				{/each}
				{#each AIRPORT_MARKS as airport, index (airport.code)}
					{@const code = codes[index]}
					{#if code !== undefined}
						<span
							class={[
								'absolute -translate-y-1/2 font-mono text-[11px] font-medium whitespace-nowrap text-muted-foreground [text-shadow:0_0_3px_var(--ground),0_0_3px_var(--ground),0_0_3px_var(--ground)]',
								code.anchor === 'end' && '-translate-x-full',
								code.anchor === 'middle' && '-translate-x-1/2'
							]}
							style:left="{code.x}px"
							style:top="{code.y}px"
							title={airport.name}
						>
							{airport.code}
						</span>
					{/if}
				{/each}
				{#if events === null || events.length === 0}
					<p
						class="absolute top-1/2 left-1/2 -translate-1/2 rounded-md border border-border bg-card px-3.5 py-2 text-sm font-medium whitespace-nowrap sm:text-[15px]"
					>
						{events === null ? 'No data for this date' : 'No advisory events on this date'}
					</p>
				{/if}
			</div>
			{#if clickable.current && ring !== null}
				<span
					class="pointer-events-none absolute -translate-1/2 rounded-full border-[1.5px] border-foreground"
					style:left="{ring.x}px"
					style:top="{ring.y}px"
					style:width="{ring.radius * 2}px"
					style:height="{ring.radius * 2}px"
					aria-hidden="true"
				></span>
				{#if labelled}
					{@const above = ring.y - ring.radius - TIP_HEIGHT - 6}
					<span
						class="pointer-events-none absolute z-20 -translate-x-1/2 rounded-md bg-foreground px-2.5 text-[13px] leading-7 font-medium whitespace-nowrap text-card"
						style:left="{Math.max(TIP_HALF, Math.min(ring.x, width - TIP_HALF))}px"
						style:top="{above < 0 ? ring.y + ring.radius + 6 : above}px"
						aria-hidden="true"
					>
						{hoverLabel(selection.hovered)}
					</span>
				{/if}
			{/if}
			{#if open}
				<!-- Each view opens anew, so focus moves to it and Tab goes on from there. -->
				{#key selection.chosen ?? selection.picked}
					<MapEventPanel
						{selection}
						ring={ringAround(selection.picked, drawn)}
						map={drawn}
						{military}
					/>
				{/key}
			{/if}
		</div>
	</div>
	{#if events !== null && events.length > 0}
		<div class="flex flex-col gap-1.5 border-t border-rule px-4 py-3 text-[13px] text-ink-soft">
			<ul class="flex flex-wrap gap-x-4 gap-y-1.5" aria-label="Map key">
				<li class="inline-flex items-center gap-1.5">
					<span class="size-2.5 rounded-full bg-advisory" aria-hidden="true"></span>Threat named
				</li>
				<li class="inline-flex items-center gap-1.5">
					<span class="size-2.5 rounded-full border-2 border-advisory bg-card" aria-hidden="true"
					></span>No threat named
				</li>
				<li class="inline-flex items-center gap-1.5">
					<span
						class="grid size-4 place-items-center rounded-full border-[1.5px] border-foreground"
						aria-hidden="true"
					>
						<span class="size-2 rounded-full bg-advisory"></span>
					</span>Encounter, both advised
				</li>
				<li class="inline-flex items-center gap-1.5">
					<span class="grid size-2.5 place-items-center" aria-hidden="true">
						<span class="size-[5px] bg-muted-foreground"></span>
					</span>Large hub airport
				</li>
				{#if clickable.current}
					<li class="ml-auto text-muted-foreground">Click a mark for details</li>
				{/if}
			</ul>
			<p class="text-xs text-muted-foreground">
				Counts follow traffic and receiver coverage, so a busy day is not a less safe day.
			</p>
		</div>
	{/if}
</section>
