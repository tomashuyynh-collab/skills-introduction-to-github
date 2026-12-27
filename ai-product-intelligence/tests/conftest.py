from pathlib import Path

import pytest

from apintel.config import PROJECT_ROOT, load_config


@pytest.fixture
def cfg(tmp_path: Path):
    """Real config files, but database and reports go to a temp dir."""
    c = load_config(root=PROJECT_ROOT)
    c.settings = dict(c.settings)
    c.settings["database_path"] = str(tmp_path / "test.db")
    c.settings["reports_dir"] = str(tmp_path / "reports")
    return c
