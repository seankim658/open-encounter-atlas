<script lang="ts">
	import Pause from '@lucide/svelte/icons/pause';
	import Play from '@lucide/svelte/icons/play';
	import SkipBack from '@lucide/svelte/icons/skip-back';
	import SkipForward from '@lucide/svelte/icons/skip-forward';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as ToggleGroup from '#lib/components/ui/toggle-group/index.js';
	import type { DetectionConfig } from '#lib/data/detection-config.js';
	import { duration, utcClock } from '#lib/format.js';
	import {
		CHAR_WIDTH,
		extentsOverlap,
		labelExtent,
		linear,
		runsPath,
		type Anchor
	} from '#lib/replay/chart-scale.js';
	import { nameOf, type EventView } from '#lib/replay/event-view.js';
	import { apartAt, latestAdvisory, measuredThreat } from '#lib/replay/readouts.js';
	import type { ReplayState } from '#lib/replay/replay-state.svelte.js';
	import {
		gapsOf,
		jumpsOf,
		keyAction,
		markNear,
		relativeLabel,
		SPEEDS,
		type Mark
	} from '#lib/replay/timeline.js';
	import type { Track } from '#lib/replay/track.js';
	import { altitudeRange } from '#lib/replay/chart-scale.js';
	import { ROLE_FILL, ROLE_STROKE } from './roles';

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

	const PAD = 14;
	const TRACK_Y = 44;
	const LABELS_UP_TO_MS = 300_000;
	const HOVER_DISTANCE = 6;

	// The drawings are as wide as the page gives them, so their text keeps its size on a phone.
	let width = $state(860);

	const limit = $derived(config.ra.cpa_max_gap_seconds);
	const event = $derived(view.event);
	const own = $derived(view.aircraft[0]);
	const partner = $derived(view.partner);
	const shown = $derived(replay.window);
	const x = $derived(linear([shown.start, shown.end], [PAD, width - PAD]));
	const inWindow = (time: number) => time >= shown.start && time <= shown.end;
	const marks = $derived(replay.marks.filter((mark) => inWindow(mark.time)));
	const jumps = $derived(jumpsOf(view));
	const labelled = $derived(shown.end - shown.start <= LABELS_UP_TO_MS);
	// The jump labels name the marks, so the window's end times give way to them.
	const jumpLabels = $derived(
		labelled
			? jumps
					.filter((jump) => inWindow(jump.time))
					.map((jump, index) => {
						const closest = jump.kind === 'closest';
						const anchor: Anchor = closest ? 'middle' : index === 0 ? 'end' : 'start';
						const labelX = x(jump.time) + (closest ? 0 : index === 0 ? -4 : 4);
						return { jump, anchor, x: labelX, y: closest ? 88 : 74 };
					})
			: []
	);
	const startLabel = $derived(utcClock(shown.start));
	const endLabel = $derived(utcClock(shown.end));
	const rowExtents = $derived(
		jumpLabels
			.filter((label) => label.y === 74)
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
	const threat = $derived(measuredThreat(view));
	const latest = $derived(latestAdvisory(replay.marks, replay.now));
	const relative = $derived(relativeLabel(replay.now, view));

	const overviewRange = $derived(
		altitudeRange(
			[...tracks.values()].flatMap((track) => track.runs(limit)),
			replay.clip
		)
	);
	const overviewX = $derived(linear([replay.clip.start, replay.clip.end], [0, width]));
	const overviewY = $derived(linear(overviewRange ?? [0, 1], [26, 0]));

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

	function aircraftName(address: string): string {
		const aircraft = view.aircraft.find((each) => each.address === address);
		return aircraft ? nameOf(aircraft) : address;
	}

	const toggleItem =
		'h-10 min-w-12 px-3 text-sm data-[state=on]:bg-foreground data-[state=on]:text-background';
</script>

<section
	aria-label="Replay controls"
	class="flex flex-col gap-2.5 rounded-lg border border-border bg-card px-5 py-4"
>
	<div class="flex flex-wrap items-center gap-2">
		<Button
			variant="outline"
			class="size-11"
			aria-label="Step back 1 second"
			onclick={() => {
				replay.apply({ kind: 'step', seconds: -1 });
			}}
		>
			<SkipBack />
		</Button>
		<Button
			class="h-11 min-w-26 px-4 text-sm"
			onclick={() => {
				replay.toggle();
			}}
		>
			{#if replay.playing}<Pause />Pause{:else}<Play />Play{/if}
		</Button>
		<Button
			variant="outline"
			class="size-11"
			aria-label="Step forward 1 second"
			onclick={() => {
				replay.apply({ kind: 'step', seconds: 1 });
			}}
		>
			<SkipForward />
		</Button>
		<ToggleGroup.Root
			type="single"
			variant="outline"
			aria-label="Speed"
			value={String(replay.speed)}
			onValueChange={(value: string) => {
				const speed = SPEEDS.find((each) => String(each) === value);
				if (speed !== undefined) replay.speed = speed;
			}}
		>
			{#each SPEEDS as speed (speed)}
				<ToggleGroup.Item value={String(speed)} class={toggleItem}>{speed}×</ToggleGroup.Item>
			{/each}
		</ToggleGroup.Root>
		<div class="ml-auto text-right">
			<div class="font-mono text-xl font-medium">
				{utcClock(replay.now)} <span class="text-[13px] text-muted-foreground">UTC</span>
			</div>
			<div class="text-[13px] text-muted-foreground">{relative}</div>
		</div>
	</div>

	<div class="relative" bind:clientWidth={width}>
		<svg viewBox="0 0 {width} 92" class="block h-auto w-full overflow-visible" aria-hidden="true">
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
				<text x={PAD} y="74" class="fill-muted-foreground font-mono text-[11px]">{startLabel}</text>
			{/if}
			{#if showEnd}
				<text
					x={width - PAD}
					y="74"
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

	<div class="flex flex-wrap items-center justify-between gap-2">
		<div class="flex flex-wrap gap-x-3.5 gap-y-1 text-xs text-ink-soft">
			<span class="inline-flex items-center gap-1.5">
				<svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
					<path d="M5 9 0.5 0h9z" class="fill-advisory" />
				</svg>{own ? nameOf(own) : event.address} message
			</span>
			{#if partner}
				<span class="inline-flex items-center gap-1.5">
					<svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
						<path d="M5 1 0.5 10h9z" class="fill-threat" />
					</svg>{nameOf({ callsign: partner.callsign, address: partner.address })} message
				</span>
			{/if}
			{#if event.cpa_utc !== null}
				<span class="inline-flex items-center gap-1.5">
					<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
						<rect
							x="2.5"
							y="2.5"
							width="7"
							height="7"
							transform="rotate(45 6 6)"
							class="fill-card stroke-foreground"
							stroke-width="1.6"
						/>
					</svg>Closest approach
				</span>
			{/if}
			<span class="inline-flex items-center gap-1.5">
				<span class="h-1.5 w-3.5 bg-advisory opacity-55"></span>Advisory event
			</span>
			{#if gaps.length > 0}
				<span class="inline-flex items-center gap-1.5">
					<svg width="14" height="8" aria-hidden="true">
						<rect width="14" height="8" fill="url(#gap-hatch)" />
					</svg>No data
				</span>
			{/if}
		</div>
		<ToggleGroup.Root
			type="single"
			variant="outline"
			aria-label="Scrubber range"
			value={replay.mode}
			onValueChange={(value: string) => {
				if (value === 'focus' || value === 'clip') replay.mode = value;
			}}
		>
			<ToggleGroup.Item value="focus" class="{toggleItem} h-8.5 text-[13px]">
				±2 min
			</ToggleGroup.Item>
			<ToggleGroup.Item value="clip" class="{toggleItem} h-8.5 text-[13px]">
				Whole clip
			</ToggleGroup.Item>
		</ToggleGroup.Root>
	</div>

	<div>
		<div class="mb-0.5 text-[11px] text-muted-foreground">
			Whole clip, {utcClock(replay.clip.start)} to {utcClock(replay.clip.end)} · shaded: the part in the
			scrubber
		</div>
		<svg
			viewBox="0 0 {width} 26"
			preserveAspectRatio="none"
			class="block h-6.5 w-full"
			aria-hidden="true"
		>
			<rect {width} height="26" class="fill-card" />
			<rect
				x={overviewX(shown.start)}
				width={overviewX(shown.end) - overviewX(shown.start)}
				height="26"
				class="fill-secondary"
			/>
			{#each view.aircraft as aircraft (aircraft.address)}
				{@const track = tracks.get(aircraft.address)}
				{#if track}
					<path
						d={runsPath(track.runs(limit), replay.clip, (point) => [
							overviewX(point.time_utc),
							overviewY(point.baro_altitude_ft ?? 0)
						])}
						class={ROLE_STROKE[aircraft.role]}
						stroke-width="1.2"
						fill="none"
						vector-effect="non-scaling-stroke"
					/>
				{/if}
			{/each}
			<line
				x1={overviewX(replay.now)}
				x2={overviewX(replay.now)}
				y1="0"
				y2="26"
				class="stroke-foreground"
				stroke-width="2"
				vector-effect="non-scaling-stroke"
			/>
		</svg>
	</div>

	<div class="flex flex-wrap items-center gap-1.5">
		<span class="text-[13px] text-muted-foreground">Jump to</span>
		{#each jumps as jump (jump.label)}
			<Button
				variant="outline"
				class="h-9 rounded-full px-2.5 text-[13px] font-normal"
				onclick={() => {
					replay.seek(jump.time);
				}}
			>
				{#if jump.kind === 'closest'}
					<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
						<rect
							x="2.5"
							y="2.5"
							width="7"
							height="7"
							transform="rotate(45 6 6)"
							class="fill-card stroke-foreground"
							stroke-width="1.6"
						/>
					</svg>
				{:else}
					<svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
						<path d="M5 9 0.5 0h9z" class="fill-advisory" />
					</svg>
				{/if}
				{jump.label}<span class="font-mono text-muted-foreground">{utcClock(jump.time)}</span>
			</Button>
		{/each}
	</div>

	<div class="flex flex-wrap gap-x-7 gap-y-2 border-t border-rule pt-2.5 text-[13px]">
		{#if threat !== undefined}
			<span>
				<span class="text-muted-foreground">Apart now</span>
				<span class="font-mono">{apartAt(view, tracks, replay.now, limit)}</span>
			</span>
		{/if}
		<span>
			<span class="text-muted-foreground">
				{own ? nameOf(own) : event.address}’s latest advisory
			</span>
			<span class="font-mono">{latest ?? 'none yet'}</span>
		</span>
	</div>
</section>
