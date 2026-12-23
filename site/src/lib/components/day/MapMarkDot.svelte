<script lang="ts">
	import type { MarkKind } from '#lib/day/hour-band.js';

	// A busy day's marks are smaller and see-through, so where they gather reads darker.
	let {
		kind,
		busy,
		class: className = ''
	}: { kind: MarkKind; busy: boolean; class?: string } = $props();
</script>

<span
	class={[
		'rounded-full',
		kind === 'encounter' &&
			(busy
				? 'grid size-3.5 place-items-center border border-foreground bg-card/70'
				: 'grid size-[18px] place-items-center border-[1.5px] border-foreground bg-card'),
		kind === 'threat-named' &&
			(busy ? 'block size-2 bg-advisory/60' : 'block size-2.5 bg-advisory'),
		kind === 'no-threat' &&
			(busy
				? 'block size-2 border-[1.5px] border-advisory/70'
				: 'block size-2.5 border-2 border-advisory bg-card'),
		className
	]}
>
	{#if kind === 'encounter'}
		<span class={['rounded-full bg-advisory', busy ? 'size-1.5' : 'size-2']}></span>
	{/if}
</span>
