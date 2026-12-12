<script lang="ts">
	import type { DetectionConfig } from '#lib/data/detection-config.js';
	import { decimal, longDate, wholeNumber } from '#lib/format.js';
	import { headline, summary, type EventView } from '#lib/replay/event-view.js';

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

<div class="mb-6 flex flex-wrap items-end gap-x-12 gap-y-5">
	<div class="min-w-0 flex-[3_1_560px]">
		<p class="mb-2 text-xs font-semibold tracking-[0.08em] text-primary uppercase">
			{longDate(event.date)}
			· Resolution advisory
		</p>
		<h1 class="max-w-[24ch] font-serif text-[30px] leading-tight font-semibold sm:text-[38px]">
			{headline(view)}
		</h1>
		<p class="mt-3 max-w-[64ch] text-[17px] leading-relaxed text-[#2e3540]">
			{#each summary(view) as segment, index (index)}
				{#if segment.code}<span class="font-mono">{segment.text}</span>{:else}{segment.text}{/if}
			{/each}
		</p>
	</div>
	<div class="min-w-0 flex-[2_1_380px]">
		{#if stats}
			<dl class="grid grid-cols-2 gap-4 sm:grid-cols-4">
				{#each stats as stat (stat.label)}
					<div class="flex flex-col-reverse border-t-2 border-foreground pt-2.5">
						<dt class="text-[13px] text-muted-foreground">{stat.label}</dt>
						<dd class="font-mono text-[26px] font-medium tracking-tight">
							{stat.value}<span class="ml-1 text-sm text-muted-foreground">{stat.unit}</span>
						</dd>
					</div>
				{/each}
			</dl>
		{:else}
			<div class="border-t-2 border-foreground pt-2.5">
				<p class="text-[13px] text-muted-foreground">Closest approach</p>
				<p class="font-mono text-[26px] font-medium">
					—<span class="ml-2 text-sm text-muted-foreground">not computed</span>
				</p>
				<p class="mt-1 text-[13px] leading-snug text-ink-soft">
					{#if hasThreat}
						A track has a gap over {config.ra.cpa_max_gap_seconds} s around the closest moment, so the
						distance is not given.
					{:else}
						No threat was reported, so there is no aircraft to measure against.
					{/if}
				</p>
			</div>
		{/if}
	</div>
</div>
