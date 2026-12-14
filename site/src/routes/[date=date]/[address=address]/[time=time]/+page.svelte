<script lang="ts">
	import AdvisoryTable from '#lib/components/replay/AdvisoryTable.svelte';
	import AircraftNow from '#lib/components/replay/AircraftNow.svelte';
	import AircraftPanel from '#lib/components/replay/AircraftPanel.svelte';
	import AltitudeChart from '#lib/components/replay/AltitudeChart.svelte';
	import ClosestApproachCard from '#lib/components/replay/ClosestApproachCard.svelte';
	import EventHeading from '#lib/components/replay/EventHeading.svelte';
	import ReplayControls from '#lib/components/replay/ReplayControls.svelte';
	import ReplayMap from '#lib/components/replay/ReplayMap.svelte';
	import SourceSection from '#lib/components/replay/SourceSection.svelte';
	import { longDate } from '#lib/format.js';
	import { historiesByAddress, type ClipHistory } from '#lib/replay/aircraft-moment.js';
	import { recordsByAddress } from '#lib/replay/aircraft-record.js';
	import { headline } from '#lib/replay/event-view.js';
	import type { AircraftRow } from '#lib/data/published-columns.js';
	import { ReplayState } from '#lib/replay/replay-state.svelte.js';
	import { clipSpan, focusCentre, marksOf } from '#lib/replay/timeline.js';
	import { trackEdges } from '#lib/replay/track-edges.js';
	import { tracksByAddress, type Track } from '#lib/replay/track.js';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const replay = $derived(data.replay);
	const tracks = $derived(
		replay.status === 'ok' ? tracksByAddress(replay.clips) : new Map<string, Track>()
	);
	const histories = $derived(
		replay.status === 'ok' ? historiesByAddress(replay.clips) : new Map<string, ClipHistory>()
	);
	// Where a track's data begins or ends inside the clip, more than the gap limit from its edges.
	const edges = $derived.by(() => {
		if (replay.status !== 'ok') return [];
		const clip = clipSpan(replay.clips);
		return clip === null
			? []
			: trackEdges(tracks, clip, replay.config.ra.cpa_max_gap_seconds * 1000);
	});
	const records = $derived(
		replay.status === 'ok' ? recordsByAddress(replay.aircraft) : new Map<string, AircraftRow>()
	);
	// A new event, as after following a link to its partner, gets a replay of its own.
	const playback = $derived.by(() => {
		if (replay.status !== 'ok') return undefined;
		const clip = clipSpan(replay.clips);
		if (clip === null) return undefined;
		const { view } = replay;
		return new ReplayState(clip, marksOf(view), {
			start: view.event.start_utc,
			centre: focusCentre(view)
		});
	});
	$effect(() => {
		const current = playback;
		return () => current?.destroy();
	});
	const title = $derived(
		replay.status === 'ok' ? headline(replay.view) : `No data for ${longDate(data.date)}`
	);
</script>

<svelte:head>
	<title>{title} · Open Encounter Atlas</title>
</svelte:head>

<main class="mx-auto box-border max-w-[1440px] px-4 pt-6 pb-10 sm:px-8">
	{#if replay.status === 'ok'}
		<EventHeading view={replay.view} />
		<div class="flex flex-wrap items-start gap-6">
			<div class="flex min-w-0 flex-[999_1_640px] flex-col gap-4">
				{#if playback}
					<ReplayMap
						replay={playback}
						view={replay.view}
						{tracks}
						{edges}
						config={replay.config}
						dataBase={data.base}
					/>
					<ReplayControls replay={playback} view={replay.view} {tracks} config={replay.config} />
					<AltitudeChart
						replay={playback}
						view={replay.view}
						{tracks}
						{edges}
						config={replay.config}
					/>
					<AircraftNow replay={playback} view={replay.view} {histories} />
				{:else}
					<p class="rounded-lg border border-border bg-card p-5 text-[15px] text-ink-soft">
						No track points were clipped for this event, so it cannot be replayed.
					</p>
				{/if}
			</div>
			<aside class="flex max-w-[420px] min-w-0 flex-[1_1_360px] flex-col gap-4">
				<ClosestApproachCard view={replay.view} config={replay.config} />
				<AdvisoryTable
					view={replay.view}
					onjump={playback
						? (time: number) => {
								playback.seek(time);
							}
						: undefined}
				/>
				<AircraftPanel view={replay.view} config={replay.config} {records} {edges} />
			</aside>
		</div>
		<SourceSection
			view={replay.view}
			entry={replay.entry}
			config={replay.config}
			base={data.base}
			dictionaryPath={replay.dictionaryPath}
		/>
	{:else}
		<h1 class="font-serif text-3xl font-semibold">No data for {longDate(data.date)}</h1>
		<p class="mt-3 max-w-[64ch] text-[17px] leading-relaxed text-[#2e3540]">
			{#if replay.entry.source_status === 'missing'}
				adsb.lol published no usable archive for this date, so there is no data for it. That is not
				the same as a day without advisories.
			{:else}
				The archive release for this date could not be used, so there is no data for it. That is not
				the same as a day without advisories.
			{/if}
		</p>
	{/if}
</main>
