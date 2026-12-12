<script lang="ts">
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
</script>

<svelte:head>
	<title>{page.status === 404 ? 'Not found' : 'Cannot show this page'} · Open Encounter Atlas</title
	>
</svelte:head>

<main class="mx-auto box-border max-w-[1440px] px-4 py-10 sm:px-8">
	<h1 class="font-serif text-3xl font-semibold">
		{page.status === 404 ? 'Not found' : 'This page cannot be shown'}
	</h1>
	<p class="mt-3 max-w-[64ch] text-[17px] leading-relaxed text-[#2e3540]">
		{page.error?.message}
	</p>
	<p class="mt-4"><a href={resolve('/')}>Go to the latest date</a></p>
</main>
