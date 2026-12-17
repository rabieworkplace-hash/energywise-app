"""Password-free Streamlit entry point with an isolated sample household."""

import runpy
from pathlib import Path


runpy.run_path(
    str(Path(__file__).with_name("app.py")),
    init_globals={"PUBLIC_DEMO": True},
    run_name="__main__",
)
