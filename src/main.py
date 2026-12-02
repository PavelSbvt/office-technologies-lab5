import hashlib
import sys
from pathlib import Path

import core.database as db
from PyQt6.QtWidgets import QApplication
from core.image_processing import parse_exif
from core.models import Album, Photo

from gui.main_window import MainWindow


def file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def import_album(conn, title: str, folder: Path, note: str = "") -> None:
    album = Album(title=title, note=note)
    album_id = db.insert_album(conn, album)
    print(f"Создан альбом #{album_id}: {title}")

    files = [p for p in folder.iterdir() if p.is_file()]
    for path in files:
        h = file_hash(path)
        meta = parse_exif(path)

        camera_id = db.get_or_create_camera(
            conn,
            meta.get("camera_brand", ""),
            meta.get("camera_model", ""),
        )
        lens_id = db.get_or_create_lens(
            conn,
            meta.get("lens_brand", ""),
            meta.get("lens_model", ""),
        )

        photo = Photo(
            album_id=album_id,
            file_path=path,
            file_hash=h,
            format=path.suffix.lower().lstrip("."),
            shot_at=meta.get("shot_at"),
            iso=meta.get("iso"),
            shutter=meta.get("shutter"),
            aperture=meta.get("aperture"),
            focal_length=meta.get("focal_length"),
            camera_id=camera_id,
            lens_id=lens_id,
        )
        pid = db.insert_photo(conn, photo)
        status = "добавлено" if pid else "дубликат, пропущено"
        print(f"  {path.name}: {status}")


if __name__ == "__main__":
    conn = db.connect()
    import_album(conn, "Тестовый альбом", Path("photos"))
    conn.close()

    # app = QApplication(sys.argv)
    #
    # window = MainWindow()
    # window.show()
    #
    # sys.exit(app.exec())
