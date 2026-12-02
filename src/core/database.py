import sqlite3
from pathlib import Path

from core.models import Album, Photo, Camera, Lens

DB_PATH = Path("photo_archive.sqlite3")

DDL = """
CREATE TABLE IF NOT EXISTS albums (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    note        TEXT DEFAULT '',
    rating      INTEGER DEFAULT 0,
    color_mark  TEXT DEFAULT '',
    created_at  TEXT NOT NULL,
    reminder_at TEXT
);

CREATE TABLE IF NOT EXISTS cameras (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    brand TEXT NOT NULL,
    model TEXT NOT NULL,
    UNIQUE (brand, model)
);

CREATE TABLE IF NOT EXISTS lenses (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    brand TEXT NOT NULL,
    model TEXT NOT NULL,
    UNIQUE (brand, model)
);

CREATE TABLE IF NOT EXISTS photos (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    album_id     INTEGER NOT NULL REFERENCES albums(id) ON DELETE CASCADE,
    file_path    TEXT NOT NULL,
    file_hash    TEXT NOT NULL UNIQUE,   -- дедупликация
    format       TEXT NOT NULL,
    shot_at      TEXT,
    iso          INTEGER,
    shutter      REAL,
    aperture     REAL,
    focal_length REAL,
    camera_id    INTEGER REFERENCES cameras(id),
    lens_id      INTEGER REFERENCES lenses(id)
);

CREATE INDEX IF NOT EXISTS idx_photos_album ON photos(album_id);
CREATE INDEX IF NOT EXISTS idx_photos_camera ON photos(camera_id);
"""


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(DDL)
    return conn


# ---------- репозиторий ----------

def insert_album(conn: sqlite3.Connection, album: Album) -> int:
    cur = conn.execute(
        "INSERT INTO albums (title, note, rating, color_mark, created_at, reminder_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            album.title,
            album.note,
            album.rating,
            album.color_mark,
            album.created_at.isoformat(),
            album.reminder_at.isoformat() if album.reminder_at else None,
        ),
    )
    conn.commit()
    album.id = cur.lastrowid
    return album.id


def get_or_create_camera(conn: sqlite3.Connection, brand: str, model: str) -> int | None:
    if not brand and not model:
        return None
    conn.execute(
        "INSERT OR IGNORE INTO cameras (brand, model) VALUES (?, ?)",
        (brand, model),
    )
    row = conn.execute(
        "SELECT id FROM cameras WHERE brand=? AND model=?", (brand, model)
    ).fetchone()
    conn.commit()
    return row["id"]


def get_or_create_lens(conn: sqlite3.Connection, brand: str, model: str) -> int | None:
    if not brand and not model:
        return None
    conn.execute(
        "INSERT OR IGNORE INTO lenses (brand, model) VALUES (?, ?)",
        (brand, model),
    )
    row = conn.execute(
        "SELECT id FROM lenses WHERE brand=? AND model=?", (brand, model)
    ).fetchone()
    conn.commit()
    return row["id"]


def photo_exists(conn: sqlite3.Connection, file_hash: str) -> bool:
    row = conn.execute("SELECT 1 FROM photos WHERE file_hash=?", (file_hash,)).fetchone()
    return row is not None


def insert_photo(conn: sqlite3.Connection, photo: Photo) -> int | None:
    """Возвращает id вставленной строки или None, если дубликат."""
    if photo_exists(conn, photo.file_hash):
        return None
    cur = conn.execute(
        "INSERT INTO photos "
        "(album_id, file_path, file_hash, format, shot_at, iso, shutter, aperture, "
        " focal_length, camera_id, lens_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            photo.album_id,
            str(photo.file_path),
            photo.file_hash,
            photo.format,
            photo.shot_at.isoformat() if photo.shot_at else None,
            photo.iso,
            photo.shutter,
            photo.aperture,
            photo.focal_length,
            photo.camera_id,
            photo.lens_id,
        ),
    )
    conn.commit()
    photo.id = cur.lastrowid
    return photo.id
