# Copyright 2025 ACSONE SA/NV (http://acsone.eu).
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

import base64
from unittest import mock

from .common import TestFSAttachmentS3Common


class TestFSAttachementS3(TestFSAttachmentS3Common):
    def test_get_x_sendfile_path_s3_signed(self):
        """Test the X-Accel-Redirect path generation for S3 storage."""
        self.s3_backend.write(
            {
                "s3_uses_signed_url_for_x_sendfile": True,
                "s3_signed_url_expiration": 60,
            }
        )

        url = self.fake_attachment_s3._get_x_sendfile_path()
        self.assertTrue(
            url.startswith(
                "/fs_x_sendfile/http/minio.minio/test-bucket/dir/sub/fake_s3_file.txt?"
            ),
            "The end of the path should contain the path to the file "
            f"name and query parameters. ({url})",
        )

    def test_get_x_sendfile_path(self):
        """Test the X-Accel-Redirect path generation."""
        url = self.fake_attachment_s3._get_x_sendfile_path()
        self.assertEqual(
            url,
            "/fs_x_sendfile/http/minio.minio/test-bucket/dir/sub/fake_s3_file.txt",
            f"The X-Accel-Redirect path should match the expected format. ({url})",
        )

    def _create_with_fake_s3_fs(self, vals):
        """Create an attachment while recording the ``fs.open`` calls."""
        opened = []

        class FakeRoot:
            protocol = ("s3", "s3a")
            s3 = object()

        class FakeFile:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def write(self, data):
                pass

        class FakeFs:
            fs = FakeRoot()

            def open(self, path, mode, **kwargs):
                opened.append((path, mode, kwargs))
                return FakeFile()

        model = type(self.ir_attachment_model)
        with (
            mock.patch.object(
                model, "_get_fs_storage_for_code", return_value=FakeFs()
            ),
            mock.patch.object(model, "_fs_mark_for_gc"),
            mock.patch.object(model, "_enforce_meaningful_storage_filename"),
        ):
            self.ir_attachment_model.with_context(
                storage_location=self.s3_backend.code
            ).create(vals)
        return opened

    def test_write_sets_content_type(self):
        png = base64.b64encode(
            base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4"
                "z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg=="
            )
        )
        opened = self._create_with_fake_s3_fs(
            {"name": "pic.png", "datas": png, "mimetype": "image/png"}
        )
        self.assertEqual(len(opened), 1)
        self.assertEqual(opened[0][2], {"ContentType": "image/png"})
