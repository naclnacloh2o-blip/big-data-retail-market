#!/usr/bin/env python3
"""Organize crawl artifacts as data/<source>/<YYYY-MM-DD>/<batch>.

The default mode only prints a plan. ``--apply`` renames each artifact on the
same filesystem, then creates a relative compatibility symlink at its old path.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path


HERE = Path(__file__).resolve().parent
DEFAULT_DATA = HERE.parents[1] / "data"
DATE_TOKEN = re.compile(r"(?<!\d)(20\d{2})(\d{2})(\d{2})(?!\d)")
RUN_TOKEN = re.compile(r"^(20\d{2})(\d{2})(\d{2})T\d{6,}Z?$")
SKIP_NAMES = {"_tong_hop", "reusable_crawler"}


@dataclass(frozen=True)
class Move:
    source: Path
    destination: Path

    def payload(self, data_root: Path) -> dict[str, str]:
        return {
            "source": str(self.source.relative_to(data_root)),
            "destination": str(self.destination.relative_to(data_root)),
        }


def formatted_date(match: re.Match[str]) -> str:
    return "-".join(match.groups())


def dated_name(name: str) -> str | None:
    match = DATE_TOKEN.search(name)
    return formatted_date(match) if match else None


def planned_moves(data_root: Path) -> list[Move]:
    moves: list[Move] = []
    for source_root in sorted(path for path in data_root.iterdir() if path.is_dir() and not path.is_symlink()):
        # Daily databases become the canonical file for their date.
        daily = source_root / "daily"
        if daily.is_dir() and not daily.is_symlink():
            for database in sorted(path for path in daily.glob("20??-??-??.sqlite3") if not path.is_symlink()):
                moves.append(Move(database, source_root / database.stem / "daily.sqlite3"))

        # Historical run IDs keep every capture in a separate batch directory.
        history = source_root / "history"
        if history.is_dir() and not history.is_symlink():
            for run in sorted(path for path in history.iterdir() if path.is_dir() and not path.is_symlink()):
                match = RUN_TOKEN.match(run.name)
                if match:
                    moves.append(Move(run, source_root / formatted_date(match) / "history" / run.name))

        for child in sorted(source_root.iterdir()):
            if child.name in SKIP_NAMES | {"daily", "history"} or child.is_symlink():
                continue
            if child.name[:4].isdigit() and re.fullmatch(r"20\d{2}-\d{2}-\d{2}", child.name):
                continue  # already organized
            date = dated_name(child.name)
            if date:
                moves.append(Move(child, source_root / date / child.name))
    return moves


def validate(moves: list[Move], data_root: Path) -> None:
    destinations: set[Path] = set()
    root = data_root.resolve()
    for move in moves:
        if move.destination in destinations:
            raise ValueError(f"duplicate destination: {move.destination}")
        destinations.add(move.destination)
        if not move.source.exists() or move.source.is_symlink():
            raise ValueError(f"source is unavailable: {move.source}")
        if move.destination.exists() or move.destination.is_symlink():
            raise ValueError(f"destination already exists: {move.destination}")
        if root not in move.source.resolve().parents or root not in move.destination.resolve().parents:
            raise ValueError("move escapes the data root")


def apply_moves(moves: list[Move], data_root: Path) -> None:
    validate(moves, data_root)
    completed: list[Move] = []
    try:
        for move in moves:
            move.destination.parent.mkdir(parents=True, exist_ok=True)
            move.source.rename(move.destination)
            completed.append(move)
            relative_target = os.path.relpath(move.destination, start=move.source.parent)
            move.source.symlink_to(relative_target, target_is_directory=move.destination.is_dir())
    except Exception:
        # Roll back only the moves completed by this invocation.
        for move in reversed(completed):
            if move.source.is_symlink():
                move.source.unlink()
            move.source.parent.mkdir(parents=True, exist_ok=True)
            move.destination.rename(move.source)
        raise


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Sắp xếp data theo nguồn rồi theo ngày")
    result.add_argument("--data-root", type=Path, default=DEFAULT_DATA)
    result.add_argument("--apply", action="store_true", help="thực hiện kế hoạch; mặc định chỉ xem")
    return result


def main() -> None:
    args = parser().parse_args()
    data_root = args.data_root.resolve()
    if not data_root.is_dir():
        raise SystemExit(f"data root không tồn tại: {data_root}")
    moves = planned_moves(data_root)
    if args.apply:
        apply_moves(moves, data_root)
    print(json.dumps({"mode": "apply" if args.apply else "plan", "moves": [move.payload(data_root) for move in moves]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
