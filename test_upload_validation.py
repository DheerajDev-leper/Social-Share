import os
import unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://test:test@localhost:5432/test",
)
os.environ.setdefault("AUTH_SECRET", "test-secret")
os.environ.setdefault("IMAGEKIT_PRIVATE_KEY", "test-private-key")
os.environ.setdefault("IMAGEKIT_URL", "https://ik.imagekit.io/test")

from fastapi import HTTPException, UploadFile
from starlette.datastructures import Headers

from app import app as app_module


def make_upload(contents=b"valid file data"):
    return UploadFile(
        filename="photo.jpg",
        file=BytesIO(contents),
        headers=Headers({"content-type": "image/jpeg"}),
    )


class UploadValidationTests(unittest.IsolatedAsyncioTestCase):
    async def test_rejects_captions_over_limit_and_closes_upload(self):
        uploaded_file = make_upload()

        with self.assertRaises(HTTPException) as raised:
            await app_module.upload_file(
                file=uploaded_file,
                caption="x" * 281,
                user=SimpleNamespace(id="user-id", email="test@example.com"),
                session=AsyncMock(),
            )

        self.assertEqual(raised.exception.status_code, 422)
        self.assertTrue(uploaded_file.file.closed)

    async def test_rejects_files_over_configured_limit(self):
        uploaded_file = make_upload(b"abc")

        with patch.object(app_module, "MAX_UPLOAD_BYTES", 2):
            with self.assertRaises(HTTPException) as raised:
                await app_module.upload_file(
                    file=uploaded_file,
                    caption="",
                    user=SimpleNamespace(id="user-id", email="test@example.com"),
                    session=AsyncMock(),
                )

        self.assertEqual(raised.exception.status_code, 413)
        self.assertTrue(uploaded_file.file.closed)


if __name__ == "__main__":
    unittest.main()
