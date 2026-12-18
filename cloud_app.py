"""Public demo and authenticated household workspaces on Streamlit."""
import runpy
import sys
from pathlib import Path

import streamlit as st
from streamlit.runtime.scriptrunner import RerunException

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / "src"))
from account_api import AccountError

hosted = {}
try:
    try:
        runpy.run_path(
            str(root / "app.py"),
            init_globals={"CLOUD_DEMO": True, "HOSTED": hosted},
            run_name="__main__",
        )
    except RerunException:
        if "workspace" in hosted:
            hosted["workspace"].save_changes()
        raise
    else:
        if "workspace" in hosted:
            hosted["workspace"].save_changes()
except AccountError as error:
    st.error(f"Your changes were not saved. {error}")
finally:
    if "workspace" in hosted:
        hosted["workspace"].close()
