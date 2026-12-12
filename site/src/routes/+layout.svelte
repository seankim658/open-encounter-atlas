<script lang="ts">
	import './layout.css';
	import NoticeBar from '#lib/components/site/NoticeBar.svelte';
	import SiteFooter from '#lib/components/site/SiteFooter.svelte';
	import SiteHeader from '#lib/components/site/SiteHeader.svelte';
	import type { LayoutProps } from './$types';

	let { children }: LayoutProps = $props();
</script>

<div class="flex min-h-screen flex-col">
	<SiteHeader />
	<NoticeBar />
	<div class="flex-1">
		{@render children()}
	</div>
	<SiteFooter />
</div>
