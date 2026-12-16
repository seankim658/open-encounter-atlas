<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import DateStrip from '#lib/components/day/DateStrip.svelte';
	import DayFiles from '#lib/components/day/DayFiles.svelte';
	import DayNumbers from '#lib/components/day/DayNumbers.svelte';
	import EventList from '#lib/components/day/EventList.svelte';
	import HourBand from '#lib/components/day/HourBand.svelte';
	import NoDataNotice from '#lib/components/day/NoDataNotice.svelte';
	import { parseListOptions, writeListOptions, type ListOptions } from '#lib/day/event-list.js';
	import { dayHeading } from '#lib/day/day-heading.js';
	import type { DayData } from '#lib/day/load-day.js';

	let { day, base, latest = false }: { day: DayData; base: URL; latest?: boolean } = $props();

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
	<div>
		{#if latest}
			<p class="mb-1.5 text-[13px] font-semibold tracking-[0.08em] text-primary uppercase">
				Latest date
			</p>
		{/if}
		<h1 class="font-serif text-[28px] leading-tight font-semibold sm:text-[38px]">
			{dayHeading(day)}
		</h1>
	</div>
	<DateStrip strip={day.strip} date={day.date} range={day.range} />
</div>
<div class="mt-6 flex flex-col gap-5">
	<div class="grid items-start gap-4 md:grid-cols-2 lg:max-w-[880px]">
		{#if day.status === 'no-data'}
			<NoDataNotice entry={day.entry} />
		{:else}
			<DayNumbers events={day.events} />
		{/if}
		<DayFiles entry={day.entry} {base} dictionaryPath={day.dictionaryPath} />
	</div>
	<HourBand date={day.date} events={day.status === 'ok' ? day.events : null} />
	{#if day.status === 'ok' && day.events.length > 0}
		<EventList events={day.events} {options} onchange={setOptions} />
	{/if}
</div>
