<script lang="ts">
	import { resolve } from '$app/paths';
	import type { ResolvedPathname } from '$app/types';
	import Search from '@lucide/svelte/icons/search';
	import Users from '@lucide/svelte/icons/users';
	import * as ToggleGroup from '#lib/components/ui/toggle-group/index.js';
	import {
		DEFAULT_OPTIONS,
		EVENT_ORDERS,
		listItems,
		THREAT_FILTERS,
		threatCounts,
		type EventOrder,
		type ListItem,
		type ListOptions,
		type ThreatFilter
	} from '#lib/day/event-list.js';
	import { encounterNote, eventSummary, type EventSummary } from '#lib/day/event-summary.js';
	import type { EventRow } from '#lib/data/published-columns.js';

	let {
		events,
		options,
		onchange
	}: {
		events: EventRow[];
		options: ListOptions;
		onchange: (options: ListOptions) => void;
	} = $props();

	const ORDER_LABELS: Record<EventOrder, string> = {
		earliest: 'Earliest first',
		latest: 'Latest first',
		closest: 'Closest approach, nearest first'
	};
	const ORDER_CAPTIONS: Record<EventOrder, string> = {
		earliest: 'earliest first',
		latest: 'latest first',
		closest: 'smallest slant distance at closest approach first'
	};
	const THREAT_LABELS: Record<ThreatFilter, string> = {
		all: 'All',
		reported: 'Threat reported',
		none: 'None reported'
	};
	// Phones show the shorter labels, so the three choices fit on one line.
	const SHORT_THREAT_LABELS: Record<ThreatFilter, string> = {
		all: 'All',
		reported: 'Threat',
		none: 'None'
	};

	const items = $derived(listItems(events, options));
	const counts = $derived(threatCounts(events));
	const shown = $derived(items.reduce((total, item) => total + summariesOf(item).length, 0));

	function summariesOf(item: ListItem): EventSummary[] {
		const rows = item.kind === 'event' ? [item.event] : item.events;
		return rows.map((event) => eventSummary(event, events));
	}

	function replayHref(summary: EventSummary): ResolvedPathname {
		return resolve('/[date=date]/[address=address]/[time=time]', summary.replay);
	}

	function replayLabel(summary: EventSummary): string {
		return `Replay ${summary.event.callsign ?? summary.event.address} at ${summary.time}`;
	}

	const toggleItem =
		'h-10 px-3 text-sm whitespace-nowrap data-[state=on]:bg-selected data-[state=on]:text-selected-foreground';
	const control =
		'h-10 rounded-md border border-input bg-card px-3 text-sm focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none';
</script>

