"""Evidencias en MinIO (API S3) mediante URL prefirmadas.

El archivo viaja directo entre el cliente y MinIO: no pasa por el gateway ni por
este servicio. La URL de subida incluye en la firma el SHA-256, el tamaño y el
tipo, así que MinIO rechaza cualquier archivo distinto del anunciado.
"""

import asyncio
import base64
import logging

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import Settings

logger = logging.getLogger("app.storage")


class StorageUnavailable(Exception):
    """MinIO no respondió o rechazó la operación."""


def _checksum(sha256_hex: str) -> str:
    return base64.b64encode(bytes.fromhex(sha256_hex)).decode()


class EvidenceStorage:
    def __init__(self, settings: Settings) -> None:
        self._bucket = settings.evidence_bucket
        self._ttl = settings.evidence_url_ttl_seconds
        self._internal = self._client(settings, settings.minio_internal_url)
        # La firma incluye el host: se firma con la dirección que usa el cliente.
        self._public = self._client(settings, settings.minio_public_url)

    @staticmethod
    def _client(settings: Settings, url: str):
        return boto3.client(
            "s3",
            endpoint_url=url,
            region_name="us-east-1",
            aws_access_key_id=settings.minio_root_user,
            aws_secret_access_key=settings.minio_root_password.get_secret_value(),
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                connect_timeout=2,
                read_timeout=5,
                retries={"total_max_attempts": 2},
            ),
        )

    async def ensure_bucket(self) -> None:
        """Crea el bucket privado al arrancar; insiste si MinIO aún no responde."""
        delay = 1.0
        while True:
            try:
                await asyncio.to_thread(self._internal.create_bucket, Bucket=self._bucket)
                return
            except ClientError as exc:
                if exc.response["Error"]["Code"] in {"BucketAlreadyOwnedByYou", "BucketAlreadyExists"}:
                    return
                error = exc
            except BotoCoreError as exc:
                error = exc
            logger.warning(
                "No se pudo preparar el bucket de evidencias; se reintentará",
                extra={"event": "bucket_failed", "error_type": type(error).__name__},
            )
            await asyncio.sleep(delay)
            delay = min(delay * 2, 30.0)

    def upload_request(self, key: str, *, sha256: str, size: int, content_type: str) -> dict:
        """Datos para que el cliente haga el PUT. Se firma sin conexión con MinIO."""
        url = self._public.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": self._bucket,
                "Key": key,
                "ContentType": content_type,
                "ContentLength": size,
                "ChecksumSHA256": _checksum(sha256),
            },
            ExpiresIn=self._ttl,
        )
        return {
            "method": "PUT",
            "url": url,
            "headers": {
                "Content-Type": content_type,
                "x-amz-checksum-sha256": _checksum(sha256),
            },
            "expires_in": self._ttl,
        }

    def download_url(self, key: str) -> str:
        return self._public.generate_presigned_url(
            "get_object", Params={"Bucket": self._bucket, "Key": key}, ExpiresIn=self._ttl
        )

    async def is_stored(self, key: str, *, sha256: str, size: int) -> bool:
        """Comprueba que el objeto existe y es exactamente el anunciado."""
        try:
            head = await asyncio.to_thread(
                self._internal.head_object, Bucket=self._bucket, Key=key, ChecksumMode="ENABLED"
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise StorageUnavailable from exc
        except BotoCoreError as exc:
            raise StorageUnavailable from exc
        return head["ContentLength"] == size and head.get("ChecksumSHA256") == _checksum(sha256)
