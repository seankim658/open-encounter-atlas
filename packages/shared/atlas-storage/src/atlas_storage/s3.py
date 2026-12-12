"""An object store in one bucket of an S3-compatible service, such as Cloudflare R2."""

from __future__ import annotations

from typing import TYPE_CHECKING

from botocore.exceptions import BotoCoreError, ClientError

from atlas_storage.store import (
    ObjectNotFoundError,
    ServingHeaders,
    StorageError,
    validate_key,
    validate_prefix,
)

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client

MISSING_CODES = frozenset({"404", "NoSuchKey", "NotFound"})


class S3Store:
    """Store each object at its key in BUCKET. S3 replaces an object whole on every put."""

    def __init__(self, client: S3Client, bucket: str) -> None:
        self._client = client
        self._bucket = bucket

    def get(self, key: str) -> bytes:
        validate_key(key)
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=key)
            return response["Body"].read()
        except ClientError as error:
            if error_code(error) in MISSING_CODES:
                raise ObjectNotFoundError(key) from error
            raise self._failure("get", key, error) from error
        except BotoCoreError as error:
            raise self._failure("get", key, error) from error

    def put(self, key: str, data: bytes, headers: ServingHeaders | None = None) -> None:
        validate_key(key)
        try:
            if headers is None:
                self._client.put_object(Bucket=self._bucket, Key=key, Body=data)
            else:
                self._client.put_object(
                    Bucket=self._bucket,
                    Key=key,
                    Body=data,
                    ContentType=headers.content_type,
                    CacheControl=headers.cache_control,
                )
        except (BotoCoreError, ClientError) as error:
            raise self._failure("put", key, error) from error

    def exists(self, key: str) -> bool:
        validate_key(key)
        try:
            self._client.head_object(Bucket=self._bucket, Key=key)
        except ClientError as error:
            if error_code(error) in MISSING_CODES:
                return False
            raise self._failure("head", key, error) from error
        except BotoCoreError as error:
            raise self._failure("head", key, error) from error
        return True

    def list_keys(self, prefix: str) -> list[str]:
        validate_prefix(prefix)
        keys: list[str] = []
        try:
            paginator = self._client.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=self._bucket, Prefix=prefix):
                keys += [item["Key"] for item in page.get("Contents", [])]
        except (BotoCoreError, ClientError) as error:
            raise self._failure("list", prefix, error) from error
        return sorted(keys)

    def delete(self, key: str) -> None:
        validate_key(key)
        try:
            self._client.delete_object(Bucket=self._bucket, Key=key)
        except (BotoCoreError, ClientError) as error:
            raise self._failure("delete", key, error) from error

    def _failure(self, operation: str, key: str, error: Exception) -> StorageError:
        return StorageError(f"S3 {operation} of {key!r} in bucket {self._bucket} failed: {error}")


def error_code(error: ClientError) -> str:
    return str(error.response.get("Error", {}).get("Code", ""))
