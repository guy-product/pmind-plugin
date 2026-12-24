# Local folders

Folders on this machine the brain reads in place and never commits: competitor clones, site mirrors, downloads, an exported docs folder, any repo.

## The list

- The list lives in `local/folders.md`. `local/` is gitignored, so the list and every path in it stay on this machine
- One line per folder: `- <label>: <absolute path> | <what is in it>`
- A missing `local/folders.md` means no local folders; nothing fails
- A new folder is one line in that file, picked up the next session with no other edit
- Competitor copies (clones, site mirrors, screenshots folders): label `competitors` for one folder with a subfolder per competitor slug, or `competitors-<slug>` for one competitor. The `competitors` skill reads them (A.2a); this list is their only setting
- A blank copy to start from: [`core/installer/local-folders.example.md`](../installer/local-folders.example.md)

## Reading

- Lookups: search the brain first, then the listed folders whose label or description fits the ask, then a connector
- Search each listed folder by its absolute path. Grep skips gitignored files, so a folder linked under `local/` is not found by a search of the brain
- Read only. Never edit, commit, pull, push, stash or reset in a listed folder unless the owner asks for that folder by name
- Cite a local file as `local:<label>/<path inside the folder>`, never by its absolute path

## What may enter the brain

- Never copy a local file, or a part of one, into a tracked file unless the owner asks
- On the owner's ask: a short capture in `source/` or a fact in `knowledge/`, cited as above; the file itself stays where it is
- Before a copy leaves the machine, `bash core/scripts/selftest.sh --share` fails on an absolute home path, so a pasted local path is caught
