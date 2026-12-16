<script lang="ts">
	import Download from '@lucide/svelte/icons/download';
	import ExternalLink from '@lucide/svelte/icons/arrow-up-right';
	import type { DateEntry } from '#lib/data/publish-index.js';
	import { dataFileUrl } from '#lib/data/source.js';
	import { releaseUrl, repositoryUrl } from '#lib/data/upstream.js';

	let { entry, base, dictionaryPath }: { entry: DateEntry; base: URL; dictionaryPath: string } =
		$props();

	const LABELS: Record<string, string> = {
		events: 'Events',
		messages: 'Messages',
		clips: 'Clips',
		aircraft: 'Aircraft'
	};

	const STATUS: Record<string, string> = {
		missing: 'missing: no usable release yet',
		failed: 'failed: release could not be used'
	};

	// One row per file on a wide screen, two to a row on a phone.
	const fileLink =
		'flex h-11 items-center gap-2.5 rounded-md border border-border bg-card px-3.5 text-sm text-foreground no-underline hover:bg-muted max-sm:justify-center max-sm:px-3';
</script>

<section
	aria-labelledby="day-files-heading"
	class="flex h-full flex-col gap-3 rounded-lg border border-border bg-card px-5 py-5 sm:px-6"
>
	<h2
		id="day-files-heading"
		class="text-xs font-semibold tracking-[0.08em] text-muted-foreground uppercase"
	>
		Data for this date
	</h2>
	{#if entry.source_status === 'ok'}
		<dl class="flex flex-col gap-2 text-[13px]">
			<div class="flex flex-col gap-0.5">
				<dt class="text-xs text-muted-foreground">Source repository</dt>
				<dd>
					<a
						href={repositoryUrl(entry.source_repository).href}
						target="_blank"
						rel="external noopener noreferrer"
						class="font-mono break-all"
					>
						{entry.source_repository}<ExternalLink
							class="ml-0.5 inline size-3 align-baseline"
							aria-hidden="true"
						/>
					</a>
				</dd>
			</div>
			<div class="flex flex-col gap-0.5">
				<dt class="text-xs text-muted-foreground">Source release</dt>
				<dd>
					<a
						href={releaseUrl(entry.source_repository, entry.source_release).href}
						target="_blank"
						rel="external noopener noreferrer"
						class="font-mono break-all"
					>
						{entry.source_release}<ExternalLink
							class="ml-0.5 inline size-3 align-baseline"
							aria-hidden="true"
						/>
					</a>
				</dd>
			</div>
		</dl>
		<ul class="mt-1 grid grid-cols-2 gap-2 sm:grid-cols-1" aria-label="Downloads">
			{#each entry.files as file (file.path)}
				<li>
					<a
						href={dataFileUrl(base, file.path).href}
						target="_blank"
						rel="external noopener noreferrer"
						class={fileLink}
					>
						<Download class="size-4 flex-none" aria-hidden="true" />
						<span class="sm:flex-1">{LABELS[file.kind] ?? file.kind}</span>
						<span class="text-xs text-muted-foreground max-sm:sr-only">Parquet</span>
					</a>
				</li>
			{/each}
			<li class="max-sm:hidden">
				<a
					href={dataFileUrl(base, dictionaryPath).href}
					target="_blank"
					rel="external noopener noreferrer"
					class={fileLink}
				>
					<Download class="size-4 flex-none" aria-hidden="true" />
					<span class="flex-1">Data dictionary</span>
					<span class="text-xs text-muted-foreground">Markdown</span>
				</a>
			</li>
		</ul>
		<p class="text-[13px] text-muted-foreground sm:hidden">
			All Parquet. <a
				href={dataFileUrl(base, dictionaryPath).href}
				target="_blank"
				rel="external noopener noreferrer"
			>
				Data dictionary
			</a>
		</p>
	{:else}
		<dl class="flex flex-col gap-0.5 text-[13px]">
			<dt class="text-xs text-muted-foreground">Source status</dt>
			<dd class="font-mono">{STATUS[entry.source_status] ?? entry.source_status}</dd>
		</dl>
		<p class="text-sm text-muted-foreground">No files were published for this date.</p>
	{/if}
</section>
