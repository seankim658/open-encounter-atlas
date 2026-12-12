/**
 * Serve a folder over HTTP the way the public bucket serves published files.
 *
 * Files are served with byte ranges, strong ETags, If-Match and open
 * cross-origin reads, so the site reads from it exactly as it reads from the
 * data domain. It serves the site's tests and a local copy of staging during
 * development. Every request is recorded, so a test can check which bytes a
 * reader fetched.
 */

import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { createServer, type IncomingMessage, type ServerResponse } from 'node:http';
import type { AddressInfo } from 'node:net';
import path from 'node:path';

export interface ServedRequest {
	method: string;
	path: string;
	range: string | null;
	status: number;
	bytesSent: number;
}

export interface RangeServer {
	/** The address the folder is served at, ending in a slash. */
	readonly url: URL;
	/** Every request answered so far, oldest first. */
	readonly requests: ServedRequest[];
	close(): Promise<void>;
}

interface Reply {
	status: number;
	headers: Record<string, string>;
	body?: Uint8Array;
}

const CORS_HEADERS = {
	'Access-Control-Allow-Origin': '*',
	'Access-Control-Expose-Headers': 'Content-Length, Content-Range, Accept-Ranges, ETag'
};

/** Serve the files under ROOT on PORT of this machine, or on a free port when PORT is 0. */
export async function startRangeServer(root: string, port = 0): Promise<RangeServer> {
	const requests: ServedRequest[] = [];
	const server = createServer((request, response) => {
		void answer(path.resolve(root), request).then((reply) => {
			send(response, reply);
			requests.push({
				method: request.method ?? '',
				path: request.url ?? '',
				range: request.headers.range ?? null,
				status: reply.status,
				bytesSent: reply.body?.byteLength ?? 0
			});
		});
	});
	await new Promise<void>((resolve, reject) => {
		server.once('error', reject);
		server.listen(port, '127.0.0.1', () => {
			server.off('error', reject);
			resolve();
		});
	});
	const address = server.address() as AddressInfo;
	return {
		url: new URL(`http://127.0.0.1:${String(address.port)}/`),
		requests,
		close: () =>
			new Promise<void>((resolve, reject) => {
				server.close((error) => {
					if (error) reject(error);
					else resolve();
				});
			})
	};
}

async function answer(root: string, request: IncomingMessage): Promise<Reply> {
	if (request.method === 'OPTIONS') {
		return {
			status: 204,
			headers: {
				'Access-Control-Allow-Methods': 'GET, HEAD',
				'Access-Control-Allow-Headers': 'Range, If-Match'
			}
		};
	}
	if (request.method !== 'GET' && request.method !== 'HEAD') {
		return { status: 405, headers: { Allow: 'GET, HEAD' } };
	}
	const file = await readServedFile(root, request.url ?? '/');
	if (file === undefined) {
		return { status: 404, headers: {} };
	}
	const etag = `"${createHash('sha256').update(file).digest('hex').slice(0, 32)}"`;
	const headers = { ETag: etag, 'Accept-Ranges': 'bytes' };
	const ifMatch = request.headers['if-match'];
	if (ifMatch !== undefined && ifMatch !== '*' && ifMatch !== etag) {
		return { status: 412, headers };
	}
	const range = parseRange(request.headers.range, file.byteLength);
	if (range === 'unsatisfiable') {
		return {
			status: 416,
			headers: { ...headers, 'Content-Range': `bytes */${String(file.byteLength)}` }
		};
	}
	const [start, end] = range ?? [0, file.byteLength - 1];
	const part = file.subarray(start, end + 1);
	const partHeaders: Record<string, string> = {
		...headers,
		'Content-Length': String(part.byteLength)
	};
	if (range !== undefined) {
		partHeaders['Content-Range'] =
			`bytes ${String(start)}-${String(end)}/${String(file.byteLength)}`;
	}
	return {
		status: range === undefined ? 200 : 206,
		headers: partHeaders,
		body: request.method === 'HEAD' ? undefined : part
	};
}

// Answer a path that leaves ROOT, or names no file, as not found.
async function readServedFile(root: string, requestPath: string): Promise<Uint8Array | undefined> {
	const pathname = decodeURIComponent(new URL(requestPath, 'http://localhost').pathname);
	const resolved = path.resolve(root, `.${pathname}`);
	if (!resolved.startsWith(root + path.sep)) {
		return undefined;
	}
	try {
		return new Uint8Array(await readFile(resolved));
	} catch {
		return undefined;
	}
}

/**
 * Return the inclusive byte range HEADER asks for in a file of SIZE bytes,
 * undefined for the whole file, or 'unsatisfiable'. A header naming several
 * ranges is ignored, as the HTTP standard allows.
 */
function parseRange(
	header: string | undefined,
	size: number
): [number, number] | 'unsatisfiable' | undefined {
	const match = header === undefined ? null : /^bytes=(\d*)-(\d*)$/.exec(header);
	if (match === null) {
		return undefined;
	}
	const [, first = '', last = ''] = match;
	if (first === '' && last === '') {
		return undefined;
	}
	if (first === '') {
		const length = Number(last);
		return length === 0 ? 'unsatisfiable' : [Math.max(0, size - length), size - 1];
	}
	const start = Number(first);
	const end = last === '' ? size - 1 : Math.min(Number(last), size - 1);
	return start >= size || start > end ? 'unsatisfiable' : [start, end];
}

function send(response: ServerResponse, reply: Reply): void {
	response.writeHead(reply.status, { ...CORS_HEADERS, ...reply.headers });
	response.end(reply.body);
}
