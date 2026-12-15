<script lang="ts">
	import './layout.css';
	import SiteFooter from '#lib/components/site/SiteFooter.svelte';
	import SiteHeader from '#lib/components/site/SiteHeader.svelte';
	import { provideHeaderContent } from '#lib/components/site/header-content.svelte.js';
	import type { LayoutProps } from './$types';

	let { children }: LayoutProps = $props();

	const header = provideHeaderContent();
</script>

<div class="flex min-h-screen flex-col">
	<SiteHeader content={header.content} />
	<div class="flex-1">
		{@render children()}
	</div>
	<SiteFooter />
</div>
