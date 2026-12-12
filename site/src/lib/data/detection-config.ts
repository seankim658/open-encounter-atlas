/**
 * The detection config a date's rows were built with, as published.
 *
 * Every published row names its config by SHA-256, and the config itself is
 * published under that digest. The site reads the settings its pages show or
 * draw by, such as the gap a replay breaks its lines at, from there rather
 * than holding its own copies. Only those settings are checked, so the
 * pipeline can add settings without breaking the site.
 */

import { parse as parseToml } from 'smol-toml';
import * as v from 'valibot';
import { PublishedDataError } from './errors';
import { fetchWithSha256, type Fetcher } from './fetch-file';
import { dataFileUrl } from './source';

const SHA256 = /^[0-9a-f]{64}$/;

const Seconds = v.pipe(
	v.number('must be a number'),
	v.finite('must be a finite number'),
	v.gtValue(0, 'must be more than 0')
);

const Positive = v.pipe(
	v.number('must be a number'),
	v.finite('must be a finite number'),
	v.gtValue(0, 'must be more than 0')
);

const DetectionConfigSchema = v.object({
	advisory: v.object(
		{
			nearby_nm: Positive,
			nearby_ft: Positive
		},
		'must be a table'
	),
	ra: v.object(
		{
			cpa_step_seconds: Seconds,
			cpa_max_gap_seconds: Seconds,
			rate_offset_seconds: Seconds
		},
		'must be a table'
	)
});

export type DetectionConfig = v.InferOutput<typeof DetectionConfigSchema>;

/** Return the published path of the config whose SHA-256 is SHA256. */
export function detectionConfigPath(sha256: string): string {
	if (!SHA256.test(sha256)) {
		throw new PublishedDataError(
			`a config is named by 64 lowercase hex digits, got ${JSON.stringify(sha256)}`
		);
	}
	return `config/${sha256}.toml`;
}

/** Check BYTES, the TOML of the config at PATH, and return the settings the site reads. */
export function parseDetectionConfig(bytes: ArrayBuffer, path: string): DetectionConfig {
	let document: unknown;
	try {
		document = parseToml(new TextDecoder('utf-8', { fatal: true }).decode(bytes));
	} catch (error) {
		throw new PublishedDataError(`${path} must be a TOML document, but it does not parse`, {
			cause: error
		});
	}
	const result = v.safeParse(DetectionConfigSchema, document);
	if (!result.success) {
		const problems = result.issues.map((issue) => describeIssue(issue)).join('; ');
		throw new PublishedDataError(`${path} is not a usable detection config: ${problems}`);
	}
	return result.output;
}

/** Fetch the config whose SHA-256 is SHA256 from the data address BASE. */
export async function fetchDetectionConfig(
	fetcher: Fetcher,
	base: URL,
	sha256: string,
	init?: RequestInit
): Promise<DetectionConfig> {
	const path = detectionConfigPath(sha256);
	const bytes = await fetchWithSha256(fetcher, dataFileUrl(base, path), sha256, init);
	return parseDetectionConfig(bytes, path);
}

function describeIssue(issue: v.BaseIssue<unknown>): string {
	const where = settingName(v.getDotPath(issue));
	if (issue.input === undefined) {
		return `${where} is missing`;
	}
	return `${where} ${issue.message}, got ${JSON.stringify(issue.input)}`;
}

// Name a setting as the data dictionary does, such as [ra] cpa_max_gap_seconds.
function settingName(path: string | null): string {
	const [section, ...rest] = (path ?? '').split('.');
	if (section === undefined || section === '') {
		return 'the config';
	}
	return rest.length > 0 ? `[${section}] ${rest.join('.')}` : `[${section}]`;
}
