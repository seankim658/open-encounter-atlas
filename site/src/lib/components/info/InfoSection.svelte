<script lang="ts">
	import type { Snippet } from 'svelte';
	import type { PageSection } from './page-section.js';

	let { section, children }: { section: PageSection; children: Snippet } = $props();
</script>

<!-- Paragraphs share one reading measure, so each page writes plain <p> elements. -->
<section
	aria-labelledby={section.id}
	class="[&>p]:mb-3.5 [&>p]:max-w-[68ch] [&>p]:text-[15px] [&>p]:leading-[1.65] [&>p]:text-prose sm:[&>p]:text-base"
>
	<h2
		id={section.id}
		tabindex="-1"
		class="mb-3.5 scroll-mt-6 font-serif text-2xl leading-tight font-semibold text-foreground outline-none sm:text-[28px]"
	>
		{section.title}
	</h2>
	{@render children()}
</section>
