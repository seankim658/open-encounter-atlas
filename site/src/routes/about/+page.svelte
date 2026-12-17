<script lang="ts">
	import { resolve } from '$app/paths';
	import { PUBLIC_DATA_URL } from '$app/env/public';
	import Definition from '#lib/components/info/Definition.svelte';
	import Definitions from '#lib/components/info/Definitions.svelte';
	import InfoNote from '#lib/components/info/InfoNote.svelte';
	import InfoPage from '#lib/components/info/InfoPage.svelte';
	import InfoSection from '#lib/components/info/InfoSection.svelte';
	import type { PageSection } from '#lib/components/info/page-section.js';
	import { DATA_DICTIONARY_PATH } from '#lib/data/publish-index.js';
	import { dataFileUrl } from '#lib/data/source.js';
	import { ISSUES_URL, ODBL_URL, REPOSITORY_URL } from '#lib/site-links.js';

	const dictionary = dataFileUrl(new URL(PUBLIC_DATA_URL), DATA_DICTIONARY_PATH).href;

	const sections = {
		tcas: { id: 'tcas', title: 'Collision avoidance (TCAS)' },
		source: { id: 'source', title: 'Where the data comes from' },
		method: { id: 'method', title: 'How events are built' },
		replay: { id: 'replay', title: 'What a replay shows' },
		licences: { id: 'licences', title: 'Notice, credits and licences' },
		contact: { id: 'contact', title: 'Questions and corrections' }
	} satisfies Record<string, PageSection>;

	const principles = [
		{
			title: 'No verdicts',
			text: 'Nothing is called a near miss, an incident, a loss of separation or a crew error.'
		},
		{
			title: 'No rankings',
			text: 'Airlines, operators and airframes are never ranked. Counts follow traffic and receiver coverage.'
		},
		{ title: 'No names', text: 'Pilots and crew are never named.' },
		{
			title: 'No guessing',
			text: 'An advisory that names no threat keeps a blank threat. We do not pick the nearest aircraft for it.'
		}
	];
</script>

<svelte:head>
	<title>About · Open Encounter Atlas</title>
</svelte:head>

<InfoPage
	eyebrow="About"
	title="TCAS resolution advisories in US airspace, from open data"
	lede="Open Encounter Atlas turns a public archive of aircraft broadcasts into daily files of collision avoidance advisories and a site that replays them."
	sections={Object.values(sections)}
