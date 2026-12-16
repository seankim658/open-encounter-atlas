<script lang="ts">
	import type { EventRow } from '#lib/data/published-columns.js';
	import {
		bandMarks,
		dayFraction,
		hourCounts,
		MAX_MARKS,
		placeBandLabels
	} from '#lib/day/hour-band.js';
	import { utcClock, wholeNumber } from '#lib/format.js';

	let {
		date,
		events,
		moment = null
	}: {
		date: string;
		events: readonly EventRow[] | null;
		/** A time to mark across the band, in milliseconds, with its label. */
		moment?: { time: number; label: string } | null;
	} = $props();

	// Past this far across the band, the moment's label sits left of its line.
	const LABEL_FLIP = 0.75;

	// Before the band is measured, labels are placed as if it were a phone's width.
	let width = $state(300);

	const momentAt = $derived(moment === null ? 0 : dayFraction(moment.time, date));
	const marks = $derived(events === null ? [] : bandMarks(events, date));
	const byHour = $derived(events !== null && marks.length > MAX_MARKS);
	const counts = $derived(byHour && events !== null ? hourCounts(events, date) : []);
	const busiest = $derived(Math.max(1, ...counts));
	const labels = $derived(placeBandLabels(marks, width));
	const note = $derived.by(() => {
		if (events === null) return 'No data for any hour';
		if (events.length === 0) return 'Read in full, every hour';
		return byHour ? 'Events by hour of first message' : 'First message of each event';
	});
	const summary = $derived.by(() => {
		if (events === null) return 'No data for any hour of this date.';
		const [first] = events;
		const last = events.at(-1);
		if (first === undefined || last === undefined) {
			return 'The archive was read for every hour of this date, and no advisory events began.';
		}
		const count = events.length === 1 ? '1 event' : `${wholeNumber(events.length)} events`;
		const span = `${count}, the first at ${utcClock(first.start_utc)} and the last at ${utcClock(last.start_utc)} UTC.`;
		if (!byHour) return span;
		const hour = counts.indexOf(busiest);
		return `${span} The busiest hour began at ${String(hour).padStart(2, '0')}:00, with ${wholeNumber(busiest)}.`;
	});
</script>

<section
	aria-labelledby="hour-band-heading"
	class="flex flex-col gap-2 rounded-lg border border-border bg-card px-4 py-4 sm:px-6"
>
	<div class="flex items-baseline justify-between gap-3">
		<h2
			id="hour-band-heading"
			class="text-xs font-semibold tracking-[0.08em] text-muted-foreground uppercase"
		>
			When
		</h2>
		<p class="text-[13px] text-muted-foreground">{note}</p>
	</div>
	<!-- Each hour label sits over its place on the band below, which is inset the same way. -->
	<div class="relative mx-2.5 h-4 font-mono text-xs text-muted-foreground" aria-hidden="true">
		<span class="absolute left-0">00</span>
		<span class="absolute left-1/4 -translate-x-1/2 max-sm:hidden">06</span>
		<span class="absolute left-1/2 -translate-x-1/2">12</span>
		<span class="absolute left-3/4 -translate-x-1/2 max-sm:hidden">18</span>
		<span class="absolute right-0">24 UTC</span>
	</div>
	<div
		aria-hidden="true"
		class={[
			'relative h-10 rounded border sm:h-11',
			events === null ? 'border-input bg-hatch' : 'border-border bg-row-tint'
		]}
	>
		<!-- Inset, so a mark at either end of the day stays inside the band. -->
		<div class="absolute inset-x-2.5 inset-y-0" bind:clientWidth={width}>
			{#if events !== null}
				{#each [25, 50, 75] as quarter (quarter)}
					<span class="absolute inset-y-0 w-px bg-rule" style:left="{quarter}%"></span>
				{/each}
			{/if}
			{#if byHour}
				<div class="absolute inset-x-0 top-1 bottom-0 flex items-end gap-px">
					{#each counts as count, hour (hour)}
						<span
							class="min-h-0.5 flex-1 rounded-t-sm bg-advisory/70"
							class:invisible={count === 0}
							style:height="{(count / busiest) * 100}%"
						></span>
					{/each}
				</div>
			{:else}
				{#each marks as mark, index (mark.key)}
					{@const label = labels[index]}
					<span
						class={[
							'absolute top-1/2 -translate-x-1/2 -translate-y-1/2 rounded-full',
							mark.kind === 'encounter' &&
								'grid size-[18px] place-items-center border-[1.5px] border-foreground bg-card',
							mark.kind === 'threat-named' && 'size-2.5 bg-advisory',
							mark.kind === 'no-threat' && 'size-2.5 border-2 border-advisory bg-card'
						]}
						style:left="{mark.at * 100}%"
					>
						{#if mark.kind === 'encounter'}
							<span class="size-2 rounded-full bg-advisory"></span>
						{/if}
					</span>
					{#if label !== undefined}
						<span
							class={[
								'absolute top-1/2 -translate-y-1/2 font-mono text-xs whitespace-nowrap',
								label.anchor === 'end' && '-translate-x-full'
							]}
							style:left="{label.x}px"
						>
							{mark.label}
						</span>
					{/if}
				{/each}
			{/if}
			{#if moment !== null}
				<span
					class="absolute -inset-y-1.5 w-0.5 -translate-x-1/2 bg-foreground"
					style:left="{momentAt * 100}%"
				></span>
				<span
					class={[
						'absolute top-1/2 -translate-y-1/2 rounded border border-border bg-card px-2 py-0.5 font-mono text-xs whitespace-nowrap',
						momentAt > LABEL_FLIP ? '-translate-x-[calc(100%+8px)]' : 'translate-x-2'
					]}
					style:left="{momentAt * 100}%"
				>
					{moment.label}
				</span>
			{/if}
		</div>
	</div>
	<p class="sr-only">{summary}</p>
</section>
