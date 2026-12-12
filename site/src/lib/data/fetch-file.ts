/**
 * Fetch published files, checking each against what the index lists for it.
 *
 * Fetching is passed in as a function, so the pages use the browser's fetch
 * and the tests serve the repository's fixtures.
 */

import { FileChangedError, PublishedDataError } from './errors';

export type Fetcher = (input: URL, init?: RequestInit) => Promise<Response>;

/** The size and SHA-256 a file must have, as the index lists them. */
export interface ExpectedBytes {
	bytes: number;
	sha256: string;
}

/** Fetch URL and parse its body as JSON. */
export async function fetchJson(fetcher: Fetcher, url: URL, init?: RequestInit): Promise<unknown> {
	const response = await fetchOk(fetcher, url, init);
	try {
		return (await response.json()) as unknown;
	} catch (error) {
		throw new PublishedDataError(`${url.href} must hold JSON, but it does not parse`, {
			cause: error
		});
	}
}

/** Fetch URL whole, failing unless its bytes have EXPECTED's size and SHA-256. */
export async function fetchVerified(
	fetcher: Fetcher,
	url: URL,
	expected: ExpectedBytes,
	init?: RequestInit
): Promise<ArrayBuffer> {
	const response = await fetchOk(fetcher, url, init);
	const body = await response.arrayBuffer();
	if (body.byteLength !== expected.bytes) {
		throw new FileChangedError(
			`${url.href} must be ${String(expected.bytes)} bytes, as the index lists it, but is ${String(body.byteLength)}`
		);
	}
	await checkSha256(url, body, expected.sha256);
	return body;
}

/**
 * Fetch URL whole, failing unless its bytes have the SHA-256 SHA256.
 *
 * For a file named by its own digest, such as a detection config, whose size
 * the index does not list.
 */
export async function fetchWithSha256(
	fetcher: Fetcher,
	url: URL,
	sha256: string,
	init?: RequestInit
): Promise<ArrayBuffer> {
	const response = await fetchOk(fetcher, url, init);
	const body = await response.arrayBuffer();
	await checkSha256(url, body, sha256);
	return body;
}

/** Return the SHA-256 of BYTES as lowercase hex. */
export async function sha256Hex(bytes: ArrayBuffer): Promise<string> {
	// Browsers offer hashing only on secure pages, served over HTTPS or from localhost.
	const subtle = (globalThis.crypto as Crypto | undefined)?.subtle;
	if (subtle === undefined) {
		throw new PublishedDataError(
			'checking published files needs the browser to hash them, which it allows only on ' +
				'pages served over HTTPS or from localhost'
		);
	}
	const digest = new Uint8Array(await subtle.digest('SHA-256', bytes));
	return Array.from(digest, (byte) => byte.toString(16).padStart(2, '0')).join('');
}

async function checkSha256(url: URL, body: ArrayBuffer, sha256: string): Promise<void> {
	const digest = await sha256Hex(body);
	if (digest !== sha256) {
		throw new FileChangedError(`${url.href} must have the SHA-256 ${sha256}, but has ${digest}`);
	}
}

async function fetchOk(fetcher: Fetcher, url: URL, init?: RequestInit): Promise<Response> {
	let response: Response;
	try {
		response = await fetcher(url, init);
	} catch (error) {
		throw new PublishedDataError(`${url.href} could not be fetched`, { cause: error });
	}
	if (!response.ok) {
		throw new PublishedDataError(
			`${url.href} answered ${String(response.status)} ${response.statusText}`.trimEnd()
		);
	}
	return response;
}
