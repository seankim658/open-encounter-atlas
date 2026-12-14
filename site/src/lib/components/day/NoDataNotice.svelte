<script lang="ts">
	import type { NoDataEntry } from '#lib/data/publish-index.js';

	let { entry }: { entry: NoDataEntry } = $props();
</script>

<section
	aria-labelledby="no-data-heading"
	class="max-w-[72ch] rounded-lg border border-border bg-card p-5 sm:p-6"
>
	<p class="mb-1.5 text-xs font-semibold tracking-[0.08em] text-muted-foreground uppercase">
		Source status: {entry.source_status}
	</p>
	<h2 id="no-data-heading" class="font-serif text-2xl font-semibold">No data for this date</h2>
	<p class="mt-2 text-[17px] leading-relaxed text-ink-soft">
		{#if entry.source_status === 'missing'}
			No usable archive release has been published for this date. Late releases are picked up for up
			to 30 days.
		{:else}
			The archive release for this date could not be used, so there is no telling whether any
			advisories happened.
		{/if}
	</p>
	<p class="mt-3 font-semibold">This is not a day with zero events.</p>
	<p class="mt-3 text-sm text-muted-foreground">No files to download for this date.</p>
</section>
