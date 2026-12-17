/**
 * The published index, the entry point to every published date and file.
 *
 * Every field is checked when the index is read, so the pages can rely on its
 * shape. Fields the site does not know are dropped, so a field added later
 * does not break the site. A change that would is marked by a new schema
 * version, which the site refuses.
 */

import * as v from 'valibot';
import { PublishedDataError } from './errors';

export const INDEX_PATH = 'index.json';
/** Where the data dictionary sits beside the index, which also names it. */
export const DATA_DICTIONARY_PATH = 'data-dictionary.md';
export const INDEX_SCHEMA_VERSION = 1;

const SHA256 = /^[0-9a-f]{64}$/;
const NO_DATA = 'must be null for a date without data';

const Sha256 = v.pipe(v.string(), v.regex(SHA256, 'must be 64 lowercase hex digits'));

const UtcDate = v.pipe(
	v.string(),
	v.isoDate('must be a date in YYYY-MM-DD form'),
	v.check(isCalendarDate, 'must be a real calendar date')
);

// A Parquet file starts with four magic bytes, so its footer leaves room for them.
const LEADING_MAGIC_BYTES = 4;

const PublishedFileSchema = v.pipe(
	v.object({
		kind: v.pipe(v.string(), v.nonEmpty('must not be empty')),
		path: v.pipe(v.string(), v.nonEmpty('must not be empty')),
		rows: v.pipe(v.number(), v.safeInteger('must be a whole number'), v.minValue(0)),
		bytes: v.pipe(v.number(), v.safeInteger('must be a whole number'), v.minValue(0)),
		sha256: Sha256,
		footer_bytes: v.pipe(v.number(), v.safeInteger('must be a whole number'), v.minValue(1))
	}),
	v.forward(
		v.check(
			(file) => file.footer_bytes <= file.bytes - LEADING_MAGIC_BYTES,
			'must fit in the file after its leading magic bytes'
		),
		['footer_bytes']
	)
);

const OkEntrySchema = v.object({
	date: UtcDate,
	layer: v.pipe(v.string(), v.nonEmpty('must not be empty')),
	source_status: v.literal('ok'),
	source_repository: v.pipe(v.string(), v.nonEmpty('must not be empty')),
	source_release: v.pipe(v.string(), v.nonEmpty('must not be empty')),
	config_sha256: Sha256,
	pipeline_version: v.pipe(v.string(), v.nonEmpty('must not be empty')),
	files: v.pipe(v.array(PublishedFileSchema), v.minLength(1, 'must name at least one file'))
});

// A date without source data names nothing that built it and no files.
const NoDataEntrySchema = v.object({
	date: UtcDate,
	layer: v.pipe(v.string(), v.nonEmpty('must not be empty')),
	source_status: v.picklist(['missing', 'failed']),
	source_repository: v.null(NO_DATA),
	source_release: v.null(NO_DATA),
	config_sha256: v.null(NO_DATA),
	pipeline_version: v.null(NO_DATA),
	files: v.pipe(v.array(PublishedFileSchema), v.length(0, 'must be empty for a date without data'))
});

const PublishIndexSchema = v.object({
	schema_version: v.literal(INDEX_SCHEMA_VERSION, `must be ${String(INDEX_SCHEMA_VERSION)}`),
	generated_at: v.pipe(
		v.string(),
		v.isoTimestamp('must be an ISO 8601 timestamp'),
		v.transform((value) => new Date(value))
	),
	licence: v.pipe(v.string(), v.nonEmpty('must not be empty')),
	attribution: v.pipe(v.string(), v.nonEmpty('must not be empty')),
	notice: v.pipe(v.string(), v.nonEmpty('must not be empty')),
	data_dictionary: v.pipe(v.string(), v.nonEmpty('must not be empty')),
	entries: v.array(
		v.variant('source_status', [OkEntrySchema, NoDataEntrySchema], 'must be ok, missing or failed')
	)
});

export type PublishIndex = v.InferOutput<typeof PublishIndexSchema>;
export type DateEntry = PublishIndex['entries'][number];
export type OkEntry = v.InferOutput<typeof OkEntrySchema>;
export type NoDataEntry = v.InferOutput<typeof NoDataEntrySchema>;
export type PublishedFile = v.InferOutput<typeof PublishedFileSchema>;

/** Check VALUE, the parsed JSON of index.json, and return it as an index. */
export function parsePublishIndex(value: unknown): PublishIndex {
	const result = v.safeParse(PublishIndexSchema, value);
	if (!result.success) {
		throw new PublishedDataError(`${INDEX_PATH} is not a valid index: ${describe(result.issues)}`);
	}
	return result.output;
}

/** Return the latest date of LAYER that has files, or undefined when none has. */
export function latestDateWithFiles(index: PublishIndex, layer: string): string | undefined {
	let latest: string | undefined;
	for (const entry of index.entries) {
		if (entry.layer === layer && entry.source_status === 'ok') {
			if (latest === undefined || entry.date > latest) {
				latest = entry.date;
			}
		}
	}
	return latest;
}

/** Return ENTRY's file of KIND, failing when the entry lists none or several. */
export function fileOfKind(entry: OkEntry, kind: string): PublishedFile {
	const found = entry.files.filter((file) => file.kind === kind);
	const [file] = found;
	if (file === undefined || found.length > 1) {
		throw new PublishedDataError(
			`the ${entry.layer} entry of ${entry.date} must list one ${kind} file, but lists ${String(found.length)}`
		);
	}
	return file;
}

function isCalendarDate(value: string): boolean {
	const parsed = new Date(`${value}T00:00:00Z`);
	return !Number.isNaN(parsed.getTime()) && parsed.toISOString().startsWith(value);
}

function describe(issues: readonly v.BaseIssue<unknown>[]): string {
	return issues.map(describeIssue).join('; ');
}

// Valibot's own messages start with "Invalid" and name the expected type.
function describeIssue(issue: v.BaseIssue<unknown>): string {
	const where = v.getDotPath(issue) ?? 'the index';
	if (issue.input === undefined) {
		return `${where} is missing`;
	}
	const rule = issue.message.startsWith('Invalid ')
		? `must be ${issue.expected ?? 'valid'}`
		: issue.message;
	return `${where} ${rule}, got ${JSON.stringify(issue.input)}`;
}
