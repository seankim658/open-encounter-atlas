<script lang="ts">
	import { utcClock } from '#lib/format.js';
	import type { ClipHistory } from '#lib/replay/aircraft-moment.js';
	import { nameOf, type Aircraft, type EventView, type Role } from '#lib/replay/event-view.js';
	import { momentTable, type MomentCell, type MomentRow } from '#lib/replay/moment-rows.js';
	import type { ReplayState } from '#lib/replay/replay-state.svelte.js';

	let {
		replay,
		view,
		histories
	}: {
		replay: ReplayState;
		view: EventView;
		histories: ReadonlyMap<string, ClipHistory>;
	} = $props();

	const shown = $derived(view.aircraft.filter((aircraft) => histories.has(aircraft.address)));
	const table = $derived(
		momentTable(shown.map((aircraft) => histories.get(aircraft.address)?.at(replay.now) ?? null))
	);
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
</script>

{#snippet cell(value: MomentCell | null)}
	{#if value === null}
		<span class="text-muted-foreground">not reported</span>
	{:else}
		<span class="font-mono text-[13px]">{value.value}</span>
		{#if value.meaning}
			<div class="text-xs text-ink-soft">{value.meaning}</div>
		{/if}
		{#if value.caution}
			<div class="text-xs font-medium text-foreground">{value.caution}</div>
		{/if}
		{#if value.age}
			<div class="text-xs text-muted-foreground">{value.age}</div>
		{/if}
	{/if}
{/snippet}

{#snippet heading(aircraft: Aircraft)}
	<span class="mr-1.5 inline-block size-3 rounded-[2px] align-[-1px] {swatch[aircraft.role]}"
	></span>{nameOf(aircraft)}
	<div class="text-xs font-normal text-muted-foreground">{roleLabel[aircraft.role]}</div>
{/snippet}

{#snippet list(title: string, rows: MomentRow[], index: number)}
	<h4 class="mt-3 text-xs font-semibold tracking-[0.06em] text-muted-foreground uppercase">
		{title}
	</h4>
	<dl class="mt-1 grid grid-cols-[minmax(6.5rem,auto)_1fr] text-sm">
		{#each rows as row (row.label)}
			<dt class="border-t border-rule py-2 pr-3 text-[13px] text-ink-soft">{row.label}</dt>
			<dd class="border-t border-rule py-2">{@render cell(row.cells[index] ?? null)}</dd>
		{/each}
	</dl>
{/snippet}

{#snippet group(title: string, rows: MomentRow[])}
	<tbody>
		<tr>
			<th
				scope="colgroup"
				colspan={shown.length + 1}
				class="sticky left-0 bg-card pt-3 pb-1 text-left text-xs font-semibold tracking-[0.06em] text-muted-foreground uppercase"
			>
				{title}
			</th>
		</tr>
		{#each rows as row (row.label)}
			<tr class="border-t border-rule align-top">
				<th
					scope="row"
					class="sticky left-0 bg-card py-2 pr-3 text-left text-[13px] font-normal text-ink-soft"
				>
					{row.label}
				</th>
				{#each row.cells as value, index (index)}
					<td class="min-w-[180px] py-2 pr-3">{@render cell(value)}</td>
				{/each}
			</tr>
		{/each}
	</tbody>
{/snippet}

{#if shown.length > 0}
	<section
		aria-labelledby="aircraft-now-heading"
		class="rounded-lg border border-border bg-card p-4 sm:p-5"
	>
		<h2 id="aircraft-now-heading" class="font-serif text-xl font-semibold">
			At {utcClock(replay.now)} UTC
		</h2>
		<p class="mt-1 max-w-[72ch] text-[13px] leading-snug text-ink-soft">
			Each value is the latest the aircraft sent at or before this moment, with how long before it
			was sent. Most track points carry no reported state, so a value can be minutes old.
		</p>
		<!-- A phone has no room for a column per aircraft, so each aircraft gets its own list. -->
		<div class="mt-3 space-y-5 sm:hidden">
			{#each shown as aircraft, index (aircraft.address)}
				<div>
					<h3 class="font-semibold">
						{@render heading(aircraft)}
					</h3>
					{@render list('Latest track point', table.track, index)}
					{@render list('Latest reported', table.reported, index)}
				</div>
			{/each}
		</div>
		<!-- Focusable, so the table can be scrolled from the keyboard when it outgrows the page. -->
		<!-- svelte-ignore a11y_no_noninteractive_tabindex -->
		<div
			class="mt-2 hidden overflow-x-auto focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none sm:block"
			role="region"
			aria-labelledby="aircraft-now-heading"
			tabindex="0"
		>
			<table class="w-full border-collapse text-sm">
				<thead>
					<tr class="align-bottom">
						<td class="sticky left-0 bg-card"></td>
						{#each shown as aircraft (aircraft.address)}
							<th scope="col" class="pr-3 pb-1 text-left font-semibold">
								{@render heading(aircraft)}
							</th>
						{/each}
					</tr>
				</thead>
				{@render group('Latest track point', table.track)}
				{@render group('Latest reported', table.reported)}
			</table>
		</div>
	</section>
{/if}
