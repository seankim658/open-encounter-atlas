<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import DateHeading from '#lib/components/day/DateHeading.svelte';
	import DayFiles from '#lib/components/day/DayFiles.svelte';
	import EventList from '#lib/components/day/EventList.svelte';
	import NoDataNotice from '#lib/components/day/NoDataNotice.svelte';
	import { parseListOptions, writeListOptions, type ListOptions } from '#lib/day/event-list.js';
	import type { DayData } from '#lib/day/load-day.js';

	let { day, base }: { day: DayData; base: URL } = $props();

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

<DateHeading date={day.date} neighbours={day.neighbours} />
<div class="mt-6">
	{#if day.status === 'no-data'}
		<NoDataNotice entry={day.entry} />
	{:else if day.events.length === 0}
		<section
			aria-labelledby="no-events-heading"
			class="max-w-[72ch] rounded-lg border border-border bg-card p-5 sm:p-6"
		>
			<p class="mb-1.5 text-xs font-semibold tracking-[0.08em] text-muted-foreground uppercase">
				Source status: ok
			</p>
			<h2 id="no-events-heading" class="font-serif text-2xl font-semibold">No advisory events</h2>
			<p class="mt-2 text-[17px] leading-relaxed text-ink-soft">
				The archive release for this date was read, and no aircraft in it broadcast a resolution
				advisory whose first position is in the contiguous US.
			</p>
		</section>
	{:else}
		<EventList events={day.events} {options} onchange={setOptions} />
	{/if}
	{#if day.status === 'ok'}
		<DayFiles entry={day.entry} {base} dictionaryPath={day.dictionaryPath} />
	{/if}
</div>
