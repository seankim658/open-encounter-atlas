<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import DateStrip from '#lib/components/day/DateStrip.svelte';
	import DayFiles from '#lib/components/day/DayFiles.svelte';
	import DayMap from '#lib/components/day/DayMap.svelte';
	import DayNumbers from '#lib/components/day/DayNumbers.svelte';
	import EventList from '#lib/components/day/EventList.svelte';
	import HourBand from '#lib/components/day/HourBand.svelte';
	import NoDataNotice from '#lib/components/day/NoDataNotice.svelte';
	import { parseListOptions, writeListOptions, type ListOptions } from '#lib/day/event-list.js';
	import { militaryAddresses } from '#lib/replay/aircraft-record.js';
	import { dayHeading } from '#lib/day/day-heading.js';
	import type { DayData } from '#lib/day/load-day.js';

	let { day, base }: { day: DayData; base: URL } = $props();

	const military = $derived(militaryAddresses(day.status === 'ok' ? day.aircraft : []));
	const latest = $derived(day.date === day.latest);

	// The list's options are copied into the page address, so going back from a replay restores
	// them. The page keeps its own copy too, so typing never waits on a navigation.
	let options = $state(parseListOptions(page.url.searchParams));

	function setOptions(next: ListOptions): void {
		options = next;
		const url = new URL(page.url.href);
		writeListOptions(url.searchParams, next);
		// Only the query changes, which no load reads, so the page's data is not loaded again.
		// eslint-disable-next-line svelte/no-navigation-without-resolve
		void goto(url, { replace: true, reset: false });
	}
</script>

<div class="flex flex-col gap-4 sm:gap-5">
	<!-- The label keeps its space on every date, so the heading wraps the same way on each and
		nothing below it moves. A phone leaves it out, since the heading needs the width and the
		date strip already marks the date shown. -->
	<div class="flex items-baseline justify-between gap-4">
		<h1 class="min-w-0 font-serif text-[28px] leading-tight font-semibold sm:text-[38px]">
			{dayHeading(day)}
		</h1>
		<p
			class={[
				'hidden shrink-0 text-[13px] font-semibold tracking-[0.08em] whitespace-nowrap text-primary uppercase sm:block',
				!latest && 'invisible'
			]}
		>
			Latest date
		</p>
	</div>
	<DateStrip
		strip={day.strip}
		date={day.date}
		range={day.range}
		latest={day.latest}
		withData={day.withData}
	/>
</div>
<!-- One grid, so a phone can stack the parts in another order without repeating any. On a wide
	screen the map spans the side column's two cards, one of which takes up any slack, so both
	columns end level: the files, or on a date without data the reason why. -->
<div
	class={[
		"mt-5 grid grid-cols-1 gap-4 [grid-template-areas:'map'_'band'_'numbers'_'events'_'files'] sm:gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(340px,420px)] lg:[grid-template-areas:'map_numbers'_'map_files'_'band_band'_'events_events']",
		day.status === 'no-data' ? 'lg:grid-rows-[1fr_auto]' : 'lg:grid-rows-[auto_1fr]'
	]}
>
	<DayMap class="[grid-area:map]" events={day.status === 'ok' ? day.events : null} {military} />
	<div class="[grid-area:numbers]">
		{#if day.status === 'no-data'}
			<NoDataNotice entry={day.entry} />
		{:else}
			<DayNumbers events={day.events} />
		{/if}
	</div>
	<div class="[grid-area:files]">
		<DayFiles entry={day.entry} {base} dictionaryPath={day.dictionaryPath} />
	</div>
	<div class="[grid-area:band]">
		<HourBand date={day.date} events={day.status === 'ok' ? day.events : null} />
	</div>
	{#if day.status === 'ok' && day.events.length > 0}
		<div class="min-w-0 [grid-area:events]">
			<EventList events={day.events} {military} {options} onchange={setOptions} />
		</div>
	{/if}
</div>
