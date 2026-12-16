import { describe, expect, it } from 'vitest';
import { releaseUrl, repositoryUrl, UpstreamLinkError } from './upstream';

const REPOSITORY = 'adsblol/globe_history_2026';

describe('repositoryUrl', () => {
	it('links a repository on GitHub', () => {
		expect(repositoryUrl(REPOSITORY).href).toBe('https://github.com/adsblol/globe_history_2026');
	});

	it('refuses a repository that is not owner/name', () => {
		expect(() => repositoryUrl('https://evil.example/x')).toThrow(UpstreamLinkError);
		expect(() => repositoryUrl('adsblol')).toThrow(/must be owner\/name, got adsblol/);
	});
});

describe('releaseUrl', () => {
	it('links a release by its tag', () => {
		expect(releaseUrl(REPOSITORY, 'v2026.11.29-planes-readsb-prod-0').href).toBe(
			'https://github.com/adsblol/globe_history_2026/releases/tag/v2026.11.29-planes-readsb-prod-0'
		);
	});

	it('keeps a tag inside the release path', () => {
		expect(releaseUrl(REPOSITORY, '../x?y').pathname).toBe(
			'/adsblol/globe_history_2026/releases/tag/..%2Fx%3Fy'
		);
	});
});
