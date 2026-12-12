<script lang="ts">
	import * as Table from '#lib/components/ui/table/index.js';
	import { utcClock } from '#lib/format.js';
	import { nameOf, type EventView } from '#lib/replay/event-view.js';

	let { view, onjump }: { view: EventView; onjump?: (time: number) => void } = $props();

	function aircraftOf(address: string) {
		return view.aircraft.find((aircraft) => aircraft.address === address);
	}
</script>

<section aria-labelledby="advisories-heading" class="rounded-lg border border-border bg-card p-5">
	<h2 id="advisories-heading" class="mb-1 font-serif text-xl font-semibold">
		What each aircraft broadcast
	</h2>
	<p class="mb-2.5 text-[13px] leading-snug text-muted-foreground">
		Each change of advisory, as broadcast, in time order (UTC). Bold rows are this event.
		{#if onjump}Select a time to jump there.{/if}
	</p>
	<Table.Root>
		<Table.Header>
			<Table.Row>
				<Table.Head class="h-auto pb-1 pl-0 text-xs font-medium text-muted-foreground">
					Time
				</Table.Head>
				<Table.Head class="h-auto pb-1 text-xs font-medium text-muted-foreground">
					Aircraft
				</Table.Head>
				<Table.Head class="h-auto pb-1 text-xs font-medium text-muted-foreground">
					Advisory
				</Table.Head>
			</Table.Row>
		</Table.Header>
		<Table.Body>
			{#each view.advisories as message (`${message.event_key} ${String(message.time_utc)}`)}
				{@const aircraft = aircraftOf(message.address)}
				<Table.Row class={message.event_key === view.event.event_key ? 'font-semibold' : ''}>
					<Table.Cell class="py-1 pl-0 align-top font-mono text-xs font-normal">
						{#if onjump}
							<button
								type="button"
								class="min-h-8 cursor-pointer px-1 text-primary underline hover:text-foreground"
								onclick={() => {
									onjump(message.time_utc);
								}}
							>
								{utcClock(message.time_utc, 1)}
							</button>
						{:else}
							{utcClock(message.time_utc, 1)}
						{/if}
					</Table.Cell>
					<Table.Cell class="py-2 align-top text-[13px] font-normal whitespace-nowrap">
						<span class="inline-flex items-center gap-1.5">
							<span
								class="size-2 rounded-full {aircraft?.role === 'advisory'
									? 'bg-advisory'
									: 'bg-threat'}"
							></span>
							{aircraft ? nameOf(aircraft) : message.address}
						</span>
					</Table.Cell>
					<Table.Cell class="py-2 align-top font-mono text-[13px] whitespace-normal">
						{message.advisory}
					</Table.Cell>
				</Table.Row>
			{/each}
		</Table.Body>
	</Table.Root>
</section>
