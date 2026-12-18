"""Public demo and authenticated household workspaces on Streamlit."""
import runpy
from pathlib import Path
root=Path(__file__).resolve().parent
runpy.run_path(str(root/'app.py'), init_globals={'CLOUD_DEMO': True}, run_name='__main__')