{#snippet callsign(summary: EventSummary)}
	{#if summary.event.callsign === null}
		<span class="font-normal text-muted-foreground">No callsign</span>
	{:else}
		{summary.event.callsign}
	{/if}
{/snippet}

{#snippet advisories(summary: EventSummary)}
	<span class="inline-flex flex-wrap gap-1">
		{#each summary.event.advisories as advisory, index (index)}
			<span class="rounded border border-border bg-background px-[7px] py-0.5 text-[13px]">
				{advisory}
			</span>
		{/each}
	</span>
{/snippet}

{#snippet threats(summary: EventSummary)}
	{#if summary.threats.length === 0}
		<span class="text-ink-soft">None reported</span>
	{:else}
		{#each summary.threats as threat (threat.address)}
			<div>
				<span class="font-mono text-[13px]">{threat.address}</span>
				{#if threat.alsoAdvised}
					<div class="text-xs text-muted-foreground">
						{threat.callsign === null ? 'Also advised' : `${threat.callsign}, also advised`}
					</div>
				{/if}
			</div>
		{/each}
	{/if}
{/snippet}

{#snippet closest(summary: EventSummary)}
	{#if summary.closest.kind === 'measured'}
		<span class="font-mono text-[13px] whitespace-nowrap">{summary.closest.text}</span>
		{#if summary.closest.atDataEdge}
			<div class="text-xs text-ink-soft">at the edge of the data, may have been closer</div>
		{/if}
	{:else}
		<span class="text-muted-foreground" aria-hidden="true">—</span>
		<span class="text-xs text-ink-soft">{summary.closest.reason}</span>
	{/if}
{/snippet}

{#snippet encounterLabel(item: ListItem)}
	{#if item.kind === 'encounter'}
		<span class="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
			<Users class="size-3.5" aria-hidden="true" />
			Encounter · {encounterNote(item.events)}
		</span>
	{/if}
{/snippet}

<section
	aria-labelledby="events-heading"
	class="mt-8 rounded-lg border border-border bg-card p-4 sm:p-5"
>
	<h2 id="events-heading" class="mb-3.5 font-serif text-2xl font-semibold">
		Events
		<span class="font-sans text-[15px] font-normal text-muted-foreground">
			{events.length} on this date
		</span>
	</h2>

	<div role="search" class="mb-4 flex flex-wrap items-center gap-2.5">
		<div class="relative max-w-[360px] flex-[1_1_260px]">
			<label for="event-search" class="sr-only">Find a callsign or address</label>
			<Search
				class="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
				aria-hidden="true"
			/>
			<input
				id="event-search"
				type="search"
				placeholder="Find a callsign or address"
				autocomplete="off"
				spellcheck="false"
				class="{control} w-full pl-9"
				value={options.query}
				oninput={(event) => {
					onchange({ ...options, query: event.currentTarget.value });
				}}
			/>
		</div>
		<ToggleGroup.Root
			type="single"
			variant="outline"
			aria-label="Threat"
			class="bg-card"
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
					<span class="hidden sm:inline">{THREAT_LABELS[threat]}</span>
					<span class="sm:hidden">{SHORT_THREAT_LABELS[threat]}</span>
					<span class="opacity-75">{counts[threat]}</span>
				</ToggleGroup.Item>
			{/each}
		</ToggleGroup.Root>
		<div class="sm:ml-auto">
			<label for="event-order" class="sr-only">Order</label>
			<select
				id="event-order"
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
		</div>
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
			class="hidden overflow-x-auto focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none md:block"
			role="region"
			aria-labelledby="events-heading"
			tabindex="0"
		>
			<table class="w-full min-w-[1000px] border-collapse text-sm">
				<caption class="pb-2.5 text-left text-[13px] text-muted-foreground">
					Every advisory event whose first position is in the contiguous US, {ORDER_CAPTIONS[
						options.order
					]}.
				</caption>
				<thead>
					<tr class="text-left text-xs text-muted-foreground">
						<th scope="col" class="pr-3 pb-2 pl-2 font-medium">Time, UTC</th>
						<th scope="col" class="pr-3 pb-2 font-medium">Callsign</th>
						<th scope="col" class="pr-3 pb-2 font-medium">Type</th>
						<th scope="col" class="pr-3 pb-2 font-medium">Advisories, as broadcast</th>
						<th scope="col" class="pr-3 pb-2 font-medium">Threat</th>
						<th scope="col" class="pr-3 pb-2 font-medium">Closest approach</th>
						<th scope="col" class="pr-3 pb-2 font-medium">First position</th>
						<th scope="col" class="pb-2 font-medium"><span class="sr-only">Replay</span></th>
					</tr>
				</thead>
				{#each items as item (item.kind === 'event' ? item.event.event_key : item.encounterKey)}
					<tbody>
						{#if item.kind === 'encounter'}
							<tr>
								<td colspan="8" class="pt-3 pb-1">{@render encounterLabel(item)}</td>
							</tr>
						{/if}
						{#each summariesOf(item) as summary, index (summary.event.event_key)}
							<tr
								class={[
									'align-top',
									index === 0 ? 'border-t border-rule' : 'border-t border-dashed border-border',
									item.kind === 'encounter' && 'bg-row-tint'
								]}
							>
								<td class="py-3 pr-3 pl-2 font-mono text-[13px]">{summary.time}</td>
								<td class="py-3 pr-3">
									<div class="font-semibold">{@render callsign(summary)}</div>
									<div class="font-mono text-xs text-muted-foreground">
										{summary.event.address}
									</div>
								</td>
								<td class="py-3 pr-3 font-mono text-[13px]">
									{summary.event.aircraft_type ?? '—'}
								</td>
								<td class="py-3 pr-3">{@render advisories(summary)}</td>
								<td class="py-3 pr-3">{@render threats(summary)}</td>
								<td class="py-3 pr-3">{@render closest(summary)}</td>
								<td class="py-3 pr-3 text-[13px]">
									<div class="font-mono whitespace-nowrap">{summary.position}</div>
									<div class="text-muted-foreground">
										{summary.altitude ?? 'altitude not reported'}
									</div>
								</td>
								<td class="py-1.5 pr-2 text-right">
									<a
										href={replayHref(summary)}
										aria-label={replayLabel(summary)}
										class="inline-flex h-11 min-w-11 items-center justify-center rounded-md border border-border px-3 font-medium no-underline hover:bg-muted"
									>
										Replay
									</a>
								</td>
							</tr>
						{/each}
					</tbody>
				{/each}
			</table>
		</div>

		<ul class="flex flex-col gap-3 md:hidden">
			{#each items as item (item.kind === 'event' ? item.event.event_key : item.encounterKey)}
				<li class="flex flex-col gap-2">
					{@render encounterLabel(item)}
					{#each summariesOf(item) as summary (summary.event.event_key)}
						<article class="flex flex-col gap-2.5 rounded-md border border-border p-3.5">
							<div class="flex items-start justify-between gap-3">
								<div>
									<span class="font-semibold">{@render callsign(summary)}</span>
									<span class="font-mono text-xs text-muted-foreground">
										{summary.event.address}{summary.event.aircraft_type
											? ` · ${summary.event.aircraft_type}`
											: ''}
									</span>
								</div>
								<span class="font-mono text-[13px]">{summary.time}</span>
							</div>
							{@render advisories(summary)}
							<dl class="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1.5 text-[13px]">
								<dt class="text-muted-foreground">Threat</dt>
								<dd>{@render threats(summary)}</dd>
								<dt class="text-muted-foreground">Closest</dt>
								<dd>{@render closest(summary)}</dd>
								<dt class="text-muted-foreground">Position</dt>
								<dd>
									<span class="font-mono">{summary.position}</span>{summary.altitude
										? `, ${summary.altitude}`
										: ''}
								</dd>
							</dl>
							<a
								href={replayHref(summary)}
								aria-label={replayLabel(summary)}
								class="inline-flex h-11 items-center justify-center rounded-md border border-border font-medium no-underline hover:bg-muted"
							>
								Replay
							</a>
						</article>
					{/each}
				</li>
			{/each}
		</ul>
	{/if}
</section>
