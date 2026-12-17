<script lang="ts">
	import type { EventRow } from '#lib/data/published-columns.js';
	import {
		AIRPORT_MARKS,
		DAY_MAP,
		mapMarks,
		placeAirportCodes,
		placeMapLabels
	} from '#lib/day/day-map.js';
	import { MAX_MARKS } from '#lib/day/hour-band.js';
	import { wholeNumber } from '#lib/format.js';

	let { events, class: className = '' }: { events: readonly EventRow[] | null; class?: string } =
		$props();

	const id = $props.id();
	// Before the map is measured, labels are placed as if it were a phone's width.
	let width = $state(340);

	const height = $derived((width * DAY_MAP.height) / DAY_MAP.width);
	const marks = $derived(events === null ? [] : mapMarks(events));
	// A busy day's marks are smaller and see-through, so where they gather reads darker.
	const busy = $derived(marks.length > MAX_MARKS);
	const labels = $derived(busy ? [] : placeMapLabels(marks, width, height));
	// On a busy day the codes lie over the marks, which are too many to keep clear of.
	const codes = $derived(
		placeAirportCodes(AIRPORT_MARKS, busy ? { marks: [], labels: [] } : { marks, labels }, {
			width,
			height
		})
	);
	const summary = $derived.by(() => {
		const map = 'Map of the contiguous US with state lines and large hub airports';
		if (events === null) return `${map}, hatched: no data for this date.`;
		if (events.length === 0) return `${map}, with no advisory events.`;
		const count = events.length === 1 ? '1 event' : `${wholeNumber(events.length)} events`;
		return `${map}, marking where each of the date's ${count} began.`;
	});
</script>

<section
	aria-label="Where"
	class="flex flex-col overflow-hidden rounded-lg border border-border bg-card {className}"
>
	<p class="sr-only">{summary}</p>
	<div class="flex flex-1 items-center bg-water" aria-hidden="true">
		<div
			class="relative w-full"
			style:aspect-ratio="{DAY_MAP.width} / {DAY_MAP.height}"
			bind:clientWidth={width}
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
						'absolute -translate-x-1/2 -translate-y-1/2 rounded-full',
						mark.kind === 'encounter' &&
							(busy
								? 'grid size-3.5 place-items-center border border-foreground bg-card/70'
								: 'grid size-[18px] place-items-center border-[1.5px] border-foreground bg-card'),
						mark.kind === 'threat-named' &&
							(busy ? 'size-2 bg-advisory/60' : 'size-2.5 bg-advisory'),
						mark.kind === 'no-threat' &&
							(busy
								? 'size-2 border-[1.5px] border-advisory/70'
								: 'size-2.5 border-2 border-advisory bg-card')
					]}
					style:left="{mark.x * 100}%"
					style:top="{mark.y * 100}%"
				>
					{#if mark.kind === 'encounter'}
						<span class={['rounded-full bg-advisory', busy ? 'size-1.5' : 'size-2']}></span>
					{/if}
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
			</ul>
			<p class="text-xs text-muted-foreground">
				Counts follow traffic and receiver coverage, so a busy day is not a less safe day.
			</p>
		</div>
	{/if}
</section>
