<script lang="ts">
	import DayView from '#lib/components/day/DayView.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

<svelte:head>
	<title>Open Encounter Atlas</title>
</svelte:head>

<main class="mx-auto box-border max-w-[1440px] px-4 pt-6 pb-10 sm:px-8">
	{#if data.latest === null}
		<h1 class="font-serif text-3xl font-semibold">No dates published yet</h1>
		<p class="mt-3 max-w-[64ch] text-[17px] leading-relaxed text-ink-soft">
			No date has published files yet, so there are no advisory events to list.
		</p>
	{:else}
		<DayView day={data.latest} base={data.base} latest />
	{/if}
</main>
