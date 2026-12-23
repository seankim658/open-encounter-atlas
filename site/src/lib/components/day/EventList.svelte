<script lang="ts">
	import { resolve } from '$app/paths';
	import type { ResolvedPathname } from '$app/types';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Search from '@lucide/svelte/icons/search';
	import Users from '@lucide/svelte/icons/users';
	import MilitaryTag from '#lib/components/day/MilitaryTag.svelte';
	import * as ToggleGroup from '#lib/components/ui/toggle-group/index.js';
	import {
		advisoryChoices,
		DEFAULT_OPTIONS,
		EVENT_ORDERS,
		eventsOf,
		listItems,
		MILITARY_FILTERS,
		militaryCount,
		THREAT_FILTERS,
		threatCounts,
		type EventOrder,
		type ListItem,
		type ListOptions,
		type MilitaryFilter,
		type ThreatFilter
	} from '#lib/day/event-list.js';
	import { encounterNote, eventSummary, type EventSummary } from '#lib/day/event-summary.js';
	import type { EventRow } from '#lib/data/published-columns.js';

	let {
		events,
		military,
		options,
		onchange
	}: {
		events: EventRow[];
		/** The addresses adsb.lol's database flags as military. */
		military: ReadonlySet<string>;
		options: ListOptions;
		onchange: (options: ListOptions) => void;
	} = $props();

	const ORDER_LABELS: Record<EventOrder, string> = {
		earliest: 'Earliest first',
		latest: 'Latest first',
		closest: 'Closest first'
	};
	const ORDER_CAPTIONS: Record<EventOrder, string> = {
		earliest: 'earliest first',
		latest: 'latest first',
		closest: 'smallest slant distance at closest approach first'
	};
	const THREAT_LABELS: Record<ThreatFilter, string> = {
		all: 'All',
		reported: 'Named',
		none: 'None'
	};
	const MILITARY_LABELS: Record<MilitaryFilter, string> = {
		show: 'Show',
		hide: 'Hide'
	};
	// The advisory that ends almost every event is shown quieter than the ones that asked for action.
	const ENDING_ADVISORY = 'Clear of Conflict';

	const items = $derived(listItems(events, options, military));
	const counts = $derived(threatCounts(events));
	const shown = $derived(items.reduce((total, item) => total + summariesOf(item).length, 0));
	// An advisory named in the page address still filters when this date never broadcast it.
	const choices = $derived.by(() => {
		const broadcast = advisoryChoices(events);
		return options.advisory === '' || broadcast.includes(options.advisory)
			? broadcast
			: [options.advisory, ...broadcast];
	});

	function summariesOf(item: ListItem): EventSummary[] {
		const rows = item.kind === 'event' ? [item.event] : item.events;
		return rows.map((event) => eventSummary(event, events));
	}

	function itemKey(item: ListItem): string {
		return item.kind === 'event' ? item.event.event_key : item.encounterKey;
	}

	function replayHref(summary: EventSummary): ResolvedPathname {
		return resolve('/[date=date]/[address=address]/[time=time]', summary.replay);
	}

	function replayLabel(summary: EventSummary): string {
		return `Replay ${summary.event.callsign ?? summary.event.address} at ${summary.time}`;
	}

	/** Split an advisory into its parts, each but the last keeping its semicolon. */
	function phrases(advisory: string): string[] {
		const parts = advisory.split('; ');
		return parts.map((part, index) => (index < parts.length - 1 ? `${part};` : part));
	}

	const fieldLabel = 'flex flex-col gap-1 text-xs text-muted-foreground';
	const control =
		'h-11 w-full rounded-md border border-input bg-card px-3 text-sm text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none';
	const toggleItem =
		'h-11 flex-auto px-2.5 text-sm whitespace-nowrap data-[state=on]:bg-selected data-[state=on]:text-selected-foreground md:flex-none md:px-3';
	const COVERAGE_NOTE =
		'Every advisory event whose first position is in the contiguous US. Closest approach is computed only against a threat the aircraft named.';
	const TAG_NOTE = 'MIL marks an aircraft that adsb.lol’s database flags as military.';
	const HIDDEN_NOTE =
		'Events from aircraft that adsb.lol’s database flags as military are hidden, except in an encounter with an aircraft it does not flag.';
	const tagged = $derived(
		items.some((item) =>
			eventsOf(item).some((event) =>
				[event.address, ...event.threat_addresses].some((address) => military.has(address))
			)
		)
	);
	const note = $derived(
		[COVERAGE_NOTE, tagged && TAG_NOTE, options.military === 'hide' && HIDDEN_NOTE]
			.filter((part) => part !== false)
			.join(' ')
	);
