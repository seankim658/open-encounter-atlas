<script lang="ts">
	import type { DetectionConfig } from '#lib/data/detection-config.js';
	import { duration, utcClock } from '#lib/format.js';
	import {
		CHAR_WIDTH,
		extentsOverlap,
		drawnWidth,
		labelExtent,
		linear,
		placeLabels,
		SCRUBBER_PAD,
		type Anchor,
		type LabelRequest
	} from '#lib/replay/chart-scale.js';
	import { nameOf, type EventView } from '#lib/replay/event-view.js';
	import type { ReplayState } from '#lib/replay/replay-state.svelte.js';
	import {
		gapsOf,
		jumpsOf,
		keyAction,
		markNear,
		relativeLabel,
		type Jump,
		type Mark
	} from '#lib/replay/timeline.js';
	import type { Track } from '#lib/replay/track.js';
	import { ROLE_FILL } from './roles';

	let {
		replay,
		view,
		tracks,
		config
	}: {
		replay: ReplayState;
		view: EventView;
		tracks: ReadonlyMap<string, Track>;
		config: DetectionConfig;
	} = $props();

	const PAD = SCRUBBER_PAD;
	const TRACK_Y = 44;
	const LABELS_UP_TO_MS = 300_000;
	const HOVER_DISTANCE = 6;
	// The advisories' labels take the upper row first, beside the window's end times.
	const UPPER_ROW_Y = 74;
	const LOWER_ROW_Y = 88;

	// The drawings are as wide as the page gives them, so their text keeps its size on a phone.
	let measuredWidth = $state(860);
	const width = $derived(drawnWidth(measuredWidth));

	const limit = $derived(config.ra.cpa_max_gap_seconds);
	const event = $derived(view.event);
	const shown = $derived(replay.window);
	const x = $derived(linear([shown.start, shown.end], [PAD, width - PAD]));
	const inWindow = (time: number) => time >= shown.start && time <= shown.end;
	const marks = $derived(replay.marks.filter((mark) => inWindow(mark.time)));
	const jumps = $derived(jumpsOf(view));
	const labelled = $derived(shown.end - shown.start <= LABELS_UP_TO_MS);
	// The jump labels name the marks. The closest approach's sits below the
	// advisories', and the window's end times give way to all of them.
	const jumpLabels = $derived.by(() => {
		if (!labelled) return [];
		const visible = jumps.filter((jump) => inWindow(jump.time));
		const ordered = [
			...visible.filter((jump) => jump.kind === 'closest'),
			...visible.filter((jump) => jump.kind !== 'closest')
		];
		const placed = placeLabels(ordered.map(labelRequest), [0, width]);
		return ordered.flatMap((jump, index) => {
			const place = placed[index];
			return place === undefined
				? []
				: [{ jump, ...place, y: place.row === 0 ? UPPER_ROW_Y : LOWER_ROW_Y }];
		});
	});
	const startLabel = $derived(utcClock(shown.start));
	const endLabel = $derived(utcClock(shown.end));
	const rowExtents = $derived(
		jumpLabels
			.filter((label) => label.row === 0)
			.map((label) => labelExtent(label.x, label.jump.label, label.anchor, CHAR_WIDTH.sans))
	);
	const showStart = $derived(
		!rowExtents.some((extent) =>
			extentsOverlap(extent, labelExtent(PAD, startLabel, 'start', CHAR_WIDTH.mono))
		)
	);
	const showEnd = $derived(
		!rowExtents.some((extent) =>
			extentsOverlap(extent, labelExtent(width - PAD, endLabel, 'end', CHAR_WIDTH.mono))
		)
	);
	const band = $derived({
		start: Math.max(event.start_utc, shown.start),
		end: Math.min(event.end_utc, shown.end)
	});
	const measured = $derived(
		view.aircraft
			.filter((aircraft) => aircraft.role !== 'nearby')
			.flatMap((aircraft) => tracks.get(aircraft.address) ?? [])
	);
	const gaps = $derived(gapsOf(measured, shown, limit));
	const relative = $derived(relativeLabel(replay.now, view));

	let hovered = $state<Mark | undefined>(undefined);

	function markPath(mark: Mark): string {
		const mx = x(mark.time);
		return mark.own
			? `M${String(mx)},${String(TRACK_Y - 5)} l-4.5,-9 h9 z`
			: `M${String(mx)},${String(TRACK_Y + 5)} l-4.5,9 h9 z`;
	}

	function onKeydown(keyboard: KeyboardEvent): void {
		if (keyboard.key === 'Enter' && hovered !== undefined) {
			keyboard.preventDefault();
			replay.seek(hovered.time);
			return;
		}
		const action = keyAction(keyboard.key, keyboard.shiftKey);
		if (action === undefined) return;
		keyboard.preventDefault();
		replay.apply(action);
	}

	function onPointerMove(pointer: PointerEvent): void {
		hovered = markNear(marks, pointer.offsetX, x, HOVER_DISTANCE);
	}

	// The range input has already set the time under the pointer, which lands
	// between marks, so a click on a hovered mark moves to the mark itself.
	function onClick(): void {
		if (hovered !== undefined) replay.seek(hovered.time);
	}

	// The first advisory's label reaches back from its mark and the others reach
	// forward, so labels of close marks part rather than collide.
	function labelRequest(jump: Jump, index: number, ordered: readonly Jump[]): LabelRequest {
		const options: { row: number; anchor: Anchor }[] =
			jump.kind === 'closest'
				? [
						{ row: 1, anchor: 'middle' },
						{ row: 1, anchor: 'end' },
						{ row: 1, anchor: 'start' }
					]
				: advisoryOptions(ordered.findIndex((each) => each.kind !== 'closest') === index);
		return { x: x(jump.time), text: jump.label, charWidth: CHAR_WIDTH.sans, options };
	}

	function advisoryOptions(first: boolean): { row: number; anchor: Anchor }[] {
		const [near, far]: [Anchor, Anchor] = first ? ['end', 'start'] : ['start', 'end'];
		return [
			{ row: 0, anchor: near },
			{ row: 0, anchor: far },
			{ row: 1, anchor: near },
			{ row: 1, anchor: far }
		];
	}

	function aircraftName(address: string): string {
		const aircraft = view.aircraft.find((each) => each.address === address);
		return aircraft ? nameOf(aircraft) : address;
	}
