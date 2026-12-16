<script lang="ts">
	import type { NoDataEntry } from '#lib/data/publish-index.js';

	let { entry }: { entry: NoDataEntry } = $props();
</script>

<section
	aria-labelledby="no-data-heading"
	class="flex h-full flex-col gap-3 rounded-lg border border-border bg-card px-5 py-5 sm:px-6"
>
	<h2
		id="no-data-heading"
		class="text-xs font-semibold tracking-[0.08em] text-muted-foreground uppercase"
	>
		Why there is no data
	</h2>
	<p class="text-[15px] leading-relaxed text-prose">
		{#if entry.source_status === 'missing'}
			adsb.lol has not published a usable archive for this date yet. Late archives are picked up for
			up to 30 days.
		{:else}
			adsb.lol’s archive for this date could not be read, so there is no way to tell whether any
			advisories happened.
		{/if}
	</p>
	<p class="text-[15px] font-medium">This is a gap in the record, not a quiet day.</p>
</section>