>
	<InfoSection section={sections.tcas}>
		<p>
			TCAS is the Traffic Alert and Collision Avoidance System that airliners (and many business jets)
			carry. It watches the transponders of nearby aircraft and predicts how close each one will
			come.
		</p>
		<p>
			TCAS first warns the crew with a traffic advisory when another aircraft starts to close in.
			This is a caution to look out for the traffic. Aircraft do not broadcast traffic advisories 
      (these are not in the data).
		</p>
		<p>
			A resolution advisory (RA) comes next if the risk grows. This is an instruction to the crew,
			such as Climb, Descend or Level Off. Two aircraft that both carry TCAS coordinate their
			instructions and the aircraft’s transponder reports each RA while it lasts. Ground receivers can
      pick up these reports (from which this site is built off of).
		</p>
		<p>
			An RA shows that the system reacted. It does not show that anything went wrong. The broadcasts
			cannot show what clearance each crew held. The site follows four rules as a result of this.
		</p>
		<ul class="m-0 grid max-w-[760px] list-none gap-3 p-0 sm:grid-cols-2">
			{#each principles as principle (principle.title)}
				<li class="rounded-md border border-border bg-card px-4 py-3.5">
					<p class="mb-1 font-semibold text-foreground">{principle.title}</p>
					<p class="m-0 text-sm leading-[1.55] text-ink-soft">{principle.text}</p>
				</li>
			{/each}
		</ul>
	</InfoSection>

	<InfoSection section={sections.source}>
		<p>
			Volunteers around the world run receivers that record what aircraft broadcast.
			<a href="https://adsb.lol" rel="external">adsb.lol</a> collects them and publishes a full archive
			for every day on GitHub. We read that archive and nothing else, so anyone can rebuild every file
			from the same source.
		</p>
		<p>
			For each date we take the largest complete archive from adsb.lol’s main collectors. If no
			usable archive exists, the date is marked <strong>no data</strong>, and it is never filled
			from another day. Archives that arrive late are picked up for 30 days.
		</p>
		<Definitions>
			<Definition term="Area">
				The contiguous 48 states and DC, with waters within 12 nm of their coasts. An event counts
				when its first message is inside.
			</Definition>
			<Definition term="Updated">
				Nightly, once the day’s archive arrives, usually early the next morning UTC.
			</Definition>
			<Definition term="Not included">
				Traffic advisories, which aircraft do not broadcast. Live traffic. Alaska, Hawaii and the
				territories, for now.
			</Definition>
		</Definitions>
	</InfoSection>

	<InfoSection section={sections.method}>
		<p>
			Every threshold below lives in one settings file in the repository, and every published row
			names the settings that built it. The <a href={dictionary} rel="external">data dictionary</a> describes
			each method in full.
		</p>
		<Definitions>
			<Definition term="Advisory event">
				One aircraft’s run of advisory messages. A gap of more than 60 s starts a new event. Events
				of only “Clear of Conflict”, or only on the ground, are left out.
			</Definition>
			<Definition term="Advisory text">
				Shown exactly as the aircraft broadcast it, in the order first seen.
			</Definition>
			<Definition term="Threat">
				The other aircraft’s address, as the advisory reported it. Blank when none was reported.
			</Definition>
			<Definition term="Encounter">
				Two events where at least one names the other aircraft, within 120 s of each other.
			</Definition>
			<Definition term="Closest approach">
				Both tracks interpolated at 1-second steps, giving horizontal, vertical and slant distance.
				Left blank when the track points around the closest moment are more than 30 s apart. The
				largest gap is published so you can apply a stricter limit.
			</Definition>
			<Definition term="At the edge of the data">
				When the closest moment is the first or last at which both tracks have a position, it is
				marked, since the aircraft may have come closer before or after.
			</Definition>
			<Definition term="Vertical rate">
				Barometric rate at the first message and 15 s later, from the nearest track point within 5
				s. Numbers only.
			</Definition>
			<Definition term="Provenance">
				Every row names its source archive, the SHA-256 of the settings file that built it, and the
				software version.
			</Definition>
		</Definitions>
	</InfoSection>

	<InfoSection section={sections.replay}>
		<p>
			Each event has a replay page that plays its tracks from 5 minutes before the first message to
			5 minutes after the last. When an advisory names no threat, nearby traffic within 5 nm and
			2,000 ft is shown too.
		</p>
		<Definitions>
			<Definition term="Map and chart">
				The tracks on a map, and each aircraft’s altitude against time, with every advisory marked
				when it was given.
			</Definition>
			<Definition term="Gaps">
				Where points are more than 30 s apart, or have no altitude, the line breaks rather than
				joining across missing data.
			</Definition>
			<Definition term="Aircraft details">
				Registration, type, year built, owner or operator and database flags, as adsb.lol’s aircraft
				database gives them.
			</Definition>
			<Definition term="Reported values">
				What each aircraft last reported, such as its squawk or selected altitude, with how long ago
				it was reported. Emergency squawks are named as codes the aircraft set, not as confirmed
				events.
			</Definition>
			<Definition term="3D view">
				Heights are stretched 3× so they show beside miles of track. The ground is drawn at sea
				level, so the drop below an aircraft is its reported altitude, not its height above the
				ground.
			</Definition>
		</Definitions>
	</InfoSection>

	<InfoSection section={sections.licences}>
		<InfoNote>
			<strong>Unofficial data.</strong> Open Encounter Atlas is not endorsed by adsb.lol or the FAA. It
			shows safety signals that aircraft broadcast, not incidents.
		</InfoNote>
		<Definitions>
			<Definition term="Data">
				<a href={ODBL_URL} rel="external">Open Database License 1.0</a>. Attribution: “adsb.lol
				contributors”. See
				<a href={resolve('/downloads')}>Downloads</a> for how to use it.
			</Definition>
			<Definition term="Map">
				© OpenStreetMap contributors, from a Protomaps build hosted by this project.
			</Definition>
			<Definition term="Date map">
				State lines from Natural Earth, which is public domain. Airport positions and hub sizes from
				the FAA.
			</Definition>
			<Definition term="Code">
				MIT licence. <a href={REPOSITORY_URL} rel="external">Source code on GitHub</a>
			</Definition>
			<Definition term="Privacy flags">
				Aircraft flagged for privacy (LADD or PIA) are shown like every other aircraft, as adsb.lol
				publishes them.
			</Definition>
			<Definition term="Your visit">
				No cookies. Visits are counted with Cloudflare Web Analytics, which sets no cookies.
			</Definition>
		</Definitions>
	</InfoSection>

	<InfoSection section={sections.contact}>
		<p>
			Spotted something wrong, or have a question about the data?
			<a href={ISSUES_URL} rel="external">Open an issue on GitHub</a>. Please don’t include anything
			personal about pilots or crew.
		</p>
	</InfoSection>
</InfoPage>
