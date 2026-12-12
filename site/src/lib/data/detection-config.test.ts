import { describe, expect, it } from 'vitest';
import { FIXTURE_BASE, fixtureFetcher, readFixture } from '#lib/testing/fixtures.js';
import {
	detectionConfigPath,
	fetchDetectionConfig,
	parseDetectionConfig
} from './detection-config';
import { FileChangedError, PublishedDataError } from './errors';

const FIXTURE_SHA256 = '0c825f04d98f6fd15a5e7ddebe877b9ab393ffa6ac979a6eb89053824a0033e6';
const FIXTURE_PATH = `config/${FIXTURE_SHA256}.toml`;

const ADVISORY = '[advisory]\nnearby_nm = 5\nnearby_ft = 2000\n';

function toml(text: string): ArrayBuffer {
	return new TextEncoder().encode(text).buffer;
}

function raToml(settings: string): ArrayBuffer {
	return toml(`${ADVISORY}[ra]\ncpa_step_seconds = 1\n${settings}`);
}

describe('fetchDetectionConfig', () => {
	it('reads the settings of the config the fixture rows name', async () => {
		const config = await fetchDetectionConfig(fixtureFetcher(), FIXTURE_BASE, FIXTURE_SHA256);

		expect(config).toEqual({
			advisory: { nearby_nm: 5, nearby_ft: 2000 },
			ra: { cpa_step_seconds: 1, cpa_max_gap_seconds: 30, rate_offset_seconds: 15 }
		});
	});

	it('refuses a config whose bytes differ from its name', async () => {
		const edited = await readFixture(FIXTURE_PATH);
		edited[0] = (edited[0] ?? 0) ^ 0xff;
		const fetcher = fixtureFetcher({ [FIXTURE_PATH]: edited });

		await expect(fetchDetectionConfig(fetcher, FIXTURE_BASE, FIXTURE_SHA256)).rejects.toThrow(
			FileChangedError
		);
	});
});

describe('detectionConfigPath', () => {
	it('places a config under its digest', () => {
		expect(detectionConfigPath(FIXTURE_SHA256)).toBe(FIXTURE_PATH);
	});

	it('refuses a name that is not a digest', () => {
		expect(() => detectionConfigPath('../index')).toThrow(
			'a config is named by 64 lowercase hex digits, got "../index"'
		);
	});
});

describe('parseDetectionConfig', () => {
	it('ignores settings the site does not read', () => {
		const config = parseDetectionConfig(
			raToml('cpa_max_gap_seconds = 12.5\nrate_offset_seconds = 10\nadded_later = 1\n'),
			'c.toml'
		);

		expect(config.ra).toEqual({
			cpa_step_seconds: 1,
			cpa_max_gap_seconds: 12.5,
			rate_offset_seconds: 10
		});
	});

	it('names a missing setting as the dictionary does', () => {
		expect(() => parseDetectionConfig(raToml('rate_offset_seconds = 15\n'), 'c.toml')).toThrow(
			'c.toml is not a usable detection config: [ra] cpa_max_gap_seconds is missing'
		);
	});

	it('names a missing section', () => {
		expect(() => parseDetectionConfig(toml(ADVISORY), 'c.toml')).toThrow('[ra] is missing');
	});

	it('refuses a gap limit of zero', () => {
		expect(() =>
			parseDetectionConfig(raToml('cpa_max_gap_seconds = 0\nrate_offset_seconds = 15\n'), 'c.toml')
		).toThrow('[ra] cpa_max_gap_seconds must be more than 0, got 0');
	});

	it('refuses a setting that is not a number', () => {
		expect(() =>
			parseDetectionConfig(
				raToml('cpa_max_gap_seconds = "30"\nrate_offset_seconds = 15\n'),
				'c.toml'
			)
		).toThrow('[ra] cpa_max_gap_seconds must be a number, got "30"');
	});

	it('refuses text that is not TOML', () => {
		expect(() => parseDetectionConfig(toml('[ra'), 'c.toml')).toThrow(
			'c.toml must be a TOML document, but it does not parse'
		);
	});

	it('refuses bytes that are not UTF-8', () => {
		const bytes = new Uint8Array([0xff, 0xfe]).buffer;

		expect(() => parseDetectionConfig(bytes, 'c.toml')).toThrow(PublishedDataError);
	});
});
