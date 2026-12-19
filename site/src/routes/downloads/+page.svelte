<script lang="ts">
	import { PUBLIC_DATA_URL } from '$app/env/public';
	import CodeBlock from '#lib/components/info/CodeBlock.svelte';
	import Definition from '#lib/components/info/Definition.svelte';
	import Definitions from '#lib/components/info/Definitions.svelte';
	import InfoNote from '#lib/components/info/InfoNote.svelte';
	import InfoPage from '#lib/components/info/InfoPage.svelte';
	import InfoSection from '#lib/components/info/InfoSection.svelte';
	import type { PageSection } from '#lib/components/info/page-section.js';
	import { DATA_DICTIONARY_PATH, INDEX_PATH } from '#lib/data/publish-index.js';
	import { dataFileUrl } from '#lib/data/source.js';
	import { ISSUES_URL, ODBL_URL } from '#lib/site-links.js';

	const base = new URL(PUBLIC_DATA_URL);
	const at = (path: string): string => dataFileUrl(base, path).href;

	const sections = {
		files: { id: 'files', title: 'The files' },
		duckdb: { id: 'duckdb', title: 'Reading them with DuckDB' },
		index: { id: 'index', title: 'Finding dates' },
		changes: { id: 'changes', title: 'How the files change' },
		credit: { id: 'credit', title: 'Credit and licence' }
	} satisfies Record<string, PageSection>;

	const files = [
		{ path: 'ra/events/{date}.parquet', holds: 'One row per advisory event' },
		{ path: 'ra/messages/{date}.parquet', holds: 'One row per advisory message of each event' },
		{
			path: 'ra/clips/{date}.parquet',
			holds: 'One row per track point of each aircraft around each event'
		},
		{
			path: 'ra/aircraft/{date}.parquet',
			holds: 'One row per aircraft in the clips, with its database record'
		},
		{ path: INDEX_PATH, holds: 'Every date, its status and its files', link: true },
		{ path: DATA_DICTIONARY_PATH, holds: 'Every file, column, method and unit', link: true },
		{
			path: 'config/{sha256}.toml',
			holds: 'The settings a row was built with, named by their SHA-256'
		}
	];

	const oneDate = `SELECT callsign, advisories, cpa_horizontal_nm, cpa_vertical_ft
FROM '${at('ra/events/2026-11-29.parquet')}'
ORDER BY start_utc;`;

	const oneEvent = `SELECT address, time_utc, lat, lon, baro_altitude_ft
FROM '${at('ra/clips/2026-11-29.parquet')}'
WHERE event_key = '2026-11-29:a71aa5:01:58:34.2'
ORDER BY address, time_utc;`;

	const severalDates = `SELECT * FROM read_parquet([
  '${at('ra/events/2026-12-01.parquet')}',
  '${at('ra/events/2026-12-02.parquet')}'
]);`;

	const okDates = `curl -s ${at(INDEX_PATH)} \\
  | jq -r '.entries[] | select(.source_status == "ok") | .date'`;
</script>

<svelte:head>
	<title>Downloads · Open Encounter Atlas</title>
</svelte:head>

<InfoPage
	eyebrow="Downloads"
	title="The data files and how to read them"
	lede="Each date has its own Parquet files. Read them in place with DuckDB or another Parquet reader, or download them first. This site reads the same files."
	sections={Object.values(sections)}
>
	<InfoSection section={sections.files}>
		<p>
			Each date has four Parquet files. They join on <code class="font-mono">event_key</code> and on
			aircraft <code class="font-mono">address</code>. Dates are UTC dates such as
			<code class="font-mono">2026-11-29</code>.
		</p>
		<div class="mb-3.5 max-w-[760px] overflow-x-auto">
			<table class="w-full border-collapse">
				<caption
					class="pb-2 text-left text-xs font-semibold tracking-[0.06em] text-muted-foreground uppercase"
				>
					Under {base.href}
				</caption>
				<thead class="sr-only">
					<tr><th scope="col">Path</th><th scope="col">What it holds</th></tr>
				</thead>
				<tbody>
					{#each files as file (file.path)}
						<tr class="border-t border-rule max-sm:flex max-sm:flex-col max-sm:py-2.5">
							<td
								class="py-2.5 pr-4 font-mono text-[13px] break-all max-sm:py-0 sm:whitespace-nowrap"
							>
								{#if file.link}
									<a href={at(file.path)} rel="external">{file.path}</a>
								{:else}
									{file.path}
								{/if}
							</td>
							<td class="py-2.5 text-sm text-prose max-sm:pt-0.5 max-sm:pb-0">{file.holds}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
		<p>Each date’s page on this site links its own files, with their sizes and row counts.</p>
	</InfoSection>

	<InfoSection section={sections.duckdb}>
		<p>
			<a href="https://duckdb.org" rel="external">DuckDB</a> reads a file over HTTPS from its address.
			This lists one date’s events:
		</p>
		<CodeBlock code={oneDate} />
		<p>
			Clip files are sorted by event. A query for one event fetches only the part of the file that
			holds it:
		</p>
		<CodeBlock code={oneEvent} />
		<p>To read several dates at once, list their files:</p>
		<CodeBlock code={severalDates} />
	</InfoSection>

	<InfoSection section={sections.index}>
		<p>
			<code class="font-mono">{INDEX_PATH}</code> lists every date with its status and files. A date
			marked <code class="font-mono">missing</code> or <code class="font-mono">failed</code> has no files.
			adsb.lol had no usable archive for it. It is a gap in the record, not a day with no advisories.
		</p>
		<p>This lists the dates that have files:</p>
		<CodeBlock code={okDates} />
		<p>The index gives each file’s size and SHA-256 for checking a copy you keep.</p>
	</InfoSection>

	<InfoSection section={sections.changes}>
		<Definitions>
			<Definition term="New dates">
				Added each night, usually early the next morning UTC.
			</Definition>
			<Definition term="Rebuilt dates">
				A date is rebuilt when adsb.lol replaces its archive or a method changes. Its event keys
				come from the source data and stay the same. The index shows each file’s new SHA-256.
			</Definition>
			<Definition term="Caching">
				The index and daily files are cached for 5 minutes. Settings files never change.
			</Definition>
			<Definition term="Coming later">
				Close approaches between all aircraft, not only those with an advisory, once their rules
				have been checked against replays.
			</Definition>
		</Definitions>
	</InfoSection>

	<InfoSection section={sections.credit}>
		<p>
			The data is released under the <a href={ODBL_URL} rel="external">
				Open Database License 1.0
			</a>. Wherever you use it, credit adsb.lol contributors and carry the notice:
		</p>
		<InfoNote>
			Data: adsb.lol contributors, under the Open Database License 1.0. Unofficial, not endorsed by
			adsb.lol or the FAA. Shows signals, not incidents.
		</InfoNote>
		<p>
			The licence has more terms for sharing a database built from these files. Read it before you
			share one.
		</p>
		<p>
			Spotted something wrong, or have a question about the files?
			<a href={ISSUES_URL} rel="external">Open an issue on GitHub</a>.
		</p>
	</InfoSection>
</InfoPage>
