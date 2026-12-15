<script lang="ts">
	import { resolve } from '$app/paths';
	import { Button } from '#lib/components/ui/button/index.js';
	import type { DetectionConfig } from '#lib/data/detection-config.js';
	import type { AircraftRow } from '#lib/data/published-columns.js';
	import { positionParts, utcClock, wholeNumber } from '#lib/format.js';
	import { faaRegistryUrl, flagLabel, isEmptyRecord } from '#lib/replay/aircraft-record.js';
	import { nameOf, type Aircraft, type EventView, type Role } from '#lib/replay/event-view.js';
	import type { TrackEdge } from '#lib/replay/track-edges.js';
	import { eventParams } from '#lib/routes/event-address.js';

	let {
		view,
		config,
		records,
		edges
	}: {
		view: EventView;
		config: DetectionConfig;
		records: ReadonlyMap<string, AircraftRow>;
		edges: readonly TrackEdge[];
	} = $props();

	const event = $derived(view.event);
	const [latitude, longitude] = $derived(positionParts(view.event.lat, view.event.lon));
	const named = $derived(view.aircraft.filter((aircraft) => aircraft.role !== 'nearby'));
	const nearby = $derived(view.aircraft.filter((aircraft) => aircraft.role === 'nearby'));
	const roleLabel: Record<Role, string> = {
		advisory: 'advisory aircraft',
		threat: 'reported threat',
		nearby: 'nearby'
	};
	const swatch: Record<Role, string> = {
		advisory: 'bg-advisory',
		threat: 'bg-threat',
		nearby: 'bg-nearby'
	};

	/** Join the record's type, maker and model and year built, leaving out any it lacks. */
	function typeOf(record: AircraftRow): string {
		const built = record.year_built === null ? null : `built ${String(record.year_built)}`;
		const parts = [record.aircraft_type, record.type_description, built];
		return parts.filter((part) => part !== null).join(' · ');
	}

	function rate(value: number | null): string {
		return value === null ? '—' : `${wholeNumber(value)} ft/min`;
	}
</script>

