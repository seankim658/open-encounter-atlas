/**
 * A published file read in parts by HTTP range requests.
 *
 * A file read in parts is never whole, so its SHA-256 cannot be checked.
 * Instead every part must come from one version of the file, of the size the
 * index lists. The first answer's ETag names that version, and every later
 * request asks for it with If-Match, so a file replaced partway through a
 * read fails it rather than mixing two versions.
 */

import type { AsyncBuffer } from 'hyparquet';
import { FileChangedError, PublishedDataError } from './errors';
import type { Fetcher } from './fetch-file';

const CONTENT_RANGE = /^bytes (\d+)-(\d+)\/(\d+)$/;

export class RangeFile implements AsyncBuffer {
	readonly byteLength: number;
	readonly #fetcher: Fetcher;
	readonly #url: URL;
	readonly #init: RequestInit | undefined;
	#etag: string | undefined;

	/** Read URL, which the index lists as BYTES long, with FETCHER and the options INIT. */
	constructor(fetcher: Fetcher, url: URL, bytes: number, init?: RequestInit) {
		this.byteLength = bytes;
		this.#fetcher = fetcher;
		this.#url = url;
		this.#init = init;
		this.#etag = undefined;
	}

	/** Fetch the bytes from START up to END, or to the end of the file. */
	async slice(start: number, end: number = this.byteLength): Promise<ArrayBuffer> {
		if (start >= end) {
			return new ArrayBuffer(0);
		}
		const response = await this.#fetch(start, end);
		this.#checkRange(response, start, end);
		this.#checkVersion(response);
		const body = await response.arrayBuffer();
		if (body.byteLength !== end - start) {
			throw new PublishedDataError(
				`${this.#url.href} sent ${String(body.byteLength)} bytes for a range of ${String(end - start)}`
			);
		}
		return body;
	}

	async #fetch(start: number, end: number): Promise<Response> {
		const headers = new Headers(this.#init?.headers);
		headers.set('Range', `bytes=${String(start)}-${String(end - 1)}`);
		if (this.#etag !== undefined) {
			headers.set('If-Match', this.#etag);
		}
		let response: Response;
		try {
			response = await this.#fetcher(this.#url, { ...this.#init, headers });
		} catch (error) {
			throw new PublishedDataError(`${this.#url.href} could not be fetched`, { cause: error });
		}
		if (response.status === 412) {
			throw new FileChangedError(`${this.#url.href} changed while it was being read`);
		}
		if (response.status !== 206) {
			throw new PublishedDataError(
				`${this.#url.href} must answer a range request with 206 Partial Content, ` +
					`but answered ${String(response.status)} ${response.statusText}`.trimEnd()
			);
		}
		return response;
	}

	#checkRange(response: Response, start: number, end: number): void {
		const header = response.headers.get('Content-Range') ?? '';
		const match = CONTENT_RANGE.exec(header);
		if (match === null) {
			throw new PublishedDataError(
				`${this.#url.href} must name the range it sent in a Content-Range header, ` +
					`got ${JSON.stringify(header)}`
			);
		}
		const [, first, last, total] = match.map(Number);
		if (total !== this.byteLength) {
			throw new FileChangedError(
				`${this.#url.href} must be ${String(this.byteLength)} bytes, as the index lists it, ` +
					`but is ${String(total)}`
			);
		}
		if (first !== start || last !== end - 1) {
			throw new PublishedDataError(
				`${this.#url.href} sent bytes ${String(first)}-${String(last)} for a request of ` +
					`${String(start)}-${String(end - 1)}`
			);
		}
	}

	// A weak ETag cannot be matched by If-Match, so it cannot pin a version.
	#checkVersion(response: Response): void {
		const etag = response.headers.get('ETag');
		if (etag === null || etag.startsWith('W/')) {
			throw new PublishedDataError(
				`${this.#url.href} must send a strong ETag that cross-origin reads can see, ` +
					`so the parts of one read come from one version of the file, but sent ${JSON.stringify(etag)}`
			);
		}
		if (this.#etag === undefined) {
			this.#etag = etag;
		} else if (etag !== this.#etag) {
			throw new FileChangedError(`${this.#url.href} changed while it was being read`);
		}
	}
}
