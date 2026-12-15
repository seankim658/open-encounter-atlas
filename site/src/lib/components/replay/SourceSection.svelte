<script lang="ts">
	import Download from '@lucide/svelte/icons/download';
	import { Button } from '#lib/components/ui/button/index.js';
	import type { DetectionConfig } from '#lib/data/detection-config.js';
	import { detectionConfigPath } from '#lib/data/detection-config.js';
	import { fileOfKind, type OkEntry } from '#lib/data/publish-index.js';
	import { dataFileUrl } from '#lib/data/source.js';
	import type { EventView } from '#lib/replay/event-view.js';

	let {
		view,
		entry,
		config,
		base,
		dictionaryPath
	}: {
		view: EventView;
		entry: OkEntry;
		config: DetectionConfig;
		base: URL;
		dictionaryPath: string;
	} = $props();

	const FILE_LABELS = {
		events: 'Events',
		messages: 'Messages',
		clips: 'Clips',
		aircraft: 'Aircraft'
	};

	const downloads = $derived(
		(['events', 'messages', 'clips', 'aircraft'] as const).map((kind) => ({
			kind,
			label: FILE_LABELS[kind],
			href: dataFileUrl(base, fileOfKind(entry, kind).path)
		}))
	);
	const configUrl = $derived(dataFileUrl(base, detectionConfigPath(entry.config_sha256)));
</script>

<section aria-labelledby="source-heading" class="mt-8 border-t border-border pt-6">
	<h2 id="source-heading" class="mb-3 font-serif text-2xl font-semibold">Source and method</h2>
	<div class="flex flex-wrap gap-x-12 gap-y-5 text-sm leading-relaxed">
		<p class="max-w-[60ch] flex-[1_1_320px]">
			Closest approach is interpolated between the two aircraft’s track points at
			{config.ra.cpa_step_seconds}-second steps. It is left blank when the points around it are more
			than {config.ra.cpa_max_gap_seconds} s apart. Vertical rates are barometric, taken from the track
			point nearest each moment.
		</p>
		<dl class="grid flex-[1_1_320px] grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-[13px]">
			<dt class="text-muted-foreground">Source release</dt>
			<dd class="font-mono break-all">{entry.source_repository} · {entry.source_release}</dd>
			<dt class="text-muted-foreground">Config SHA-256</dt>
			<dd class="font-mono break-all">
				<a href={configUrl.href} rel="external">{entry.config_sha256}</a>
			</dd>
			<dt class="text-muted-foreground">Pipeline</dt>
			<dd class="font-mono">{entry.pipeline_version}</dd>
			<dt class="text-muted-foreground">Event key</dt>
			<dd class="font-mono break-all">{view.event.event_key}</dd>
		</dl>
	</div>
	<div class="mt-4">
		<p id="source-files" class="mb-2 text-[13px] text-muted-foreground">
			This date’s files, in Parquet
		</p>
		<div class="flex flex-wrap items-center gap-2">
			{#each downloads as download (download.kind)}
				<Button
					href={download.href.href}
					rel="external"
					variant="outline"
					class="h-10 px-3 text-sm"
					aria-label="Download this date’s {download.label.toLowerCase()} file, Parquet"
				>
					<Download />{download.label}
				</Button>
			{/each}
			<a href={dataFileUrl(base, dictionaryPath).href} rel="external" class="ml-1 text-sm">
				Data dictionary
			</a>
		</div>
	</div>
</section>