{#snippet coverage(aircraft: Aircraft)}
	{#each edges.filter((edge) => edge.address === aircraft.address) as edge (edge.side)}
		<p class="text-[13px] text-ink-soft">
			No track {edge.side === 'start' ? 'before' : 'after'}
			<span class="font-mono">{utcClock(edge.time, 1)}</span> UTC. The archive holds no position for
			it {edge.side === 'start' ? 'earlier' : 'later'} in the clip.
		</p>
	{/each}
{/snippet}

{#snippet record(aircraft: Aircraft)}
	{@const row = records.get(aircraft.address)}
	{@const registry = faaRegistryUrl(row?.registration ?? null)}
	{#if row === undefined || isEmptyRecord(row)}
		<div class="font-mono text-[13px] text-ink-soft">
			{aircraft.address}{aircraft.aircraftType ? ` · ${aircraft.aircraftType}` : ''}
		</div>
		{#if aircraft.clipped}
			<p class="text-[13px] text-ink-soft">adsb.lol’s database has no record of this aircraft.</p>
		{/if}
	{:else}
		<div class="font-mono text-[13px] text-ink-soft">{aircraft.address}</div>
		<dl class="mt-1 grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-[13px]">
			{#if row.registration !== null}
				<dt class="text-muted-foreground">Registration</dt>
				<dd class="font-mono">
					{#if registry === null}
						{row.registration}
					{:else}
						<a href={registry} target="_blank" rel="external noopener noreferrer">
							{row.registration}<span class="sr-only">
								, FAA registry entry, opens in a new tab
							</span>
						</a>
					{/if}
				</dd>
			{/if}
			{#if typeOf(row) !== ''}
				<dt class="text-muted-foreground">Type</dt>
				<dd>{typeOf(row)}</dd>
			{/if}
			{#if row.owner_operator !== null}
				<dt class="text-muted-foreground">Owner or operator</dt>
				<dd>{row.owner_operator}</dd>
			{/if}
			{#if row.database_flags !== null && row.database_flags.length > 0}
				<dt class="text-muted-foreground">Flags</dt>
				<dd>{row.database_flags.map(flagLabel).join(', ')}</dd>
			{/if}
		</dl>
	{/if}
{/snippet}

<section
	aria-labelledby="aircraft-heading"
	class="flex flex-col gap-3 rounded-lg border border-border bg-card p-5"
>
	<h2 id="aircraft-heading" class="font-serif text-xl font-semibold">The aircraft</h2>
	<div class="grid grid-cols-[12px_1fr] items-start gap-2.5">
		{#each named as aircraft (aircraft.address)}
			<span class="mt-1 size-3 rounded-[2px] {swatch[aircraft.role]}"></span>
			<div>
				<div class="font-semibold">
					{nameOf(aircraft)}
					<span class="font-normal text-muted-foreground">· {roleLabel[aircraft.role]}</span>
				</div>
				{@render record(aircraft)}
				{@render coverage(aircraft)}
				{#if aircraft.role === 'threat' && view.partner?.address === aircraft.address}
					<Button
						href={resolve(
							'/[date=date]/[address=address]/[time=time]',
							eventParams(view.partner.event_key)
						)}
						variant="outline"
						size="sm"
						class="mt-1.5 h-9 text-[13px]"
					>
						Replay its own advisory, {utcClock(view.partner.start_utc, 1)}
					</Button>
				{:else if aircraft.role === 'threat' && !aircraft.clipped}
					<p class="text-[13px] text-ink-soft">Its track is not in the clipped data.</p>
				{/if}
			</div>
		{/each}
	</div>
	{#if named.length === 1}
		<div class="border-t border-rule pt-3 text-[13px] leading-snug text-ink-soft">
			<p class="font-semibold text-foreground">Threat: none reported</p>
			<p>The intruder often has no Mode S transponder, so it may not appear in this data at all.</p>
			{#if nearby.length > 0}
				<p class="mt-2">
					<span class="mr-1 inline-block size-3 rounded-[2px] bg-nearby align-[-1px]"></span>
					{nearby.length}
					other aircraft {nearby.length === 1 ? 'was' : 'were'} within {config.advisory.nearby_nm} nm
					and
					{wholeNumber(config.advisory.nearby_ft)} ft at the first message. They are drawn in grey, and
					none is marked as the threat.
				</p>
				<ul class="mt-2 flex flex-col gap-2.5">
					{#each nearby as aircraft (aircraft.address)}
						<li class="text-foreground">{@render record(aircraft)}{@render coverage(aircraft)}</li>
					{/each}
				</ul>
			{/if}
		</div>
	{/if}
	<dl class="grid grid-cols-2 gap-2.5 border-t border-rule pt-3">
		<div>
			<dt class="text-xs text-muted-foreground">Vertical rate, first message</dt>
			<dd class="font-mono text-sm">{rate(event.vertical_rate_start_fpm)}</dd>
		</div>
		<div>
			<dt class="text-xs text-muted-foreground">{config.ra.rate_offset_seconds} s later</dt>
			<dd class="font-mono text-sm">{rate(event.vertical_rate_later_fpm)}</dd>
		</div>
		<div>
			<dt class="text-xs text-muted-foreground">Advisory start</dt>
			<dd class="font-mono text-sm">{utcClock(event.start_utc, 1)} UTC</dd>
		</div>
		<div>
			<dt class="text-xs text-muted-foreground">Advisory end</dt>
			<dd class="font-mono text-sm">{utcClock(event.end_utc, 1)} UTC</dd>
		</div>
		<div>
			<dt class="text-xs text-muted-foreground">First position</dt>
			<dd class="font-mono text-sm">
				<span class="whitespace-nowrap">{latitude},</span>
				<span class="whitespace-nowrap">{longitude}</span>
			</dd>
		</div>
		<div>
			<dt class="text-xs text-muted-foreground">Altitude then</dt>
			<dd class="font-mono text-sm">
				{event.altitude_ft === null ? '—' : `${wholeNumber(event.altitude_ft)} ft`}
			</dd>
		</div>
	</dl>
	{#if event.vertical_rate_start_fpm === null || event.vertical_rate_later_fpm === null}
		<p class="text-[13px] text-ink-soft">
			A dash means no barometric rate was reported near that moment.
		</p>
	{/if}
	{#if event.cpa_method !== null && event.cpa_threat_address !== null}
		<p class="text-[13px] leading-snug text-ink-soft">
			Closest approach is against <span class="font-mono">{event.cpa_threat_address}</span>,
			interpolated between track points, largest gap {event.cpa_max_gap_s} s.
		</p>
	{/if}
</section>
