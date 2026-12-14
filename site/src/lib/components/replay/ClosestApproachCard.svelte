<script lang="ts">
	import type { DetectionConfig } from '#lib/data/detection-config.js';
	import { decimal, utcClock, wholeNumber } from '#lib/format.js';
	import type { EventView } from '#lib/replay/event-view.js';

	let { view, config }: { view: EventView; config: DetectionConfig } = $props();

	const event = $derived(view.event);
	const hasThreat = $derived(view.aircraft.some((aircraft) => aircraft.role === 'threat'));
	const stats = $derived(
		event.cpa_method === null
			? null
			: [
					{ value: decimal(event.cpa_horizontal_nm ?? NaN, 2), unit: 'nm', label: 'horizontal' },
					{ value: wholeNumber(event.cpa_vertical_ft ?? NaN), unit: 'ft', label: 'vertical' },
					{ value: wholeNumber(event.cpa_slant_ft ?? NaN), unit: 'ft', label: 'slant' },
					{ value: String(event.cpa_max_gap_s), unit: 's', label: 'largest gap' }
				]
	);
</script>

<section
	aria-labelledby="closest-heading"
	class="flex flex-col gap-3 rounded-lg border border-border bg-card p-5"
>
	<h2 id="closest-heading" class="font-serif text-xl font-semibold">
		Closest approach
		{#if event.cpa_utc !== null}
			<span class="ml-1 font-mono text-sm font-normal text-muted-foreground">
				{utcClock(event.cpa_utc)} UTC
			</span>
		{/if}
	</h2>
	{#if stats}
		<dl class="grid grid-cols-2 gap-x-4 gap-y-3">
			{#each stats as stat (stat.label)}
				<div class="flex flex-col-reverse border-t-2 border-foreground pt-2">
					<dt class="text-[13px] text-muted-foreground">{stat.label}</dt>
					<dd class="font-mono text-[22px] font-medium tracking-tight">
						{stat.value}<span class="ml-1 text-sm text-muted-foreground">{stat.unit}</span>
					</dd>
				</div>
			{/each}
		</dl>
		{#if event.cpa_at_data_edge === true}
			<p class="border-t border-rule pt-3 text-[13px] leading-snug text-ink-soft">
				<span class="font-semibold text-foreground">At the edge of the data.</span> It falls where one
				aircraft’s track, or the clip itself, starts or ends, so they may have come closer outside it.
				The slant distance is the most it can have been.
			</p>
		{/if}
	{:else}
		<p class="text-[15px] leading-snug text-ink-soft">
			{#if hasThreat}
				Not computed. A track has a gap over {config.ra.cpa_max_gap_seconds} s around the closest moment,
				so the distance is not given.
			{:else}
				Not computed. No threat was reported, so there is no aircraft to measure against.
			{/if}
		</p>
	{/if}
</section>
