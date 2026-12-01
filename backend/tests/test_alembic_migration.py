"""Tests verifying Alembic migration upgrade/downgrade and MySQL InnoDB DDL compilation."""

from pathlib import Path

from alembic.config import Config
from sqlalchemy.dialects import mysql
from sqlalchemy.schema import CreateTable

from alembic import command
from app.models import Base


def test_alembic_upgrade_and_downgrade(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "alembic_test.db"
    sync_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", sync_url)
    monkeypatch.setenv("DATABASE_URL_SYNC", sync_url)

    from app.core.config import get_settings

    get_settings.cache_clear()

    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    get_settings.cache_clear()


def test_mysql_innodb_ddl_compilation() -> None:
    dialect = mysql.dialect()
    compiled_tables = []
    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=dialect))
        assert "ENGINE=InnoDB" in ddl
        assert "utf8mb4" in ddl
        compiled_tables.append(table.name)

    assert len(compiled_tables) == 82
