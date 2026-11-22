"""A tool's own folder (``~/.TOOL``, or ``$TOOL_HOME``) and its config.json: where its catalog additions, models and preferences live.

    home = Home("flexocr")
    home.dir()                 # ~/.flexocr  or  $FLEXOCR_HOME
    home.config()              # the parsed config.json ({} when there is none)
    home.set("prefer", {...})  # written back
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


class Home:
    def __init__(self, tool: str):
        self.tool = tool

    def dir(self) -> Path:
        return Path(os.environ.get(f"{self.tool.upper()}_HOME", Path.home() / f".{self.tool}"))

    def config_file(self) -> Path:
        return self.dir() / "config.json"

    def config(self) -> dict:
        p = self.config_file()
        try:
            return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
        except (OSError, ValueError):
            return {}

    def get(self, key: str, default: Any = None) -> Any:
        return self.config().get(key, default)

    def set(self, key: str, value: Any) -> None:
        c = self.config()
        c[key] = value
        self.dir().mkdir(parents=True, exist_ok=True)
        self.config_file().write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
