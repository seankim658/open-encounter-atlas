<script lang="ts">
	let { code }: { code: string } = $props();
</script>

<!-- Long lines wrap rather than scroll, so the block needs no keyboard focus on a phone. -->
<pre
	class="mb-3.5 box-border max-w-[760px] rounded-md bg-foreground px-4 py-3.5 font-mono text-[13px] leading-[1.6] [overflow-wrap:anywhere] whitespace-pre-wrap text-background dark:bg-muted dark:text-foreground">{code}</pre>
