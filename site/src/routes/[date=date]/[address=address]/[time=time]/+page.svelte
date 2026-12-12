<script lang="ts">
	import AdvisoryTable from '#lib/components/replay/AdvisoryTable.svelte';
	import AircraftPanel from '#lib/components/replay/AircraftPanel.svelte';
	import EventHeading from '#lib/components/replay/EventHeading.svelte';
	import SourceSection from '#lib/components/replay/SourceSection.svelte';
	import { longDate } from '#lib/format.js';
	import { headline } from '#lib/replay/event-view.js';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const replay = $derived(data.replay);
	const title = $derived(
		replay.status === 'ok' ? headline(replay.view) : `No data for ${longDate(data.date)}`
	);
</script>

<svelte:head>
	<title>{title} · Open Encounter Atlas</title>
</svelte:head>

<main class="mx-auto box-border max-w-[1440px] px-4 pt-6 pb-10 sm:px-8">
	{#if replay.status === 'ok'}
		<EventHeading view={replay.view} config={replay.config} />
		<div class="flex flex-wrap items-start gap-6">
			<div class="flex min-w-0 flex-[999_1_640px] flex-col gap-4">
				<AdvisoryTable view={replay.view} />
			</div>
			<aside class="flex max-w-[420px] min-w-0 flex-[1_1_360px] flex-col gap-4">
				<AircraftPanel view={replay.view} config={replay.config} />
			</aside>
		</div>
		<SourceSection
			view={replay.view}
			entry={replay.entry}
			config={replay.config}
			base={data.base}
			dictionaryPath={replay.dictionaryPath}
		/>
	{:else}
		<h1 class="font-serif text-3xl font-semibold">No data for {longDate(data.date)}</h1>
		<p class="mt-3 max-w-[64ch] text-[17px] leading-relaxed text-[#2e3540]">
			{#if replay.entry.source_status === 'missing'}
				adsb.lol published no usable archive for this date, so there is no data for it. That is not
				the same as a day without advisories.
			{:else}
				The archive release for this date could not be used, so there is no data for it. That is not
				the same as a day without advisories.
			{/if}
		</p>
	{/if}
</main>
