<script lang="ts">
	import type { Snippet } from 'svelte';
	import type { PageSection } from './page-section.js';

	let {
		eyebrow,
		title,
		lede,
		sections,
		children
	}: {
		eyebrow: string;
		title: string;
		lede: string;
		sections: readonly PageSection[];
		children: Snippet;
	} = $props();
</script>

<main class="mx-auto box-border w-full max-w-[1200px] px-4 pt-7 pb-10 sm:px-8 sm:pt-12 sm:pb-14">
	<p class="mb-2 text-xs font-semibold tracking-[0.08em] text-primary uppercase">{eyebrow}</p>
	<h1
		class="max-w-[20ch] font-serif text-[32px] leading-[1.12] font-semibold text-foreground sm:text-[46px]"
	>
		{title}
	</h1>
	<p class="mt-4 max-w-[60ch] text-[17px] leading-[1.55] text-prose sm:text-[19px]">{lede}</p>
	<div class="mt-8 flex items-start gap-12 sm:mt-12">
		<nav aria-label="On this page" class="sticky top-6 hidden w-[220px] shrink-0 lg:block">
			<h2 class="mb-2 text-xs font-semibold tracking-[0.06em] text-muted-foreground uppercase">
				On this page
			</h2>
			<ol class="m-0 list-none border-l-2 border-border py-0 pl-3">
				{#each sections as section (section.id)}
					<li>
						<a
							href="#{section.id}"
							class="flex min-h-9 items-center text-sm text-foreground no-underline hover:text-primary"
						>
							{section.title}
						</a>
					</li>
				{/each}
			</ol>
		</nav>
		<div class="flex min-w-0 flex-1 flex-col gap-10 sm:gap-12">
			{@render children()}
		</div>
	</div>
</main>
