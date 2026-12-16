<script lang="ts">
	import CalendarIcon from '@lucide/svelte/icons/calendar';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import { parseDate, type DateValue } from '@internationalized/date';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { Calendar } from '#lib/components/ui/calendar/index.js';
	import * as Popover from '#lib/components/ui/popover/index.js';
	import { tilePlans } from '#lib/day/date-strip.js';
	import type { DateRange, StripDate } from '#lib/day/load-day.js';
	import { longDate, shortDate, wholeNumber } from '#lib/format.js';

	let {
		strip,
		date,
		range,
		latest,
		withData
	}: {
		strip: StripDate[];
		date: string;
		range: DateRange;
		latest: string | null;
		withData: readonly string[];
	} = $props();

	let picking = $state(false);
	const offered = $derived(new Set(withData));

	const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

	const plans = $derived(
		tilePlans(
			strip.map((each) => each.date),
			date,
			latest
		)
	);

	const tile =
		'flex h-16 max-w-32 min-w-0 flex-1 flex-col items-center justify-center gap-1 rounded-md text-foreground no-underline sm:h-[72px]';

	function dayLabel(day: string): string {
		const when = new Date(`${day}T00:00:00Z`);
		return `${WEEKDAYS[when.getUTCDay()] ?? ''} ${String(when.getUTCDate())}`;
	}

	function countLabel(events: number | null): string {
		if (events === null) return 'no data';
		return events === 1 ? '1 event' : `${wholeNumber(events)} events`;
	}

	// Dates without data stay on the calendar, greyed out, so a gap still shows as a gap.
	function hasNoData(day: DateValue): boolean {
		return !offered.has(day.toString());
	}

	function pick(day: DateValue | undefined): void {
		picking = false;
		if (day === undefined || day.toString() === date) return;
		void goto(resolve('/[date=date]', { date: day.toString() }));
	}
</script>

<nav aria-label="Dates" class="flex gap-1.5">
	{#each strip as each, index (each.date)}
		{@const plan = plans[index]}
		{@const shown = each.date === date}
		{#if plan?.wide === 'date' || plan?.phone === 'date'}
			<a
				href={resolve('/[date=date]', { date: each.date })}
				aria-current={shown ? 'date' : undefined}
				aria-label="{longDate(each.date)}, {countLabel(each.events)}"
				class={[
					tile,
					shown ? 'border-2 border-foreground' : 'border border-border hover:border-foreground/40',
					each.events === null ? 'bg-hatch' : 'bg-card',
					plan.wide !== 'date' && 'sm:hidden',
					plan.phone !== 'date' && 'max-sm:hidden'
				]}
			>
				<span class="text-xs text-muted-foreground">{dayLabel(each.date)}</span>
				{#if each.events === null}
					<span class="rounded-sm bg-card/90 px-1.5 text-xs text-ink-soft">no data</span>
				{:else}
					<span
						class={[
							'font-mono text-[15px] font-medium sm:text-lg',
							each.events === 0 && 'text-muted-foreground'
						]}
					>
						{wholeNumber(each.events)}
					</span>
				{/if}
			</a>
		{/if}
		{#if latest !== null && (plan?.wide === 'latest' || plan?.phone === 'latest')}
			<a
				href={resolve('/[date=date]', { date: latest })}
				aria-label="Latest date with data, {longDate(latest)}"
				class={[
					tile,
					'border border-border bg-card hover:border-foreground/40',
					plan.wide !== 'latest' && 'sm:hidden',
					plan.phone !== 'latest' && 'max-sm:hidden'
				]}
			>
				<span class="text-xs text-muted-foreground">Latest</span>
				<span
					class="inline-flex items-center gap-0.5 text-[13px] font-medium whitespace-nowrap sm:text-sm"
				>
					{shortDate(latest)}<ChevronRight class="size-3.5 max-sm:hidden" aria-hidden="true" />
				</span>
			</a>
		{/if}
	{/each}
	<Popover.Root bind:open={picking}>
		<Popover.Trigger
			aria-label="Pick another date"
			class="grid h-16 w-12 flex-none place-items-center rounded-md border border-border bg-card text-foreground hover:border-foreground/40 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none sm:h-[72px] sm:w-14"
		>
			<CalendarIcon class="size-[18px]" aria-hidden="true" />
		</Popover.Trigger>
		<Popover.Content align="end" class="w-auto p-0">
			<Calendar
				type="single"
				value={parseDate(date)}
				minValue={parseDate(range.first)}
				maxValue={parseDate(range.last)}
				isDateDisabled={hasNoData}
				onValueChange={pick}
				locale="en-GB"
				weekStartsOn={0}
			/>
		</Popover.Content>
	</Popover.Root>
</nav>
