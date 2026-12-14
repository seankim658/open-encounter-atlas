/**
 * Read the rows of a published Parquet file through its documented columns.
 *
 * Each file's columns are declared with the names and types the data
 * dictionary gives them. A file must hold every declared column at its type,
 * and every row must hold a value wherever a column cannot be empty. Columns
 * a file adds beyond those declared are left unread, so a column added later
 * does not break the site.
 *
 * Dates are read as YYYY-MM-DD text and UTC timestamps as milliseconds since
 * the UNIX epoch, with any microseconds kept as a fraction.
 *
 * A file is read from its footer, then only the row groups a filter can
 * match, so a file read by range requests costs only the parts it needs.
 * Given the footer's length, the first request fetches exactly the footer.
 */

import {
	cachedAsyncBuffer,
	parquetMetadataAsync,
	parquetReadObjects,
	parquetSchema
} from 'hyparquet';
import type {
	AsyncBuffer,
	FileMetaData,
	ParquetParsers,
	ParquetQueryFilter,
	SchemaElement,
	SchemaTree
} from 'hyparquet';
import { compressors } from 'hyparquet-compressors';
import { PublishedDataError } from './errors';

/** A column type, named as the data dictionary names it. */
export type ColumnType =
	'string' | 'date' | 'timestamp, UTC' | 'double' | 'int32' | 'boolean' | 'list of string';

export interface ColumnSpec {
	readonly type: ColumnType;
	readonly nullable: boolean;
}

export type ColumnSpecs = Readonly<Record<string, ColumnSpec>>;

type ValueOf<T extends ColumnType> = T extends 'string' | 'date'
	? string
	: T extends 'list of string'
		? string[]
		: T extends 'boolean'
			? boolean
			: number;

/** The row type a set of column specs reads as. */
export type RowOf<S extends ColumnSpecs> = {
	[K in keyof S]: S[K]['nullable'] extends true
		? ValueOf<S[K]['type']> | null
		: ValueOf<S[K]['type']>;
};

/** Declare a column that always holds a value. */
export function required<T extends ColumnType>(type: T): { type: T; nullable: false } {
	return { type, nullable: false };
}

/** Declare a column that can be empty. */
export function nullable<T extends ColumnType>(type: T): { type: T; nullable: true } {
	return { type, nullable: true };
}

const MILLISECONDS_PER_DAY = 86_400_000;

const PARSERS: Partial<ParquetParsers> = {
	timestampFromMilliseconds: (millis: bigint) => Number(millis),
	timestampFromMicroseconds: (micros: bigint) => Number(micros) / 1_000,
	timestampFromNanoseconds: (nanos: bigint) => Number(nanos / 1_000n) / 1_000,
	dateFromDays: (days: number) => new Date(days * MILLISECONDS_PER_DAY).toISOString().slice(0, 10)
};

/**
 * A file smaller than this is fetched whole in one request, since one round
 * trip costs less than fetching its footer and then its row groups.
 */
export const WHOLE_FILE_BYTES = 64 * 1024;

/** How much of a file's end to fetch first when its footer length is not known. */
const UNKNOWN_FOOTER_FETCH_BYTES = 64 * 1024;

export interface ReadOptions {
	/** The file's published path, to name it in errors. */
	path: string;
	/** Read only rows this matches, skipping row groups whose statistics rule it out. */
	filter?: ParquetQueryFilter;
	/** How many bytes at the file's end hold its footer, so the first fetch is exactly that. */
	footerBytes?: number;
	/** Fetch a file smaller than this whole, in one request. */
	wholeFileBytes?: number;
}

/** Read the rows of FILE, a Parquet file, through COLUMNS. */
export async function readParquetRows<S extends ColumnSpecs>(
	file: AsyncBuffer,
	columns: S,
	options: ReadOptions
): Promise<RowOf<S>[]> {
	const {
		path,
		filter,
		footerBytes = UNKNOWN_FOOTER_FETCH_BYTES,
		wholeFileBytes = WHOLE_FILE_BYTES
	} = options;
	// cachedAsyncBuffer calls slice detached from FILE, so it is bound here.
	const bound: AsyncBuffer = {
		byteLength: file.byteLength,
		slice: (start, end) => file.slice(start, end)
	};
	const source = cachedAsyncBuffer(bound, { minSize: wholeFileBytes });
	const metadata = await readMetadata(source, path, footerBytes);
	checkColumns(metadata, columns, path);
	const rows = await parquetReadObjects({
		file: source,
		metadata,
		columns: Object.keys(columns),
		filter,
		compressors,
		parsers: PARSERS
	});
	return rows.map((row, index) => checkRow(row, columns, `${path} row ${String(index)}`));
}

