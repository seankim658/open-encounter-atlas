<script lang="ts">
	let { advisories }: { advisories: readonly string[] } = $props();

	// The advisory that ends almost every event is shown quieter than the ones that asked for action.
	const ENDING_ADVISORY = 'Clear of Conflict';

	/** Split an advisory into its parts, each but the last keeping its semicolon. */
	function phrases(advisory: string): string[] {
		const parts = advisory.split('; ');
		return parts.map((part, index) => (index < parts.length - 1 ? `${part};` : part));
	}
</script>

<span class="flex flex-wrap items-baseline gap-x-1.5 leading-relaxed">
	{#each advisories as advisory, index (index)}
		{#if index > 0}
			<span class="text-muted-foreground" aria-hidden="true">→</span>
			<span class="sr-only">then</span>
		{/if}
		<!-- A long advisory breaks only between its parts, so no phrase is split across lines. -->
		<span class={[advisory === ENDING_ADVISORY && 'text-muted-foreground']}>
			{#each phrases(advisory) as phrase, phraseIndex (phraseIndex)}
				{phraseIndex > 0 ? ' ' : ''}<span class="whitespace-nowrap">{phrase}</span>
			{/each}
		</span>
	{/each}
</span>
