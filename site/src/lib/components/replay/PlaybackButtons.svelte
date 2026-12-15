<script lang="ts">
	import Pause from '@lucide/svelte/icons/pause';
	import Play from '@lucide/svelte/icons/play';
	import SkipBack from '@lucide/svelte/icons/skip-back';
	import SkipForward from '@lucide/svelte/icons/skip-forward';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as ToggleGroup from '#lib/components/ui/toggle-group/index.js';
	import type { ReplayState } from '#lib/replay/replay-state.svelte.js';
	import { SPEEDS } from '#lib/replay/timeline.js';
	import { TOGGLE_ITEM } from './toggle-item';

	let { replay, compact = false }: { replay: ReplayState; compact?: boolean } = $props();
</script>

<!-- Compact, the buttons are narrower so they share one row on a phone. -->
<div class={['flex items-center', compact ? 'gap-1.5' : 'flex-wrap gap-2']}>
	<Button
		variant="outline"
		class="size-11"
		aria-label="Step back 1 second"
		onclick={() => {
			replay.apply({ kind: 'step', seconds: -1 });
		}}
	>
		<SkipBack />
	</Button>
	<Button
		class={['h-11 px-4 text-sm', compact ? 'min-w-0 flex-1' : 'min-w-26']}
		onclick={() => {
			replay.toggle();
		}}
	>
		{#if replay.playing}<Pause />Pause{:else}<Play />Play{/if}
	</Button>
	<Button
		variant="outline"
		class="size-11"
		aria-label="Step forward 1 second"
		onclick={() => {
			replay.apply({ kind: 'step', seconds: 1 });
		}}
	>
		<SkipForward />
	</Button>
	<ToggleGroup.Root
		type="single"
		variant="outline"
		aria-label="Speed"
		value={String(replay.speed)}
		onValueChange={(value: string) => {
			const speed = SPEEDS.find((each) => String(each) === value);
			if (speed !== undefined) replay.speed = speed;
		}}
	>
		{#each SPEEDS as speed (speed)}
			<ToggleGroup.Item
				value={String(speed)}
				class={[TOGGLE_ITEM, compact && 'h-11 min-w-10 px-2']}
			>
				{speed}×
			</ToggleGroup.Item>
		{/each}
	</ToggleGroup.Root>
</div>
