import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Run against a throwaway copy of the database, with the background
# refresh off, before any app module is imported.
_tmp = tempfile.mkdtemp()
shutil.copy(ROOT / "matches.db", Path(_tmp) / "matches.db")
os.environ["MATCHES_DB"] = str(Path(_tmp) / "matches.db")
os.environ["REFRESH_ON_START"] = "0"

os.chdir(ROOT)  # predict.py and db.py use paths relative to the repo
sys.path.insert(0, str(ROOT))
