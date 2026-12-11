# What a run can read

`specs/harness.md`, R2 and D6: no run may read a copy of the unsplit tests or an earlier run. The
common settings of the four conditions deny reading the folders where such copies live
(`specs/conditions.md`, R4; deviation 1). This folder holds the search those folders rest on.

- `search.sh`: the command, with its scope and fingerprints in its header. It searches every
  folder a sandboxed `Bash` command can read and the user's programs write.
- `matches.txt`: its output, exactly, on 11 December 2026 between 13:53 and 14:09 (Madrid), before
  the first row: one line per folder holding a match, with the number of files; the user's name is
  written `*`. The output of 7 December, between 21:28 and 21:47, is in the history (`39747ab`).
  Against it, no folder is new. The session transcripts hold one file more, and the temporary
  folders fewer: Claude Code's scratch folders hold none. The match
  under `lex-imperfecta/process` is `search.sh` itself, which holds the fingerprints.

Every match lies under a denied path, or in `/private/tmp/claude-<uid>`, which the harness empties
before each attempt (R4.8):

| Matches in | Denied by |
|---|---|
| `/Users/*/.claude/` (session transcripts, file history) | `/Users/*/.claude` |
| `/Users/*/Documents/NGI/` (the repository, esTS, its export, the review packages) | `/Users/*/Documents` |
| `/Users/*/Downloads/` | `/Users/*/Downloads` |
| `/private/var/folders/<a>/<b>/T/` (old pytest folders, review packages) | `/private/var/folders/*/*/T` |
| `/private/tmp/claude-<uid>/` (Claude Code's scratch folders) | emptied by R4.8 |

An earlier search the same morning, of the user's folder only, also found a copy in a browser's
cache, under `Library/Caches`; the cache had dropped it by the evening. `Library/Caches` stays
denied. The search is to be run again before the pilot, and before the first row.
