// SvelteKit loads this file with Node's own loader, so its imports name real .ts files.
import { defineEnvVars } from '@sveltejs/kit/env';
import { dataBaseUrl } from '#lib/data/source.ts';

export const variables = defineEnvVars({
	PUBLIC_DATA_URL: {
		description:
			'The data address the site reads published files from: the public bucket, or a local copy of staging.',
		public: true,
		// The site is built against one data address, so the value is fixed into the build.
		static: true,
		schema: (value) => dataBaseUrl(value).href
	},
	PUBLIC_BASEMAP_URL: {
		description:
			'Where the site reads the basemap from. Leave it empty to read basemap/ under PUBLIC_DATA_URL, as the live site does.',
		public: true,
		static: true,
		schema: (value) =>
			value === undefined || value.trim() === ''
				? undefined
				: dataBaseUrl(value, 'PUBLIC_BASEMAP_URL').href
	}
});