</script>

<div class="relative" bind:clientWidth={measuredWidth}>
	<svg
		viewBox="0 0 {width} 92"
		height="92"
		class="block w-full overflow-visible"
		aria-hidden="true"
	>
		<defs>
			<pattern
				id="gap-hatch"
				width="6"
				height="6"
				patternUnits="userSpaceOnUse"
				patternTransform="rotate(45)"
			>
				<line x1="0" y1="0" x2="0" y2="6" class="stroke-muted-foreground" stroke-width="2" />
			</pattern>
		</defs>
		<rect x={PAD} y="41" width={width - 2 * PAD} height="6" rx="3" class="fill-secondary" />
		<rect
			x={PAD}
			y="41"
			width={Math.max(0, x(replay.now) - PAD)}
			height="6"
			rx="3"
			class="fill-muted-foreground"
			opacity="0.45"
		/>
		{#if band.end > band.start}
			<rect
				x={x(band.start)}
				y="41"
				width={x(band.end) - x(band.start)}
				height="6"
				class="fill-advisory"
				opacity="0.55"
			/>
		{/if}
		{#each gaps as gap (gap.start)}
			<rect
				x={x(gap.start)}
				y="38"
				width={x(gap.end) - x(gap.start)}
				height="12"
				fill="url(#gap-hatch)"
			/>
			{#if x(gap.end) - x(gap.start) > 60}
				<text
					x={(x(gap.start) + x(gap.end)) / 2}
					y="32"
					text-anchor="middle"
					class="fill-ink-soft text-[11px]"
				>
					No data {duration(Math.round((gap.end - gap.start) / 1000))}
				</text>
			{/if}
		{/each}
		{#each marks as mark (mark.time)}
			<path d={markPath(mark)} class={ROLE_FILL[mark.own ? 'advisory' : 'threat']} />
		{/each}
		{#if event.cpa_utc !== null && inWindow(event.cpa_utc)}
			<rect
				x={x(event.cpa_utc) - 5}
				y="39"
				width="10"
				height="10"
				transform="rotate(45 {x(event.cpa_utc)} {TRACK_Y})"
				class="fill-card stroke-foreground"
				stroke-width="2"
			/>
		{/if}
		<line
			x1={x(replay.now)}
			x2={x(replay.now)}
			y1="20"
			y2="62"
			class="stroke-foreground"
			stroke-width="2"
		/>
		<circle cx={x(replay.now)} cy="14" r="8" class="fill-foreground" />
		{#each jumpLabels as label (label.jump.label)}
			<text
				x={label.x}
				y={label.y}
				text-anchor={label.anchor}
				class="fill-foreground text-[11px] {label.jump.kind === 'closest' ? 'font-semibold' : ''}"
			>
				{label.jump.label}
			</text>
		{/each}
		{#if showStart}
			<text x={PAD} y={UPPER_ROW_Y} class="fill-muted-foreground font-mono text-[11px]">
				{startLabel}
			</text>
		{/if}
		{#if showEnd}
			<text
				x={width - PAD}
				y={UPPER_ROW_Y}
				text-anchor="end"
				class="fill-muted-foreground font-mono text-[11px]"
			>
				{endLabel}
			</text>
		{/if}
	</svg>
	<label for="replay-time" class="sr-only">Replay time</label>
	<input
		id="replay-time"
		type="range"
		min={shown.start}
		max={shown.end}
		step="100"
		value={replay.now}
		aria-valuetext="{utcClock(replay.now)} UTC, {relative}"
		oninput={(input) => {
			replay.seek(Number(input.currentTarget.value));
		}}
		onkeydown={onKeydown}
		onclick={onClick}
		onpointermove={onPointerMove}
		onpointerleave={() => {
			hovered = undefined;
		}}
		class="absolute inset-x-0 top-0 m-0 h-16 w-full cursor-pointer opacity-0"
	/>
	{#if hovered}
		<div
			role="status"
			class="pointer-events-none absolute -top-12 -translate-x-1/2 rounded-md bg-foreground px-2.5 py-1.5 text-xs whitespace-nowrap text-background"
			style:left="{x(hovered.time)}px"
		>
			<span class="font-mono">{utcClock(hovered.time, 1)}</span> · {aircraftName(hovered.address)} ·
			{hovered.advisory}
		</div>
	{/if}
</div>
