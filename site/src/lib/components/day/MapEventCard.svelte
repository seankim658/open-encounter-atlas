<script lang="ts">
	import { resolve } from '$app/paths';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import AdvisorySequence from '#lib/components/day/AdvisorySequence.svelte';
	import AircraftName from '#lib/components/day/AircraftName.svelte';
	import ClosestApproach from '#lib/components/day/ClosestApproach.svelte';
	import MilitaryTag from '#lib/components/day/MilitaryTag.svelte';
	import type { EventRow } from '#lib/data/published-columns.js';
	import { encounterClosest, eventSummary } from '#lib/day/event-summary.js';

	let {
		events,
		military
	}: {
		/** The event shown, or both events of an encounter, earliest first. */
		events: readonly EventRow[];
		military: ReadonlySet<string>;
	} = $props();

	const summaries = $derived(events.map((event) => eventSummary(event, events)));
	// An encounter's replay shows both aircraft, so one link to the earlier event serves both.
	const first = $derived(summaries[0]);
	const partner = $derived(events[1]);
	const closest = $derived(
		first !== undefined && partner !== undefined
			? encounterClosest([first.event, partner])
			: first?.closest
	);
	const term = 'mb-0.5 text-xs text-muted-foreground';
</script>

{#if first !== undefined && closest !== undefined}
	<div class="flex flex-col gap-3 px-3.5 pt-3.5 text-sm">
		{#each summaries as summary, index (summary.event.event_key)}
			<div class={['flex flex-col gap-0.5', index > 0 && 'border-t border-rule pt-2.5']}>
				<span class="flex flex-wrap items-baseline gap-x-1.5 text-[15px]">
					<AircraftName
						callsign={summary.event.callsign}
						military={military.has(summary.event.address)}
					/>
					<span class="font-mono text-xs text-muted-foreground">
						{summary.event.address}{summary.event.aircraft_type === null
							? ''
							: ` · ${summary.event.aircraft_type}`}
					</span>
				</span>
				<AdvisorySequence advisories={summary.event.advisories} />
			</div>
		{/each}
		<dl class="grid grid-cols-2 gap-2.5">
			<div>
				<dt class={term}>Closest approach</dt>
				<dd><ClosestApproach {closest} threatNamed={first.threats.length > 0} /></dd>
			</div>
			{#if partner === undefined}
				<div>
					<dt class={term}>Threat</dt>
					{#each first.threats as threat (threat.address)}
						<dd class="flex items-center gap-1.5 font-mono text-[13px]">
							{threat.address}
							{#if military.has(threat.address)}
								<MilitaryTag />
							{/if}
						</dd>
					{:else}
						<dd class="text-muted-foreground">None named</dd>
					{/each}
				</div>
			{:else}
				<div>
					<dt class={term}>First message</dt>
					<dd class="font-mono text-[13px]">{first.altitude ?? 'altitude not reported'}</dd>
				</div>
			{/if}
		</dl>
		<!-- The link stays in view when a small map makes the card scroll. It is orange like the
			marks, since the card belongs to the mark that was clicked. -->
		<div class="sticky bottom-0 bg-card pb-3.5">
			<a
				href={resolve('/[date=date]/[address=address]/[time=time]', first.replay)}
				class="flex h-11 items-center justify-center gap-1.5 rounded-md bg-advisory font-semibold text-primary-foreground no-underline hover:text-primary-foreground hover:brightness-95 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
			>
				Open replay <ChevronRight class="size-4" aria-hidden="true" />
			</a>
		</div>
	</div>
{/if}
