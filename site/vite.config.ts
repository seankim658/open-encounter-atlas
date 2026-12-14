import tailwindcss from '@tailwindcss/vite';
import { loadEnv } from 'vite';
import { defineConfig } from 'vitest/config';
import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { localData, localDataSettings } from './src/lib/dev/local-data.ts';

export default defineConfig(({ mode }) => ({
	plugins: [
		// Tests serve the fixtures from addresses of their own, so they never serve a local copy of
		// staging, which would clash with a dev server serving it on the same port.
		localData(
			mode === 'test'
				? undefined
				: localDataSettings(loadEnv(mode, import.meta.dirname, 'ATLAS_'), import.meta.dirname)
		),
		tailwindcss(),
		sveltekit({
			compilerOptions: {
				// Force runes mode for the project, except for libraries. Can be removed in svelte 6.
				runes: ({ filename }) =>
					filename.split(/[/\\]/).includes('node_modules') ? undefined : true
			},
			adapter: adapter({ fallback: 'index.html' }),
			// Tests build with their own settings, such as a placeholder data address, so they write
			// to a folder of their own and never disturb a dev server running beside them.
			outDir: mode === 'test' ? '.svelte-kit-test' : '.svelte-kit'
		})
	],
	test: {
		expect: { requireAssertions: true },
		projects: [
			{
				extends: './vite.config.ts',
				test: {
					name: 'server',
					environment: 'node',
					include: ['src/**/*.{test,spec}.{js,ts}'],
					exclude: ['src/**/*.svelte.{test,spec}.{js,ts}']
				}
			}
		]
	}
}));
