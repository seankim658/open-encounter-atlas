<script lang="ts">
	import Download from '@lucide/svelte/icons/download';
	import { Button } from '#lib/components/ui/button/index.js';
	import type { OkEntry } from '#lib/data/publish-index.js';
	import { dataFileUrl } from '#lib/data/source.js';

	let { entry, base, dictionaryPath }: { entry: OkEntry; base: URL; dictionaryPath: string } =
		$props();

	const LABELS: Record<string, string> = {
		events: 'Events',
		messages: 'Messages',
		clips: 'Clips',
		aircraft: 'Aircraft'
	};

	function label(kind: string, rows: number): string {
		const name = LABELS[kind] ?? kind;
		return rows === 0 ? `${name} (Parquet, 0 rows)` : `${name} (Parquet)`;
	}
</script>

<section aria-labelledby="day-files-heading" class="mt-8 border-t border-border pt-6">
	<h2 id="day-files-heading" class="mb-3 font-serif text-2xl font-semibold">Data for this day</h2>
	<dl class="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-[13px]">
		<dt class="text-muted-foreground">Source release</dt>
		<dd class="font-mono break-all">{entry.source_repository} · {entry.source_release}</dd>
		<dt class="text-muted-foreground">Pipeline</dt>
		<dd class="font-mono">{entry.pipeline_version}</dd>
	</dl>
	<div class="mt-4 flex flex-wrap gap-2">
		{#each entry.files as file (file.path)}
			<Button
				href={dataFileUrl(base, file.path).href}
				rel="external"
				variant="outline"
				class="h-11 px-3 text-sm"
			>
				<Download />{label(file.kind, file.rows)}
			</Button>
		{/each}
		<Button
			href={dataFileUrl(base, dictionaryPath).href}
			rel="external"
			variant="outline"
			class="h-11 px-3 text-sm"
		>
			Data dictionary
		</Button>
	</div>
</section>
