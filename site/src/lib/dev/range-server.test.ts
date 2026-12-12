import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { startRangeServer, type RangeServer } from './range-server';

let root: string;
let server: RangeServer;

beforeAll(async () => {
	root = await mkdtemp(path.join(tmpdir(), 'range-server-'));
	await writeFile(path.join(root, 'ten.bin'), '0123456789');
	server = await startRangeServer(root);
});

afterAll(async () => {
	await server.close();
	await rm(root, { recursive: true, force: true });
});

function get(file: string, headers: Record<string, string> = {}): Promise<Response> {
	return fetch(new URL(file, server.url), { headers });
}

describe('startRangeServer', () => {
	it('serves a whole file with a strong ETag and open cross-origin reads', async () => {
		const response = await get('ten.bin');

		expect(response.status).toBe(200);
		expect(await response.text()).toBe('0123456789');
		expect(response.headers.get('ETag')).toMatch(/^"[0-9a-f]{32}"$/);
		expect(response.headers.get('Access-Control-Allow-Origin')).toBe('*');
		expect(response.headers.get('Access-Control-Expose-Headers')).toContain('ETag');
	});

	it('serves a byte range', async () => {
		const response = await get('ten.bin', { Range: 'bytes=2-4' });

		expect(response.status).toBe(206);
		expect(response.headers.get('Content-Range')).toBe('bytes 2-4/10');
		expect(await response.text()).toBe('234');
	});

	it('serves the last bytes of a file', async () => {
		const response = await get('ten.bin', { Range: 'bytes=-3' });

		expect(response.headers.get('Content-Range')).toBe('bytes 7-9/10');
		expect(await response.text()).toBe('789');
	});

	it('refuses a range past the end', async () => {
		const response = await get('ten.bin', { Range: 'bytes=10-12' });

		expect(response.status).toBe(416);
		expect(response.headers.get('Content-Range')).toBe('bytes */10');
	});

	it('serves only the version If-Match names', async () => {
		const etag = (await get('ten.bin')).headers.get('ETag') ?? '';

		expect((await get('ten.bin', { 'If-Match': etag, Range: 'bytes=0-0' })).status).toBe(206);
		expect((await get('ten.bin', { 'If-Match': '"other"' })).status).toBe(412);
	});

	it('answers a path outside its folder as not found', async () => {
		const outside = path.join(path.dirname(root), `${path.basename(root)}-outside.bin`);
		await writeFile(outside, 'secret');
		try {
			const response = await fetch(`${server.url.href}..%2F${path.basename(outside)}`);

			expect(response.status).toBe(404);
		} finally {
			await rm(outside);
		}
	});

	it('records each request it answers', async () => {
		const before = server.requests.length;

		await (await get('ten.bin', { Range: 'bytes=0-1' })).arrayBuffer();

		expect(server.requests.slice(before)).toEqual([
			{ method: 'GET', path: '/ten.bin', range: 'bytes=0-1', status: 206, bytesSent: 2 }
		]);
	});
});
