<script lang="ts">
	import CalendarIcon from '@lucide/svelte/icons/calendar';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { windowStart, type DateRange, type StripDate } from '#lib/day/load-day.js';
	import { longDate, wholeNumber } from '#lib/format.js';

	let { strip, date, range }: { strip: StripDate[]; date: string; range: DateRange } = $props();

	// A phone shows the dates nearest the shown one; the others are hidden there.
	const PHONE_SIZE = 5;
	const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

	const at = $derived(strip.findIndex((each) => each.date === date));
	const phoneStart = $derived(windowStart(strip.length, at, PHONE_SIZE));

	function dayLabel(day: string): string {
		const when = new Date(`${day}T00:00:00Z`);
		return `${WEEKDAYS[when.getUTCDay()] ?? ''} ${String(when.getUTCDate())}`;
	}

	function countLabel(events: number | null): string {
		if (events === null) return 'no data';
		return events === 1 ? '1 event' : `${wholeNumber(events)} events`;
	}

	function openPicker(event: MouseEvent & { currentTarget: HTMLInputElement }): void {
		// A click on the field itself would only focus its first part in some browsers.
		event.currentTarget.showPicker();
	}

	function pick(event: Event & { currentTarget: HTMLInputElement }): void {
		const picked = event.currentTarget.value;
		if (picked === '' || picked === date) return;
		void goto(resolve('/[date=date]', { date: picked }));
	}
</script>

<nav aria-label="Dates" class="flex gap-1.5">
	{#each strip as each, index (each.date)}
		{@const shown = each.date === date}
		<a
			href={resolve('/[date=date]', { date: each.date })}
			aria-current={shown ? 'date' : undefined}
			aria-label="{longDate(each.date)}, {countLabel(each.events)}"
			class={[
				'flex h-16 max-w-32 min-w-0 flex-1 flex-col items-center justify-center gap-1 rounded-md text-foreground no-underline sm:h-[72px]',
				shown ? 'border-2 border-foreground' : 'border border-border hover:border-foreground/40',
				each.events === null ? 'bg-hatch' : 'bg-card',
				(index < phoneStart || index >= phoneStart + PHONE_SIZE) && 'max-sm:hidden'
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
	{/each}
	<!-- The browser's own date picker reaches any listed date beyond the strip. -->
	<label
		class="relative grid h-16 w-12 flex-none place-items-center rounded-md border border-border bg-card text-foreground focus-within:ring-3 focus-within:ring-ring/50 hover:border-foreground/40 sm:h-[72px] sm:w-14"
	>
		<CalendarIcon class="size-[18px]" aria-hidden="true" />
		<input
			type="date"
			aria-label="Pick another date"
			min={range.first}
			max={range.last}
			value={date}
			onclick={openPicker}
			onchange={pick}
			class="absolute inset-0 cursor-pointer opacity-0"
		/>
	</label>
</nav>