</script>

{#snippet callsign(summary: EventSummary)}
	<span class="inline-flex items-center gap-1.5 whitespace-nowrap">
		{#if summary.event.callsign === null}
			<span class="font-normal text-muted-foreground">No callsign</span>
		{:else}
			<span class="font-semibold">{summary.event.callsign}</span>
		{/if}
		{#if military.has(summary.event.address)}
			<MilitaryTag />
		{/if}
	</span>
{/snippet}

{#snippet advisories(summary: EventSummary)}
	<span class="flex flex-wrap items-baseline gap-x-1.5 leading-relaxed">
		{#each summary.event.advisories as advisory, index (index)}
			{#if index > 0}
				<span class="text-muted-foreground" aria-hidden="true">→</span>
				<span class="sr-only">then</span>
			{/if}
			<!-- A long advisory breaks only between its parts, so no phrase is split across lines. -->
			<span class={[advisory === ENDING_ADVISORY && 'text-muted-foreground']}>
				{#each phrases(advisory) as phrase, phraseIndex (phraseIndex)}
					{phraseIndex > 0 ? ' ' : ''}<span class="whitespace-nowrap">{phrase}</span>
				{/each}
			</span>
		{/each}
	</span>
{/snippet}

{#snippet threats(summary: EventSummary)}
	{#if summary.threats.length === 0}
		<span class="text-muted-foreground">None named</span>
	{:else}
		{#each summary.threats as threat (threat.address)}
			<span class="flex flex-col">
				<span class="inline-flex items-center gap-1.5 whitespace-nowrap">
					<span class="font-mono text-[13px]">{threat.address}</span>
					{#if military.has(threat.address)}
						<MilitaryTag />
					{/if}
				</span>
				{#if threat.alsoAdvised}
					<span class="text-xs text-muted-foreground">
						{threat.callsign === null ? 'also advised' : `${threat.callsign}, also advised`}
					</span>
				{/if}
			</span>
		{/each}
	{/if}
{/snippet}

{#snippet closest(summary: EventSummary)}
	{#if summary.closest.kind === 'measured'}
		<span class="flex flex-col">
			<span class="font-mono text-[13px] whitespace-nowrap">{summary.closest.horizontal}</span>
			<span class="font-mono text-xs whitespace-nowrap text-muted-foreground">
				{summary.closest.vertical} vertical
			</span>
			{#if summary.closest.atDataEdge}
				<span class="text-xs text-ink-soft">at the edge of the data, may have been closer</span>
			{/if}
		</span>
	{:else}
		<span class="flex flex-col">
			<span class="text-muted-foreground">Not computed</span>
			{#if summary.threats.length > 0}
				<span class="text-xs text-ink-soft">the tracks do not support it</span>
			{/if}
		</span>
	{/if}
{/snippet}

{#snippet encounterLabel(item: ListItem)}
	{#if item.kind === 'encounter'}
		<span class="inline-flex items-center gap-1.5 text-xs text-ink-soft">
			<Users class="size-3.5" aria-hidden="true" />
			Encounter: {encounterNote(item.events)}
		</span>
	{/if}
{/snippet}

{#snippet card(summary: EventSummary)}
	<a
		href={replayHref(summary)}
		aria-label={replayLabel(summary)}
		class="relative flex flex-col gap-2 py-3.5 pr-7 text-foreground no-underline"
	>
		<span class="flex flex-wrap items-baseline gap-x-2.5">
			<span class="font-mono text-[13px] text-ink-soft">{summary.time}</span>
			{@render callsign(summary)}
			<span class="font-mono text-xs text-muted-foreground">
				{summary.event.aircraft_type ?? summary.event.address}
			</span>
		</span>
		<span class="text-sm">{@render advisories(summary)}</span>
		<span class="grid grid-cols-2 gap-2 text-[13px]">
			<span class="flex flex-col gap-0.5">
				<span class="text-xs text-muted-foreground">Threat</span>
				{@render threats(summary)}
			</span>
			<span class="flex flex-col gap-0.5">
				<span class="text-xs text-muted-foreground">Closest approach</span>
				{@render closest(summary)}
			</span>
		</span>
		<ChevronRight
			class="absolute top-1/2 right-0 size-5 -translate-y-1/2 text-muted-foreground"
			aria-hidden="true"
		/>
	</a>
{/snippet}

<section
	aria-labelledby="events-heading"
	class="rounded-lg border border-border bg-card p-4 sm:px-6 sm:py-5"
>
	<h2 id="events-heading" class="mb-3.5 font-serif text-2xl font-semibold">
		Events
		<span class="font-sans text-sm font-normal text-muted-foreground">
			{events.length} on this date
		</span>
	</h2>

	<div role="search" class="mb-4 grid grid-cols-2 gap-3 md:flex md:flex-wrap md:items-end">
		<label class="{fieldLabel} col-span-2 md:max-w-[420px] md:flex-[1_1_260px]">
			Find
			<span class="relative">
				<Search
					class="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
					aria-hidden="true"
				/>
				<input
					type="search"
					placeholder="Callsign or address"
					autocomplete="off"
					spellcheck="false"
					class="{control} pl-9"
					value={options.query}
					oninput={(event) => {
						onchange({ ...options, query: event.currentTarget.value });
					}}
				/>
			</span>
		</label>
		<div class="{fieldLabel} col-span-2">
			<span id="threat-filter-label">Threat</span>
			<ToggleGroup.Root
				type="single"
				variant="outline"
				aria-labelledby="threat-filter-label"
				class="w-full bg-card md:w-auto"
				value={options.threat}
				onValueChange={(value: string) => {
					const threat = THREAT_FILTERS.find((each) => each === value);
					if (threat !== undefined) onchange({ ...options, threat });
				}}
			>
				{#each THREAT_FILTERS as threat (threat)}
					<ToggleGroup.Item
						value={threat}
						class={toggleItem}
						aria-label="{THREAT_LABELS[threat]}, {counts[threat]}"
					>
						{THREAT_LABELS[threat]}
						<span class="opacity-75">{counts[threat]}</span>
					</ToggleGroup.Item>
				{/each}
			</ToggleGroup.Root>
		</div>
		<div class="{fieldLabel} col-span-2">
			<span id="military-filter-label">Military ({militaryCount(events, military)})</span>
			<ToggleGroup.Root
				type="single"
				variant="outline"
				aria-labelledby="military-filter-label"
				class="w-full bg-card md:w-auto"
				value={options.military}
				onValueChange={(value: string) => {
					const choice = MILITARY_FILTERS.find((each) => each === value);
					if (choice !== undefined) onchange({ ...options, military: choice });
				}}
			>
				{#each MILITARY_FILTERS as choice (choice)}
					<ToggleGroup.Item value={choice} class={toggleItem}>
						{MILITARY_LABELS[choice]}
					</ToggleGroup.Item>
				{/each}
			</ToggleGroup.Root>
		</div>
		<label class="{fieldLabel} md:w-52">
			Advisory
			<select
				class={control}
				value={options.advisory}
				onchange={(event) => {
					onchange({ ...options, advisory: event.currentTarget.value });
				}}
			>
				<option value="">Any advisory</option>
				{#each choices as advisory (advisory)}
					<option value={advisory}>{advisory}</option>
				{/each}
			</select>
		</label>
		<label class="{fieldLabel} md:w-44">
			Order
			<select
				class={control}
				value={options.order}
				onchange={(event) => {
					const order = EVENT_ORDERS.find((each) => each === event.currentTarget.value);
					if (order !== undefined) onchange({ ...options, order });
				}}
			>
				{#each EVENT_ORDERS as order (order)}
					<option value={order}>{ORDER_LABELS[order]}</option>
				{/each}
			</select>
		</label>
	</div>

	<p class="sr-only" aria-live="polite">Showing {shown} of {events.length} events.</p>

	{#if items.length === 0}
		<div class="rounded-md border border-dashed border-border p-5 text-sm text-ink-soft">
			<p>No event on this date matches.</p>
			<button
				type="button"
				class="mt-2 text-primary underline underline-offset-4"
				onclick={() => {
					onchange(DEFAULT_OPTIONS);
				}}
			>
				Show every event
			</button>
		</div>
	{:else}
		<!-- Focusable, so the table can be scrolled from the keyboard when it is wider than the screen. -->
		<!-- svelte-ignore a11y_no_noninteractive_tabindex -->
		<div
			class="relative hidden overflow-x-auto focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none md:block"
			role="region"
			aria-labelledby="events-heading"
			tabindex="0"
		>
			<table class="w-full min-w-[920px] border-collapse text-sm">
				<caption class="caption-bottom pt-3 text-left text-xs text-muted-foreground">
					{note} Listed {ORDER_CAPTIONS[options.order]}.
				</caption>
				<thead>
					<tr class="border-b border-border text-left text-xs text-muted-foreground">
						<th scope="col" class="pr-4 pb-2 pl-4 font-medium">Time, UTC</th>
						<th scope="col" class="pr-4 pb-2 font-medium">Aircraft</th>
						<th scope="col" class="pr-4 pb-2 font-medium">Advisories, in order</th>
						<th scope="col" class="pr-4 pb-2 font-medium">Threat</th>
						<th scope="col" class="pr-4 pb-2 font-medium">Closest approach</th>
						<th scope="col" class="pr-4 pb-2 font-medium">First message</th>
						<th scope="col" class="pr-4 pb-2 font-medium"><span class="sr-only">Replay</span></th>
					</tr>
				</thead>
				{#each items as item (itemKey(item))}
					<tbody
						class={[
							'border-b border-rule',
							item.kind === 'encounter' && 'border-y border-input bg-muted/60'
						]}
					>
						{#if item.kind === 'encounter'}
							<tr>
								<td colspan="7" class="px-4 pt-2.5">{@render encounterLabel(item)}</td>
							</tr>
						{/if}
						{#each summariesOf(item) as summary, index (summary.event.event_key)}
							<tr class={['align-middle', index > 0 && 'border-t border-rule']}>
								<td class="py-3 pr-4 pl-4 font-mono text-sm">{summary.time}</td>
								<td class="py-3 pr-4">
									<div class="flex flex-col">
										{@render callsign(summary)}
										<span class="font-mono text-xs text-muted-foreground">
											{summary.event.address}{summary.event.aircraft_type === null
												? ''
												: ` · ${summary.event.aircraft_type}`}
										</span>
									</div>
								</td>
								<td class="py-3 pr-4">{@render advisories(summary)}</td>
								<td class="py-3 pr-4">{@render threats(summary)}</td>
								<td class="py-3 pr-4">{@render closest(summary)}</td>
								<td class="py-3 pr-4">
									<div class="flex flex-col">
										<span class="font-mono text-[13px]">
											{summary.altitude ?? 'altitude not reported'}
										</span>
										<span class="font-mono text-xs whitespace-nowrap text-muted-foreground">
											{summary.position}
										</span>
									</div>
								</td>
								<td class="py-2 pr-4 text-right">
									<a
										href={replayHref(summary)}
										aria-label={replayLabel(summary)}
										class="inline-flex h-11 items-center gap-1.5 rounded-md border border-border bg-card px-3 text-sm text-foreground no-underline hover:bg-muted"
									>
										Replay <ChevronRight class="size-4" aria-hidden="true" />
									</a>
								</td>
							</tr>
						{/each}
					</tbody>
				{/each}
			</table>
		</div>

		<ul class="flex flex-col md:hidden">
			{#each items as item (itemKey(item))}
				<li class="border-t border-rule first:border-t-0">
					{#if item.kind === 'encounter'}
						<!-- Wider than the cards around it, so its own cards line up with theirs. -->
						<div class="-mx-3 my-2 rounded-md border border-input bg-muted/60 px-3">
							<div class="pt-2.5">{@render encounterLabel(item)}</div>
							{#each summariesOf(item) as summary, index (summary.event.event_key)}
								<div class={[index > 0 && 'border-t border-rule']}>{@render card(summary)}</div>
							{/each}
						</div>
					{:else}
						{#each summariesOf(item) as summary (summary.event.event_key)}
							{@render card(summary)}
						{/each}
					{/if}
				</li>
			{/each}
		</ul>
		<p class="mt-2 text-xs text-muted-foreground md:hidden">{note}</p>
	{/if}
</section>
