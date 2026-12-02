from pathlib import Path

from .database import DB_PATH

db_path = Path(DB_PATH)
if db_path.exists():
    db_path.unlink()
    print(f"Database '{db_path}' has been successfully deleted.")
else:
    print(f"Database '{db_path}' does not exist.")
