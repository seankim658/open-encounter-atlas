<script lang="ts">
	import { resolve } from '$app/paths';
	import type { EventRow } from '#lib/data/published-columns.js';
	import { dayNumbers } from '#lib/day/day-numbers.js';
	import { wholeNumber } from '#lib/format.js';

	let { events }: { events: readonly EventRow[] } = $props();

	const numbers = $derived(dayNumbers(events));
	const closest = $derived(numbers.closest);

	function plural(count: number, one: string, many: string): string {
		return count === 1 ? one : many;
	}
</script>

<section
	aria-labelledby="day-numbers-heading"
	class="flex h-full flex-col gap-3.5 rounded-lg border border-border bg-card px-5 py-5 sm:px-6"
>
	<h2
		id="day-numbers-heading"
		class="text-xs font-semibold tracking-[0.08em] text-muted-foreground uppercase"
	>
		The day in numbers
	</h2>
	<!-- A figure never breaks across lines. When the three don't fit side by side, as with large
		text on a phone, the last moves to a row of its own. -->
	<dl class="flex flex-wrap gap-x-6 gap-y-4 whitespace-nowrap">
		<div class="flex grow flex-col-reverse gap-1">
			<dt class="text-[13px] text-ink-soft">{plural(numbers.events, 'event', 'events')}</dt>
			<dd class="font-mono text-[28px] leading-none font-medium">
				{wholeNumber(numbers.events)}
			</dd>
		</div>
		<div class="flex grow flex-col-reverse gap-1">
			<dt class="text-[13px] text-ink-soft">
				{plural(numbers.encounters, 'encounter', 'encounters')}
			</dt>
			<dd class="font-mono text-[28px] leading-none font-medium">
				{wholeNumber(numbers.encounters)}
			</dd>
		</div>
		<div class="flex grow flex-col-reverse gap-1">
			<dt class="text-[13px] text-ink-soft">named a threat</dt>
			<dd class="flex items-baseline gap-1.5 font-mono text-[28px] leading-none font-medium">
				<span>{wholeNumber(numbers.threatNamed)}</span>
				{#if numbers.events > 0}
					<span class="text-[17px] text-muted-foreground" aria-hidden="true">
						/ {wholeNumber(numbers.events)}
					</span>
					<span class="sr-only">of {wholeNumber(numbers.events)}</span>
				{/if}
			</dd>
		</div>
	</dl>
	{#if closest !== null && closest.summary.closest.kind === 'measured'}
		<div class="flex flex-col gap-0.5 border-t border-rule pt-3">
			<h3 class="text-xs text-muted-foreground">Closest approach</h3>
			<p class="font-mono text-[17px] font-medium">{closest.summary.closest.text}</p>
			<p class="text-[13px] text-ink-soft">
				<a href={resolve('/[date=date]/[address=address]/[time=time]', closest.summary.replay)}>
					{closest.aircraft[0]} and {closest.aircraft[1]}
				</a>
				at {closest.time} UTC
			</p>
			{#if closest.summary.closest.atDataEdge}
				<p class="text-xs text-ink-soft">At the edge of the data, so they may have come closer.</p>
			{/if}
		</div>
	{/if}
</section>
