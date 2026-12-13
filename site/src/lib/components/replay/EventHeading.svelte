<script lang="ts">
	import { longDate } from '#lib/format.js';
	import { headline, type EventView } from '#lib/replay/event-view.js';

	let { view }: { view: EventView } = $props();
</script>

<div class="mb-4">
	<p class="mb-1.5 text-xs font-semibold tracking-[0.08em] text-primary uppercase">
		{longDate(view.event.date)}
		· Resolution advisory
	</p>
	<h1 class="font-serif text-[26px] leading-tight font-semibold sm:text-[32px]">
		{headline(view)}
	</h1>
</div>
