from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

import organize_data


class OrganizeDataTests(unittest.TestCase):
    def test_plans_known_layout_and_ignores_indexes_and_unknown_folders(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "shop"
            (source / "daily").mkdir(parents=True)
            (source / "daily/2026-11-04.sqlite3").touch()
            (source / "history/20261031T085606472463Z").mkdir(parents=True)
            (source / "live_shop_20261103/raw").mkdir(parents=True)
            (source / "_tong_hop/raw").mkdir(parents=True)
            (source / "reusable_crawler").mkdir()

            moves = organize_data.planned_moves(root)
            pairs = {(move.source.relative_to(root), move.destination.relative_to(root)) for move in moves}
            self.assertEqual(pairs, {
                (Path("shop/daily/2026-11-04.sqlite3"), Path("shop/2026-11-04/daily.sqlite3")),
                (Path("shop/history/20261031T085606472463Z"), Path("shop/2026-10-31/history/20261031T085606472463Z")),
                (Path("shop/live_shop_20261103"), Path("shop/2026-11-03/live_shop_20261103")),
            })

    def test_apply_preserves_inode_and_old_path_with_relative_symlink(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            old = root / "shop/live_shop_20261103/raw/page.html.gz"
            old.parent.mkdir(parents=True)
            old.write_bytes(b"html")
            alias = root / "alias.html.gz"
            os.link(old, alias)
            inode = old.stat().st_ino

            moves = organize_data.planned_moves(root)
            organize_data.apply_moves(moves, root)

            compatibility = root / "shop/live_shop_20261103"
            new = root / "shop/2026-11-03/live_shop_20261103/raw/page.html.gz"
            self.assertTrue(compatibility.is_symlink())
            self.assertFalse(os.readlink(compatibility).startswith("/"))
            self.assertEqual((new.stat().st_ino, alias.stat().st_ino), (inode, inode))
            self.assertEqual(old.read_bytes(), b"html")
            self.assertEqual(organize_data.planned_moves(root), [])

    def test_refuses_destination_collision_before_moving_anything(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            old = root / "shop/daily/2026-11-04.sqlite3"
            destination = root / "shop/2026-11-04/daily.sqlite3"
            old.parent.mkdir(parents=True)
            destination.parent.mkdir(parents=True)
            old.write_text("old")
            destination.write_text("existing")

            moves = organize_data.planned_moves(root)
            with self.assertRaisesRegex(ValueError, "destination already exists"):
                organize_data.apply_moves(moves, root)
            self.assertEqual(old.read_text(), "old")
            self.assertEqual(destination.read_text(), "existing")


if __name__ == "__main__":
    unittest.main()
