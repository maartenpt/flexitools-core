"""A tool's own folder (``~/.flexitools/TOOL``, or ``$TOOL_HOME``) and its config.json: where its catalog additions, models and preferences live.

    home = Home("flexocr")
    home.dir()                 # ~/.flexitools/flexocr  or  $FLEXOCR_HOME
    home.config()              # the parsed config.json ({} when there is none)
    home.set("prefer", {...})  # written back
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from . import environments


class Home:
    def __init__(self, tool: str):
        self.tool = tool
        environments.record(tool)          # where this tool runs, for `flexitools install wrapper` and `list`

    def dir(self) -> Path:
        """$TOOL_HOME; else the folder an earlier version already made (~/.TOOL), so nothing installed breaks; else ~/.flexitools/TOOL."""
        env = os.environ.get(f"{self.tool.upper()}_HOME")
        if env:
            return Path(env)
        legacy = Path.home() / f".{self.tool}"
        new = Path.home() / ".flexitools" / self.tool
        return legacy if legacy.is_dir() and not new.exists() else new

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
