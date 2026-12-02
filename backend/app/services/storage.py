"""Object storage abstraction (S3 / MinIO in dev & prod, in-memory double for unit tests)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from functools import lru_cache
from urllib.parse import urlencode

import boto3
from botocore.client import Config as BotoConfig
from botocore.exceptions import ClientError

from app.core.config import get_settings


class ObjectStorage(ABC):
    @abstractmethod
    def put_bytes(self, key: str, data: bytes, content_type: str) -> None: ...

    @abstractmethod
    def get_bytes(self, key: str) -> bytes: ...

    @abstractmethod
    def presign_get(self, key: str, expires_seconds: int) -> str: ...


class S3Storage(ObjectStorage):
    def __init__(self) -> None:
        s = get_settings()
        self.bucket = s.s3_bucket
        common = {
            "region_name": s.s3_region,
            "aws_access_key_id": s.s3_access_key.get_secret_value(),
            "aws_secret_access_key": s.s3_secret_key.get_secret_value(),
            "config": BotoConfig(signature_version="s3v4", s3={"addressing_style": "path"}),
        }
        self._client = boto3.client("s3", endpoint_url=s.s3_endpoint_url, **common)
        # Separate signer when internal Docker hostname (e.g. http://minio:9000) differs from browser host.
        public_ep = s.s3_public_endpoint_url or s.s3_endpoint_url
        self._signer = boto3.client("s3", endpoint_url=public_ep, **common)
        self._bucket_checked = False

    def _ensure_private_bucket(self) -> None:
        if self._bucket_checked:
            return
        try:
            self._client.head_bucket(Bucket=self.bucket)
        except ClientError:
            self._client.create_bucket(Bucket=self.bucket)
        self._bucket_checked = True

    def put_bytes(self, key: str, data: bytes, content_type: str) -> None:
        self._ensure_private_bucket()
        self._client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
            CacheControl="private, max-age=300",
        )

    def get_bytes(self, key: str) -> bytes:
        resp = self._client.get_object(Bucket=self.bucket, Key=key)
        return resp["Body"].read()

    def presign_get(self, key: str, expires_seconds: int) -> str:
        return self._signer.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": key, "ResponseContentDisposition": "inline"},
            ExpiresIn=expires_seconds,
        )


class InMemoryStorage(ObjectStorage):
    """Test double that keeps objects private in memory and issues fake signed URLs."""

    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}

    def put_bytes(self, key: str, data: bytes, content_type: str) -> None:
        self.objects[key] = (bytes(data), content_type)

    def get_bytes(self, key: str) -> bytes:
        return self.objects[key][0]

    def presign_get(self, key: str, expires_seconds: int) -> str:
        q = urlencode({"X-Amz-Expires": expires_seconds, "X-Amz-Signature": "test-sig"})
        return f"https://storage.test.local/private/{key}?{q}"


@lru_cache
def get_storage() -> ObjectStorage:
    return S3Storage()
