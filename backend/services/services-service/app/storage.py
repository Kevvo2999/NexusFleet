"""Firmas de entrega en MinIO (API S3).

Una firma pesa unos pocos KB, así que viaja con la petición y el servicio la
guarda, a diferencia de los videos de Incidentes, que van directo a MinIO. La
clave incluye el SHA-256: repetir la subida es inofensivo.
"""

import asyncio
import base64

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import Settings


class StorageUnavailable(Exception):
    """MinIO no respondió o rechazó la operación."""


class SignatureStorage:
    def __init__(self, settings: Settings) -> None:
        self._bucket = settings.signature_bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.minio_internal_url,
            region_name="us-east-1",
            aws_access_key_id=settings.minio_root_user,
            aws_secret_access_key=settings.minio_root_password.get_secret_value(),
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                connect_timeout=1,
                read_timeout=2,
                retries={"total_max_attempts": 1},
                max_pool_connections=16,
            ),
        )

    def _put(self, key: str, content: bytes, sha256: str) -> None:
        def put() -> None:
            self._client.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=content,
                ContentType="image/png",
                ChecksumSHA256=base64.b64encode(bytes.fromhex(sha256)).decode(),
            )

        try:
            put()
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "NoSuchBucket":
                raise
            self._client.create_bucket(Bucket=self._bucket)  # primera firma
            put()

    async def save(self, key: str, content: bytes, sha256: str) -> None:
        try:
            await asyncio.to_thread(self._put, key, content, sha256)
        except (BotoCoreError, ClientError) as exc:
            raise StorageUnavailable from exc

    async def load(self, key: str) -> bytes:
        def get() -> bytes:
            return self._client.get_object(Bucket=self._bucket, Key=key)["Body"].read()

        try:
            return await asyncio.to_thread(get)
        except (BotoCoreError, ClientError) as exc:
            raise StorageUnavailable from exc
