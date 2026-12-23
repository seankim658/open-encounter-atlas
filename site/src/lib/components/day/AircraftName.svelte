<script lang="ts">
	import MilitaryTag from '#lib/components/day/MilitaryTag.svelte';

	let { callsign, military }: { callsign: string | null; military: boolean } = $props();
</script>

<span class="inline-flex items-center gap-1.5 whitespace-nowrap">
	{#if callsign === null}
		<span class="font-normal text-muted-foreground">No callsign</span>
	{:else}
		<span class="font-semibold">{callsign}</span>
	{/if}
	{#if military}
		<MilitaryTag />
	{/if}
</span>
