<script lang="ts">
	import { resolve } from '$app/paths';
	import DayView from '#lib/components/day/DayView.svelte';
	import { longDate } from '#lib/format.js';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const later = $derived(data.latest.later);
</script>

<svelte:head>
	<title>Open Encounter Atlas</title>
</svelte:head>

<main class="mx-auto box-border max-w-[1440px] px-4 pt-6 pb-10 sm:px-8">
	<p class="max-w-[64ch] text-[17px] leading-relaxed text-ink-soft">
		Collision avoidance advisories broadcast over the US, replayed from public data and updated
		nightly.
	</p>
	{#if later.length > 0}
		<p class="mt-3 max-w-[72ch] text-sm leading-relaxed text-ink-soft">
			Later dates have no data yet:
			{#each later as entry, index (entry.date)}
				<a href={resolve('/[date=date]', { date: entry.date })}>{longDate(entry.date)}</a>{index <
				later.length - 1
					? ', '
					: '.'}
			{/each}
			Late releases are picked up for up to 30 days.
		</p>
	{/if}
	<div class="mt-6">
		{#if data.latest.day === null}
			<h1 class="font-serif text-3xl font-semibold">No dates published yet</h1>
			<p class="mt-3 max-w-[64ch] text-[17px] leading-relaxed text-ink-soft">
				No date has published files yet, so there are no advisory events to list.
			</p>
		{:else}
			<DayView day={data.latest.day} base={data.base} />
		{/if}
	</div>
</main>
