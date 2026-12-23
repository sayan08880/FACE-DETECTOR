import sqlite3

from sqlalchemy import inspect, select

from backend import database
from backend.models import DetectionResult, db
from conftest import needs_model, post_image, sample_bytes


def test_migrations_create_schema(app):
    with app.app_context():
        tables = inspect(db.engine).get_table_names()
        assert {"detection_history", "detection_results", "alembic_version"} <= set(tables)
        assert database.is_healthy()


def test_models_match_migrations(app):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    with app.app_context(), db.engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), db.metadata) == []


@needs_model
def test_history_is_saved_without_image_data(client, app):
    record_id = post_image(client, sample_bytes("zidane.jpg"), "../../evil name.jpg").get_json()["detection_id"]
    detail = client.get(f"/api/history/{record_id}").get_json()["detection"]
    assert detail["image_filename"] == "evil_name.jpg"
    assert len(detail["faces"]) == detail["total_faces"] >= 2
    with sqlite3.connect(app.config["DATABASE_PATH"]) as raw:
        for table in ("detection_history", "detection_results"):
            for row in raw.execute(f"SELECT * FROM {table}"):
                assert not any(isinstance(v, bytes) or (isinstance(v, str) and len(v) > 300) for v in row)


@needs_model
def test_delete_cascades(client, app):
    first = post_image(client, sample_bytes("zidane.jpg")).get_json()["detection_id"]
    post_image(client, sample_bytes("bus.jpg"))
    assert client.delete(f"/api/history/{first}").status_code == 200
    assert client.get(f"/api/history/{first}").status_code == 404
    with app.app_context():
        assert db.session.scalars(select(DetectionResult).where(DetectionResult.detection_id == first)).all() == []
    assert client.delete("/api/history").status_code == 400
    assert client.get("/api/history").get_json()["total"] == 1
    assert client.delete("/api/history", json={"confirm": True}).get_json()["deleted"] == 1
    with app.app_context():
        assert db.session.scalars(select(DetectionResult)).all() == []
