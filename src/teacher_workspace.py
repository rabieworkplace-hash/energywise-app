"""Load a private household copy for an authenticated reviewer."""
import base64
import io
import re
import tempfile
import zipfile
from pathlib import Path

import streamlit as st

CSV_FILES = {'monthly_consumption.csv', 'settings.csv', 'appliances.csv'}
PHOTO = re.compile(r'photos/[a-zA-Z0-9-]+\.(?:png|jpg|jpeg)', re.IGNORECASE)


def load_snapshot(encoded: str, folder: Path) -> None:
    if len(encoded) > 16_000_000:
        raise ValueError('Snapshot exceeds the size limit.')
    try:
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(encoded, validate=True))) as snapshot:
            entries = snapshot.infolist()
            names = {entry.filename for entry in entries}
            required = {f'data/consumer/{name}' for name in CSV_FILES}
            if len(names) != len(entries) or not required.issubset(names):
                raise ValueError('Invalid snapshot layout.')
            if sum(entry.file_size for entry in entries) > 24_000_000:
                raise ValueError('Snapshot exceeds the size limit.')
            if any(name not in required and PHOTO.fullmatch(name) is None for name in names):
                raise ValueError('Unexpected snapshot entry.')
            (folder / 'photos').mkdir()
            for entry in entries:
                name = entry.filename
                path = folder / (Path(name).name if name in required else name)
                path.write_bytes(snapshot.read(entry))
    except (zipfile.BadZipFile, RuntimeError) as error:
        raise ValueError('Invalid household snapshot.') from error


def teacher_workspace() -> Path:
    if '_demo_workspace' not in st.session_state:
        workspace = tempfile.TemporaryDirectory(prefix='energy-teacher-')
        try:
            load_snapshot(st.secrets['energy_teacher_snapshot'], Path(workspace.name))
        except Exception:
            workspace.cleanup()
            raise
        st.session_state['_demo_workspace'] = workspace
    return Path(st.session_state['_demo_workspace'].name)
