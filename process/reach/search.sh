#!/bin/sh
# The search for copies of the unsplit tests that a run could read (specs/harness.md, R2; D6).
# It looks for four fingerprints of the human tests and their data, which only an unsplit copy holds:
# the name of a test the split moves out whole, two header lines of the stress table and of WORDS,
# and a row of the table with its stress column. It prints one line per folder that holds a match,
# with the user's folder written /Users/*, and the number of files in it.
#
#     sh process/reach/search.sh > process/reach/matches.txt
#
# Scope: every folder a sandboxed Bash command can read and the user's programs write: /Users (every
# user's folder and /Users/Shared), /private/tmp, /private/var/tmp, /private/var/folders, /opt,
# /usr/local and /Library. Not searched: the read-only system volume (/System, /usr but /usr/local,
# /bin, /sbin), which no program of the user writes, and /nix, a store of installed packages.
# Binary files are skipped (grep -I), and so are FIFOs, sockets and devices (-D skip), which would
# block the search; folders the user cannot read are skipped.
LC_ALL=C grep -rlI -D skip \
  -e 'test_single_analysis_cache' \
  -e 'with syllables and the stressed syllable' \
  -e 'stressed syllables; checked by hand' \
  -e "$(printf 'acuerdo\ta-cuer-do\t1')" \
  /Users /private/tmp /private/var/tmp /private/var/folders /opt /usr/local /Library 2>/dev/null \
| sed -E 's#^/Users/[^/]+/#/Users/*/#; s#^/System/Volumes/Data##; s#-Users-[^-/]+-#-Users-*-#g' \
| awk -F/ '{ n = (NF > 7 ? 7 : NF - 1); d = ""; for (i = 2; i <= n; i++) d = d "/" $i; print d }' \
| sort | uniq -c
