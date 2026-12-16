<script lang="ts">
	import Maximize2 from '@lucide/svelte/icons/maximize-2';
	import { MediaQuery } from 'svelte/reactivity';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { showInHeader } from '#lib/components/site/header-content.svelte.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import HourBand from '#lib/components/day/HourBand.svelte';
	import AdvisoryTable from '#lib/components/replay/AdvisoryTable.svelte';
	import AircraftNow from '#lib/components/replay/AircraftNow.svelte';
	import AircraftPanel from '#lib/components/replay/AircraftPanel.svelte';
	import AltitudeChart from '#lib/components/replay/AltitudeChart.svelte';
	import ClosestApproachCard from '#lib/components/replay/ClosestApproachCard.svelte';
	import EventHeading from '#lib/components/replay/EventHeading.svelte';
	import ReplayControls from '#lib/components/replay/ReplayControls.svelte';
	import ReplayFullScreen from '#lib/components/replay/ReplayFullScreen.svelte';
	import ReplayPhone from '#lib/components/replay/ReplayPhone.svelte';
	import { MAP_BUTTON } from '#lib/components/replay/map-button.js';
	import ReplayMap from '#lib/components/replay/ReplayMap.svelte';
	import SourceSection from '#lib/components/replay/SourceSection.svelte';
	import { longDate, shortDate } from '#lib/format.js';
	import { historiesByAddress, type ClipHistory } from '#lib/replay/aircraft-moment.js';
	import { recordsByAddress } from '#lib/replay/aircraft-record.js';
	import { headline } from '#lib/replay/event-view.js';
	import type { AircraftRow } from '#lib/data/published-columns.js';
	import { ReplayState } from '#lib/replay/replay-state.svelte.js';
	import { clipSpan, focusCentre, marksOf } from '#lib/replay/timeline.js';
	import { trackEdges } from '#lib/replay/track-edges.js';
	import { eventParams } from '#lib/routes/event-address.js';
	import { tracksByAddress, type Track } from '#lib/replay/track.js';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	// SvelteKit hands a page the next route's data and address a moment before it removes the
	// page, so the page holds on to its own until then.
	const ROUTE = '/[date=date]/[address=address]/[time=time]';
	type Own = { data: PageProps['data']; url: typeof page.url };
	let held: Own | undefined;
	const own = $derived.by((): Own => {
		if (held === undefined || page.route.id === ROUTE) held = { data, url: page.url };
		return held;
	});
	const replay = $derived(own.data.replay);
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
	// A phone always shows the map filling the screen. On a wider screen full screen is part of
	// the page address, so it can be linked to and going back closes it.
	const FULL_SCREEN_PARAM = 'map';
	const FULL_SCREEN_VALUE = 'full';
	const wide = new MediaQuery('min-width: 640px');
	const fullScreen = $derived(
		wide.current && own.url.searchParams.get(FULL_SCREEN_PARAM) === FULL_SCREEN_VALUE
	);
	showInHeader(() => (fullScreen && replay.status === 'ok' ? fullScreenHeader : undefined));

	function enterFullScreen(): void {
		const url = new URL(page.url.href);
		url.searchParams.set(FULL_SCREEN_PARAM, FULL_SCREEN_VALUE);
		// Only the query changes, which no load reads, so the replay is not loaded again.
		// eslint-disable-next-line svelte/no-navigation-without-resolve
		void goto(url, { reset: false, state: { fullScreenFromPage: true } });
	}

	function exitFullScreen(): void {
		if (page.state.fullScreenFromPage === true) {
			history.back();
			return;
		}
		const url = new URL(page.url.href);
		url.searchParams.delete(FULL_SCREEN_PARAM);
		// eslint-disable-next-line svelte/no-navigation-without-resolve
		void goto(url, { replace: true, reset: false });
	}

	const title = $derived(
		replay.status === 'ok' ? headline(replay.view) : 'Nothing to replay for this event'
	);
	// The event a link to a date without data names, which can still be told by its address.
	const asked = $derived(eventParams(own.data.eventKey));
	const askedTime = $derived(Date.parse(`${asked.date}T${asked.time}Z`));
</script>

<svelte:head>
	<title>{title} · Open Encounter Atlas</title>
</svelte:head>

{#snippet fullScreenHeader()}
	{#if replay.status === 'ok'}
		<nav aria-label="Where you are" class="flex min-w-0 items-center gap-2 text-sm">
			<span class="text-border" aria-hidden="true">/</span>
			<a href={resolve('/[date=date]', { date: own.data.date })} class="shrink-0">
				{shortDate(own.data.date)}
			</a>
			<span class="text-border" aria-hidden="true">/</span>
			<span class="truncate font-medium">{headline(replay.view)}</span>
		</nav>
	{/if}
{/snippet}

{#if !wide.current && replay.status === 'ok' && playback}
	<ReplayPhone
		replay={playback}
		view={replay.view}
		{tracks}
		{edges}
		config={replay.config}
		{records}
		{histories}
		entry={replay.entry}
		base={own.data.base}
		dictionaryPath={replay.dictionaryPath}
	/>
{:else if fullScreen && replay.status === 'ok' && playback}
	<ReplayFullScreen
		replay={playback}
		view={replay.view}
		{tracks}
		{edges}
		config={replay.config}
		{records}
		entry={replay.entry}
		base={own.data.base}
		dictionaryPath={replay.dictionaryPath}
		onexit={exitFullScreen}
	/>
{:else}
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
							dataBase={own.data.base}
						>
							{#snippet leading()}
								{#if wide.current}
									<Button variant="outline" class="{MAP_BUTTON} px-3" onclick={enterFullScreen}>
										<Maximize2 />Full screen
									</Button>
								{/if}
							{/snippet}
						</ReplayMap>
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
									playback.jump(time);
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
				base={own.data.base}
				dictionaryPath={replay.dictionaryPath}
			/>
		{:else}
			<div class="flex max-w-[1216px] flex-col gap-5">
				<div>
					<p class="mb-1.5 font-mono text-[13px] text-muted-foreground">
						{asked.address} · {asked.time} UTC · {longDate(asked.date)}
					</p>
					<h1 class="font-serif text-[28px] leading-tight font-semibold sm:text-[38px]">
						Nothing to replay for this event
					</h1>
				</div>
				<p class="max-w-[62ch] text-[17px] leading-relaxed text-prose">
					{#if replay.entry.source_status === 'missing'}
						adsb.lol has not published a usable archive for {longDate(asked.date)} yet, so there are no
						tracks, advisories or aircraft records to show. Late archives are picked up for up to 30 days,
						so this link may work later.
					{:else}
						adsb.lol’s archive for {longDate(asked.date)} could not be read, so there are no tracks, advisories
						or aircraft records to show.
					{/if}
				</p>
				<HourBand
					date={asked.date}
					events={null}
					moment={{ time: askedTime, label: `${asked.time.slice(0, 8)}, this event` }}
				/>
				<div class="flex flex-col gap-2.5 sm:flex-row">
					<Button href={resolve('/[date=date]', { date: asked.date })} size="lg" class="h-11 px-4">
						Open {shortDate(asked.date)}
					</Button>
					<Button href={resolve('/')} variant="outline" size="lg" class="h-11 px-4">
						Go to the latest date
					</Button>
				</div>
			</div>
		{/if}
	</main>
{/if}
