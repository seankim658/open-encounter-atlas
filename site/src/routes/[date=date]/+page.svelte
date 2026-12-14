<script lang="ts">
	import DayView from '#lib/components/day/DayView.svelte';
	import { longDate } from '#lib/format.js';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

<svelte:head>
	<title>Resolution advisories on {longDate(data.day.date)} · Open Encounter Atlas</title>
</svelte:head>

<main class="mx-auto box-border max-w-[1440px] px-4 pt-6 pb-10 sm:px-8">
	<!-- Each date starts from the options its own address names. -->
	{#key data.day.date}
		<DayView day={data.day} base={data.base} />
	{/key}
</main>
