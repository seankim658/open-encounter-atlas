// The context helpers live in a module of their own so TypeScript tooling
// outside Svelte files sees their types.
import { getContext, setContext } from 'svelte';
import type { ToggleVariants } from '#lib/components/ui/toggle/variants.js';

interface ToggleGroupContext extends ToggleVariants {
	spacing?: number;
	orientation?: 'horizontal' | 'vertical';
}

export function setToggleGroupCtx(props: ToggleGroupContext): void {
	setContext('toggleGroup', props);
}

export function getToggleGroupCtx(): ToggleGroupContext {
	return getContext<ToggleGroupContext>('toggleGroup');
}