async function readMetadata(
	source: AsyncBuffer,
	path: string,
	footerBytes: number
): Promise<FileMetaData> {
	try {
		return await parquetMetadataAsync(source, { initialFetchSize: footerBytes });
	} catch (error) {
		if (error instanceof PublishedDataError) {
			throw error;
		}
		throw new PublishedDataError(`${path} must be a Parquet file, but it does not parse`, {
			cause: error
		});
	}
}

/** Fail unless METADATA's file holds every column of COLUMNS at its type. */
export function checkColumns(metadata: FileMetaData, columns: ColumnSpecs, path: string): void {
	const fields = new Map(parquetSchema(metadata).children.map((tree) => [tree.element.name, tree]));
	for (const [name, spec] of Object.entries(columns)) {
		const field = fields.get(name);
		if (field === undefined) {
			throw new PublishedDataError(`${path} must have a ${name} column, but has none`);
		}
		if (!hasType(field, spec.type)) {
			throw new PublishedDataError(
				`${path} column ${name} must be ${spec.type}, but is ${describeField(field)}`
			);
		}
	}
}

/** Check that ROW holds a value of the right kind for every column, and return it typed, with empty values as null. */
export function checkRow<S extends ColumnSpecs>(
	row: Record<string, unknown>,
	columns: S,
	where: string
): RowOf<S> {
	for (const [name, spec] of Object.entries(columns)) {
		const value = row[name] ?? null;
		if (value === null) {
			if (!spec.nullable) {
				throw new PublishedDataError(`${where} must have a ${name}, but it is empty`);
			}
			row[name] = null;
			continue;
		}
		if (!isValueOf(value, spec.type)) {
			throw new PublishedDataError(
				`${where} ${name} must be ${spec.type}, got ${JSON.stringify(value)}`
			);
		}
	}
	return row as RowOf<S>;
}

function isValueOf(value: unknown, type: ColumnType): boolean {
	switch (type) {
		case 'string':
		case 'date':
			return typeof value === 'string';
		case 'boolean':
			return typeof value === 'boolean';
		case 'int32':
			return Number.isInteger(value);
		case 'double':
		case 'timestamp, UTC':
			return typeof value === 'number' && Number.isFinite(value);
		case 'list of string':
			return Array.isArray(value) && value.every((item) => typeof item === 'string');
	}
}

function hasType(field: SchemaTree, type: ColumnType): boolean {
	const element = field.element;
	switch (type) {
		case 'string':
			return isString(element);
		case 'date':
			return (
				element.type === 'INT32' &&
				(element.logical_type?.type === 'DATE' || element.converted_type === 'DATE')
			);
		case 'timestamp, UTC':
			return (
				element.type === 'INT64' &&
				element.logical_type?.type === 'TIMESTAMP' &&
				element.logical_type.isAdjustedToUTC
			);
		case 'double':
			return element.type === 'DOUBLE';
		case 'int32':
			return element.type === 'INT32' && isPlainInt32(element);
		case 'boolean':
			return element.type === 'BOOLEAN';
		case 'list of string':
			return isStringList(field);
	}
}

function isString(element: SchemaElement): boolean {
	return (
		element.type === 'BYTE_ARRAY' &&
		(element.logical_type?.type === 'STRING' || element.converted_type === 'UTF8')
	);
}

function isPlainInt32(element: SchemaElement): boolean {
	const logical = element.logical_type;
	if (logical !== undefined) {
		return logical.type === 'INTEGER' && logical.bitWidth === 32 && logical.isSigned;
	}
	return element.converted_type === undefined || element.converted_type === 'INT_32';
}

// A list is a LIST group holding one repeated group, which holds the element.
function isStringList(field: SchemaTree): boolean {
	const element = field.element;
	const isList = element.logical_type?.type === 'LIST' || element.converted_type === 'LIST';
	const [repeated] = field.children;
	const [item] = repeated?.children ?? [];
	return (
		isList &&
		field.children.length === 1 &&
		repeated?.element.repetition_type === 'REPEATED' &&
		repeated.children.length === 1 &&
		item !== undefined &&
		isString(item.element)
	);
}

function describeField(field: SchemaTree): string {
	const element = field.element;
	const logical = element.logical_type?.type ?? element.converted_type;
	const physical = element.type ?? 'a group';
	return logical === undefined ? physical : `${physical} (${logical})`;
}
