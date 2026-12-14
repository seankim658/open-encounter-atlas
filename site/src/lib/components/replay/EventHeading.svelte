<script lang="ts">
	import { resolve } from '$app/paths';
	import { longDate } from '#lib/format.js';
	import { headline, type EventView } from '#lib/replay/event-view.js';

	let { view }: { view: EventView } = $props();
</script>

<div class="mb-4">
	<p class="mb-1.5 text-xs font-semibold tracking-[0.08em] text-primary uppercase">
		<a href={resolve('/[date=date]', { date: view.event.date })} class="text-primary">
			{longDate(view.event.date)}
		</a>
		· Resolution advisory
	</p>
	<h1 class="font-serif text-[26px] leading-tight font-semibold sm:text-[32px]">
		{headline(view)}
	</h1>
</div>
