import os
import shutil
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

def cleanup_path(target_path: Path | str) -> None:
    """Safely remove a file or directory without raising unhandled errors."""
    try:
        path = Path(target_path)
        if not path.exists():
            return
        if path.is_file():
            path.unlink(missing_ok=True)
            logger.info(f"Cleaned up file: {path}")
        elif path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
            logger.info(f"Cleaned up directory: {path}")
    except Exception as e:
        logger.warning(f"Error during cleanup of {target_path}: {e}")
