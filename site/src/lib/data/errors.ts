/** A published file could not be fetched, or breaks a rule the site relies on. */
export class PublishedDataError extends Error {
	override name = 'PublishedDataError';
}

/**
 * A fetched file differs from the size or SHA-256 the index lists for it.
 *
 * The index and the daily files are cached for a few minutes each, so while a
 * date is being rebuilt a reader can get the index of one run and a file of
 * another. Reading again with fresh copies of both usually clears it.
 */
export class FileChangedError extends PublishedDataError {
	override name = 'FileChangedError';
}
