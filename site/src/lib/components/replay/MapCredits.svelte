<script lang="ts">
	import Info from '@lucide/svelte/icons/info';
	import type { Attachment } from 'svelte/attachments';
	import type { CreditPart } from '#lib/map/credits.js';

	let {
		credits,
		foldable,
		open = $bindable(true),
		cover
	}: {
		credits: readonly (readonly CreditPart[])[];
		/** Fold the credits into an info button, as a phone does once the map is used. */
		foldable: boolean;
		open?: boolean;
		/** Keeps the map's labels clear of the credits. */
		cover: Attachment<HTMLElement>;
	} = $props();

	const id = $props.id();
	const SEPARATOR = ' | ';
</script>

<!-- A link opens a new tab, so following it leaves the replay where it was. -->
{#snippet text()}
	{#each credits as credit, index (index)}
		{#if index > 0}{SEPARATOR}{/if}
		{#each credit as part, at (at)}
			{#if part.href === undefined}
				{part.text}
			{:else}
				<a
					href={part.href}
					target="_blank"
					rel="external noopener noreferrer"
					class="underline decoration-foreground/30 underline-offset-2 hover:decoration-foreground"
				>
					{part.text}
				</a>
			{/if}
		{/each}
	{/each}
{/snippet}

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
				<span class="block py-0.5 pr-2.5">{@render text()}</span>
			</p>
		</div>
	{:else}
		<p class="m-0 px-1.5 py-0.5">{@render text()}</p>
	{/if}
</div>
