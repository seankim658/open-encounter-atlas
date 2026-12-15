<script lang="ts">
	import * as ToggleGroup from '#lib/components/ui/toggle-group/index.js';
	import type { ReplayState } from '#lib/replay/replay-state.svelte.js';
	import { TOGGLE_ITEM } from './toggle-item';

	let { replay }: { replay: ReplayState } = $props();
</script>

<ToggleGroup.Root
	type="single"
	variant="outline"
	aria-label="Scrubber range"
	value={replay.mode}
	onValueChange={(value: string) => {
		if (value === 'focus' || value === 'clip') replay.mode = value;
	}}
>
	<ToggleGroup.Item value="focus" class="{TOGGLE_ITEM} h-8.5 text-[13px]">±2 min</ToggleGroup.Item>
	<ToggleGroup.Item value="clip" class="{TOGGLE_ITEM} h-8.5 text-[13px]">
		Whole clip
	</ToggleGroup.Item>
</ToggleGroup.Root>
