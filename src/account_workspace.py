"""Materialize the signed-in workspace for the existing Energywise screens."""

import csv
import io
import tempfile
from pathlib import Path

from account_api import AccountError
from storage import FIELDS, load_appliances, load_settings, save_appliances, save_settings


class AccountWorkspace:
    def __init__(self, api, account):
        self.api = api
        self.account = account
        self.token = account["access_token"]
        rows = api.workspace(self.token)
        if not isinstance(rows, list) or len(rows) > 1:
            raise AccountError("The account service returned an invalid workspace.")
        row = rows[0] if rows else {}
        self.revision = row.get("revision")
        self.original = {
            "records": row.get("records", []),
            "billing_settings": row.get("billing_settings", {}),
            "appliances": row.get("appliances", []),
        }
        self.directory = tempfile.TemporaryDirectory(prefix="energywise-account-")
        self.path = Path(self.directory.name)
        try:
            if self.original["records"]:
                with (self.path / "monthly_consumption.csv").open("w", newline="") as output:
                    writer = csv.DictWriter(output, fieldnames=FIELDS)
                    writer.writeheader()
                    writer.writerows(self.original["records"])
            if self.original["billing_settings"]:
                save_settings(self.path, self.original["billing_settings"])
            if self.original["appliances"]:
                save_appliances(self.path, self.original["appliances"])
            self.baseline = self.read()
        except BaseException:
            self.close()
            raise

    def read(self):
        path = self.path / "monthly_consumption.csv"
        records = []
        if path.exists():
            with path.open(newline="") as source:
                records = list(csv.DictReader(source))
        return {
            "records": records,
            "billing_settings": load_settings(self.path) or {},
            "appliances": load_appliances(self.path),
        }

    def save_changes(self):
        updated = self.read()
        if updated != self.baseline:
            self.api.save(self.token, self.account["user"]["id"], self.revision, updated)

    def close(self):
        self.directory.cleanup()

    def photo_names(self):
        return [item["name"] for item in self.api.photos(self.token, self.account["user"]["id"])]

    def photo(self, name):
        return self.api.photo(self.token, self.account["user"]["id"], name)

    def save_photo(self, content):
        from PIL import Image

        if len(content) > 5_242_880:
            raise AccountError("Bill photos must be 5 MB or smaller.")
        try:
            with Image.open(io.BytesIO(content)) as image:
                mime = {"PNG": "image/png", "JPEG": "image/jpeg"}[image.format]
                image.verify()
        except (OSError, ValueError, KeyError, Image.DecompressionBombError):
            raise AccountError("Choose a valid PNG or JPEG bill photo.") from None
        self.api.save_photo(self.token, self.account["user"]["id"], content, mime)

    def import_snapshot(self, content):
        import base64
        import hashlib
        from teacher_workspace import load_snapshot

        with tempfile.TemporaryDirectory(prefix="energywise-import-") as directory:
            folder = Path(directory)
            load_snapshot(base64.b64encode(content).decode(), folder)
            from storage import load_records, save_records
            if self.baseline["records"] and load_records(self.path) != load_records(folder):
                raise AccountError("This backup differs from the saved history. Existing records were kept.")
            save_records(self.path, load_records(folder))
            save_settings(self.path, load_settings(folder))
            save_appliances(self.path, load_appliances(folder))
            changed = self.read() != self.baseline
            self.save_changes()
            self.baseline = self.read()
            if changed:
                self.revision = 0 if self.revision is None else self.revision + 1
            known = set(self.photo_names())
            for photo in sorted((folder / "photos").iterdir()):
                data = photo.read_bytes()
                suffix = "png" if photo.suffix.lower() == ".png" else "jpg"
                if hashlib.sha256(data).hexdigest() + "." + suffix not in known:
                    self.save_photo(data)
