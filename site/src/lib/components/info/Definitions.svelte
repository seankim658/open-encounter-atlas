<script lang="ts">
	import type { Snippet } from 'svelte';

	let { children }: { children: Snippet } = $props();
</script>

<dl class="m-0 max-w-[760px]">
	{@render children()}
</dl>
