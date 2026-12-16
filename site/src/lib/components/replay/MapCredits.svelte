<script lang="ts">
	import Info from '@lucide/svelte/icons/info';
	import type { Attachment } from 'svelte/attachments';

	let {
		credits,
		foldable,
		open = $bindable(true),
		cover
	}: {
		credits: readonly string[];
		/** Fold the credits into an info button, as a phone does once the map is used. */
		foldable: boolean;
		open?: boolean;
		/** Keeps the map's labels clear of the credits. */
		cover: Attachment<HTMLElement>;
	} = $props();

	const id = $props.id();
	const text = $derived(credits.join(' | '));
</script>

<!-- The credits read as a small label, matching the notes laid over the map. -->
<div
	{@attach cover}
	class={[
		'pointer-events-auto flex max-w-full items-center bg-card/90 text-[11px] leading-[1.4] text-foreground/75',
		foldable ? 'rounded-xl' : 'rounded-md'
	]}
>
	{#if foldable}
		<button
			type="button"
			class="grid size-6 shrink-0 place-items-center rounded-full text-foreground outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
			aria-label="Map credits"
			aria-expanded={open}
			aria-controls={id}
			onclick={() => {
				open = !open;
			}}
		>
			<Info class="size-4" />
		</button>
		<!-- The credits slide out from the button. They stay on one line while they move, so the
			label never changes height part way. -->
		<div
			class={[
				'grid motion-safe:transition-[grid-template-columns] motion-safe:duration-200 motion-safe:ease-out',
				open ? 'grid-cols-[1fr]' : 'grid-cols-[0fr]'
			]}
		>
			<p
				{id}
				class={[
					'm-0 min-w-0 overflow-hidden whitespace-nowrap motion-safe:transition-[visibility] motion-safe:duration-200',
					!open && 'invisible'
				]}
			>
				<span class="block py-0.5 pr-2.5">{text}</span>
			</p>
		</div>
	{:else}
		<p class="m-0 px-1.5 py-0.5">{text}</p>
	{/if}
</div>
