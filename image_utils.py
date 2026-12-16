import uuid
from io import BytesIO

import boto3
from PIL import Image, ImageOps
from starlette.concurrency import (
    run_in_threadpool,  # offloads event loop blocking boto3 calls to a threadpool
)

from config import settings


# private helper function that passes our credentials to boto3 client
def _get_s3_client():
    return boto3.client(
        "s3",
        region_name=settings.s3_region,
        aws_access_key_id=(
            settings.s3_access_key_id.get_secret_value()
            if settings.s3_access_key_id
            else None
        ),
        aws_secret_access_key=(
            settings.s3_secret_access_key.get_secret_value()
            if settings.s3_secret_access_key
            else None
        ),
        endpoint_url=settings.s3_endpoint_url,
    )


def process_profile_image(content: bytes) -> tuple[bytes, str]:
    with Image.open(BytesIO(content)) as original:
        img = ImageOps.exif_transpose(original)  # handles unoriented images

        img = ImageOps.fit(
            img, (300, 300), method=Image.Resampling.LANCZOS
        )  # resizes and resamples image

        if img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGB")  # converts to RGB to support transparency

        filename = f"{uuid.uuid4().hex}.jpg"  # generates unique id name

        output = BytesIO()

        img.save(
            output, "JPEG", quality=85, optimize=True
        )  # balance between quality and filesize
        output.seek(0)

    return (
        output.read(),
        filename,
    )  # returns the image bytes and filename /// Does not store the image anywhere(function is decoupled from storing/file system)


def _upload_to_s3(file_bytes: bytes, key: str) -> None:
    s3 = _get_s3_client()
    s3.upload_fileobj(
        BytesIO(file_bytes),
        settings.s3_bucket_name,
        key,
        ExtraArgs={"ContentType": "image/jpeg"},
    )


def _delete_from_s3(key: str) -> None:
    s3 = _get_s3_client()
    s3.delete_object(Bucket=settings.s3_bucket_name, Key=key)


# boto3 calls are event loop blocking/cpu bound so need to be run in a seperate threadpool
# can now call await upload_profile_image without blocking the event loop
async def upload_profile_image(file_bytes: bytes, filename: str) -> None:
    key = f"profile_pics/{filename}"  # matches s3 format in the bucket policy
    await run_in_threadpool(_upload_to_s3, file_bytes, key)


# s3 api delete call needs to be awaited unlike deleting a local file(old storing method)
async def delete_profile_image(filename: str | None) -> None:
    if filename is None:
        return
    key = f"profile_pics/{filename}"
    await run_in_threadpool(_delete_from_s3, key)
