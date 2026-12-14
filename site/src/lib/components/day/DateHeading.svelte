<script lang="ts">
	import { resolve } from '$app/paths';
	import { Button } from '#lib/components/ui/button/index.js';
	import type { Neighbours } from '#lib/day/load-day.js';
	import { longDate, shortDate } from '#lib/format.js';

	let { date, neighbours }: { date: string; neighbours: Neighbours } = $props();
</script>

<div class="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
	<h1 class="font-serif text-[28px] leading-tight font-semibold sm:text-[38px]">
		Resolution advisories on {longDate(date)}
	</h1>
	{#if neighbours.previous !== null || neighbours.next !== null}
		<nav aria-label="Dates" class="flex items-center gap-2">
			{#if neighbours.previous !== null}
				<Button
					href={resolve('/[date=date]', { date: neighbours.previous })}
					variant="outline"
					class="h-11 min-w-11 bg-card px-3 text-sm font-normal"
					aria-label="Previous date, {longDate(neighbours.previous)}"
				>
					‹ {shortDate(neighbours.previous)}
				</Button>
			{/if}
			{#if neighbours.next !== null}
				<Button
					href={resolve('/[date=date]', { date: neighbours.next })}
					variant="outline"
					class="h-11 min-w-11 bg-card px-3 text-sm font-normal"
					aria-label="Next date, {longDate(neighbours.next)}"
				>
					{shortDate(neighbours.next)} ›
				</Button>
			{/if}
		</nav>
	{/if}
</div>
