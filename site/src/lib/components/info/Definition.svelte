<script lang="ts">
	import type { Snippet } from 'svelte';

	let { term, children }: { term: string; children: Snippet } = $props();
</script>

<div class="grid gap-1 border-t border-border py-3.5 sm:grid-cols-[190px_1fr] sm:gap-5">
	<dt class="text-[15px] font-semibold text-foreground">{term}</dt>
	<dd class="m-0 text-[15px] leading-[1.6] text-prose">{@render children()}</dd>
</div>
