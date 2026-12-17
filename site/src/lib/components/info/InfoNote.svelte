<script lang="ts">
	import type { Snippet } from 'svelte';

	let { children }: { children: Snippet } = $props();
</script>

<div
	role="note"
	class="mb-4.5 box-border max-w-[760px] rounded-md bg-muted px-4.5 py-4 text-[15px] leading-[1.6] text-foreground"
>
	{@render children()}
</div>
