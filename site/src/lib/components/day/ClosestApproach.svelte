<script lang="ts">
	import type { ClosestSummary } from '#lib/day/event-summary.js';

	let { closest, threatNamed }: { closest: ClosestSummary; threatNamed: boolean } = $props();
</script>

<span class="flex flex-col">
	{#if closest.kind === 'measured'}
		<span class="font-mono text-[13px] whitespace-nowrap">{closest.horizontal}</span>
		<span class="font-mono text-xs whitespace-nowrap text-muted-foreground">
			{closest.vertical} vertical
		</span>
		{#if closest.atDataEdge}
			<span class="text-xs text-ink-soft">at the edge of the data, may have been closer</span>
		{/if}
	{:else}
		<span class="text-muted-foreground">Not computed</span>
		{#if threatNamed}
			<span class="text-xs text-ink-soft">the tracks do not support it</span>
		{/if}
	{/if}
</span>
