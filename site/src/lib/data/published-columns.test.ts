/**
 * The site's column declarations must match the published data dictionary,
 * so a column change that would break other readers breaks the site's tests
 * first. The dictionary read here is the copy publish stages beside the
 * fixture files.
 */

import { describe, expect, it } from 'vitest';
import { readFixture } from '#lib/testing/fixtures.js';
import type { ColumnSpecs } from './parquet-rows';
import {
	AIRCRAFT_COLUMNS,
	CLIP_COLUMNS,
	EVENT_COLUMNS,
	MESSAGE_COLUMNS
} from './published-columns';

async function dictionary(): Promise<string> {
	return new TextDecoder().decode(await readFixture('data-dictionary.md'));
}

/**
 * Return each column's name and type from the one column table in the
 * dictionary section about the file at PATH.
 */
function documentedColumns(text: string, path: string): [string, string][] {
	const sections = text.split(/^## /m);
	const section = sections.find((part) => part.split('\n', 1)[0]?.includes(`\`${path}\``));
	if (section === undefined) {
		throw new Error(`the dictionary has no section about ${path}`);
	}
	const rows = section.split('\n').filter((line) => line.startsWith('| `'));
	return rows.map((line) => {
		const [name = '', type = ''] = line
			.split('|')
			.slice(1, 3)
			.map((cell) => cell.trim());
		return [name.replaceAll('`', ''), type];
	});
}

function declaredColumns(columns: ColumnSpecs): [string, string][] {
	return Object.entries(columns).map(([name, spec]) => [name, spec.type]);
}

describe('published column declarations', () => {
	it('name and type every event column as the dictionary does, in its order', async () => {
		const documented = documentedColumns(await dictionary(), 'ra/events/{date}.parquet');

		expect(declaredColumns(EVENT_COLUMNS)).toEqual(documented);
	});

	it('name and type every message column as the dictionary does, in its order', async () => {
		const documented = documentedColumns(await dictionary(), 'ra/messages/{date}.parquet');

		expect(declaredColumns(MESSAGE_COLUMNS)).toEqual(documented);
	});

	it('name and type every clip column as the dictionary does, in its order', async () => {
		const documented = documentedColumns(await dictionary(), 'ra/clips/{date}.parquet');

		expect(declaredColumns(CLIP_COLUMNS)).toEqual(documented);
	});

	it('name and type every aircraft column as the dictionary does, in its order', async () => {
		const documented = documentedColumns(await dictionary(), 'ra/aircraft/{date}.parquet');

		expect(declaredColumns(AIRCRAFT_COLUMNS)).toEqual(documented);
	});
});
