#!/usr/bin/env python3
"""Where Claude Code keeps its config: one answer for the scripts that read the brain pointer.

  claude_dir()       CLAUDE_CONFIG_DIR when set, else ~/.claude (the user's home, as Claude Code finds it)
  claude_dir(home)   <home>/.claude: a home given on purpose (--home, PM_BRAIN_HOME, tests) wins
  home_folder()      USERPROFILE first on Windows, HOME first elsewhere (brain-config.ts homeOf)
  pointer_files()    where to read the pm-brain.json pointer make_config.py --register writes:
                     claude_dir(PM_BRAIN_HOME), then ~/.claude, where a pointer from before
                     CLAUDE_CONFIG_DIR was read still sits (core/mods/shared/brain-config.ts
                     pointerFiles, same order)

Imported by ship.py, deslop.py, artifact_gate.py, gates.py, install.py, uninstall.py and make_config.py.
Plain Python 3, standard library only.
"""
import os
import pathlib

POINTER_NAME = "pm-brain.json"


def claude_dir(home=None) -> pathlib.Path:
    if home:
        return pathlib.Path(home).expanduser() / ".claude"
    cfg = os.environ.get("CLAUDE_CONFIG_DIR")
    if cfg:
        return pathlib.Path(cfg).expanduser()
    return home_folder() / ".claude"


def home_folder() -> pathlib.Path:
    for var in (("USERPROFILE", "HOME") if os.name == "nt" else ("HOME", "USERPROFILE")):
        if os.environ.get(var):
            return pathlib.Path(os.environ[var])
    return pathlib.Path.home()


def pointer_files(home=None) -> list:
    """The pm-brain.json pointers to try, in order, no duplicates: claude_dir(home or
    PM_BRAIN_HOME), then <home folder>/.claude/pm-brain.json for an install made before
    CLAUDE_CONFIG_DIR was read."""
    out = []
    for p in (claude_dir(home or os.environ.get("PM_BRAIN_HOME") or None) / POINTER_NAME,
              home_folder() / ".claude" / POINTER_NAME):
        if not any(os.path.normcase(str(p)) == os.path.normcase(str(o)) for o in out):
            out.append(p)
    return out


def read_pointer(home=None):
    """The brainConfig the first readable pointer names, resolved, when that file exists; else None."""
    import json
    for ptr in pointer_files(home):
        try:
            p = pathlib.Path(json.loads(ptr.read_text("utf-8-sig")).get("brainConfig", ""))
            if str(p) not in ("", ".") and p.is_file():
                return p.resolve()
        except (OSError, ValueError, AttributeError):
            pass
    return None


if __name__ == "__main__":
    print(claude_dir())
