"""Create generated files only under MO2's current profile."""

import os
import tempfile
from pathlib import Path


def write_generated(profile: Path, relative: Path, data: bytes) -> Path:
    folder = profile.resolve() / "basic_games_generated"
    output = folder / relative
    if not profile.is_dir() or not output.resolve().is_relative_to(profile.resolve()):
        raise ValueError("Unsafe or missing MO2 profile")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as temp:
        try:
            temp.write(data)
            temp.close()
            os.replace(temp.name, output)
        finally:
            temp.close()
            Path(temp.name).unlink(missing_ok=True)
    return output
