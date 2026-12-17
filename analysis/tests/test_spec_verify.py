"""Tests of specs/review_packages.md for analysis/review_packages.py, the `verify` command: R12 and `verify` in detail (items 1-3), R1 and R2
as they apply to it (exit 2, nothing written and nothing on stdout on an uncommitted change under `analysis/` or in the schedule, a root out
of place, an output that exists, a lock that does not hold, a missing or unparsable input), I1 (nothing in the kept root, the review root or
the repository changes; only `verification.json` is added to the key root), I3 (the same inputs give the same `verification.json`) and check 7
of section 8 ("join and verify refused before both"; "`verify` detects a changed key").
Test first: written from the record and the interface skeleton, before any implementation. Every test builds its own synthetic world under
tmp_path (verify_builders.py: a committed temporary study repository whose record's status line holds the draw's and then the key's SHA-256,
later commits, a key root, a review root and a kept root with an index, both passes' packages with forms, manifests and hand-written locks
that hold); the command line runs with HOME moved to a temporary folder. The rich world (the default one) is built and run once per session
and only read; every other world is built by the test that uses it. The expected outputs are computed in verify_builders.py from the
record's words (R3's permutations, R4's selection by `ref_select`, the shuffle of a fixed private seed), never by the module under test; the
guard checks that reference against the module's `select`.

Tests of a result that must exist fail on the skeleton by reading it (a missing `verification.json`, an empty dict, a path that is not the
output's); a refusal test fails because the skeleton exits 0 or raises nothing. A test of a value that the skeleton returns by accident
(None, nothing on stdout) is paired with a positive assertion first.
"""
from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

import packages_builders as B
import packages_data as PD
import verify_builders as V
from packages_builders import M, template_repo  # noqa: F401  (fixtures)

REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "review_packages.md"))
SCHED = B.marked_rows()
PERMS = B.expected_permutations(SCHED)
SHA64 = re.compile(r"[0-9a-f]{64}")
COMMIT40 = re.compile(r"[0-9a-f]{40}")


def norm(text: str) -> str:
    return " ".join(text.split())


# ------------------------------------------------------------------------------------------ the worlds
@pytest.fixture(scope="session")
def vtemplate(tmp_path_factory) -> Path:
    """A committed study repository holding the record and the marked schedule, never modified: tests work on copies."""
    return V.template_repo_for_verify(tmp_path_factory.mktemp("verify_study") / "repo")


def mk(tmp_path, template, **kw) -> V.VerifyWorld:
    return V.make_verify_world(tmp_path, template, **kw)


def run_world(w):
    """Runs `verify` through the function; returns (result or None, the exception or None)."""
    try:
        return w.M.verify(w.setup()), None
    except Exception as exc:  # noqa: BLE001  (a test reports it)
        return None, exc


@pytest.fixture(scope="session")
def rich(tmp_path_factory, vtemplate):
    """The default world, built and run once through the function; the tests only read it."""
    w = mk(tmp_path_factory.mktemp("verify_rich"), vtemplate)
    before = w.state()
    done, error = run_world(w)
    return SimpleNamespace(w=w, before=before, after=w.state(), done=done, error=error)


@pytest.fixture(scope="session")
def rich_cli(tmp_path_factory, vtemplate):
    """The default world, run once through the command line."""
    w = mk(tmp_path_factory.mktemp("verify_rich_cli"), vtemplate)
    before = w.state()
    proc = w.cli_verify()
    return SimpleNamespace(w=w, before=before, after=w.state(), proc=proc)


def built(r):
    """The run succeeded: no exception, the output's path returned, verification.json written."""
    assert r.error is None, f"verify raised {r.error!r}"
    path, digest, counts = r.done
    assert Path(path) == r.w.out_path(), f"verify returned the path {path!r}, not the output's"
    assert r.w.out_path().is_file(), "verification.json was not written"
    return r


def written(w) -> bytes:
    assert w.out_path().is_file(), "verification.json was not written"
    return w.out_path().read_bytes()


def result_of(r) -> dict:
    return json.loads(written(built(r).w).decode("utf-8"))


# ------------------------------------------------------------------------------------------ reading a refusal
def clean(text: str, w) -> str:
    """A message without the world's paths (they hold the test's name)."""
    for path in sorted({str(w.tmp), str(w.tmp.resolve())}, key=len, reverse=True):
        text = text.replace(path, "<tmp>")
    return text


def named_checks(text: str) -> set[str]:
    """The checks a message names: their words, not `draw.json` or a path."""
    return {c for c in V.CHECKS if re.search(rf"(?<![\w./-]){c}(?![\w-]|\.json|\.csv)", text)}


def leaks_in(w, text: str) -> list[str]:
    """What no refusal may name: the private seed, an opaque id, an attempt key, a row or a block of the (marked) schedule."""
    found = [s for s in w.secrets() if s in text]
    if B.REFUSAL_NAMES_ROW.search(text):
        found.append("a row")
    if B.REFUSAL_NAMES_BLOCK.search(text):
        found.append("a block")
    if B.KEY_MARK in text:
        found.append("an attempt key")
    return found


def assert_refused(w, failed: set | None = None, cli: bool = True):
    """The function refuses (naming exactly the `failed` checks when given), the command line exits 2 with nothing on stdout, and
    nothing is written or changed by either; no refusal names a row, a block, an id, an attempt key or the seed."""
    before = w.state()
    with pytest.raises(w.M.Refused) as info:
        w.M.verify(w.setup())
    message = clean(str(info.value), w)
    assert not leaks_in(w, message), f"the refusal names {leaks_in(w, message)}: {message!r}"
    if failed is not None:
        assert named_checks(message) == failed, f"the refusal names {named_checks(message)}, not {failed}: {message!r}"
    assert w.state() == before, "the function changed something while refusing"
    if cli:
        proc = w.cli_verify()
        assert proc.returncode == 2 and proc.stdout == "", (proc.returncode, proc.stdout, proc.stderr)
        err = clean(proc.stderr, w)
        assert err.strip() != "" and not leaks_in(w, err), err
        if failed is not None:
            assert named_checks(err) == failed, f"the command names {named_checks(err)}, not {failed}: {err!r}"
        assert w.state() == before, "the command changed something while refusing"


# ------------------------------------------------------------------------------------------ the guard
def test_verify_data_matches_the_spec(M, vtemplate, tmp_path):
    text = norm(SPEC.read_text(encoding="utf-8"))
    missing = [t for t in V.SPEC_TEXTS if norm(t) not in text]
    assert not missing, f"the record lacks {len(missing)} text(s): {missing[0]!r}"
    # the names the skeleton fixes are the record's
    assert M.VERIFICATION == V.VERIFICATION and tuple(M.CHECKS) == V.CHECKS
    assert (M.KEY, M.DRAW, M.INDEX, M.SPEC) == (PD.KEY, PD.DRAW, PD.INDEX, PD.SPEC)
    # the world's reference is the record's: the locks hold, the commitment is in the status line, and `select` of the module, run on the
    # world's draw and index, takes, excludes and counts what the reference does and orders it as the shuffle of its own seed
    w = mk(tmp_path, vtemplate)
    for n in (1, 2):
        assert w.M.lock_holds(w.setup(), n) is None
    assert w.key_sha in B.ref_status_line(B.git(w.repo, "show", f"HEAD:{PD.SPEC}"))
    assert w.key_sha not in B.ref_status_line(B.git(w.repo, "show", f"{w.c_draw}:{PD.SPEC}"))
    assert w.c_lock1 in B.git(w.repo, "rev-list", "--ancestry-path", f"{w.c_key}..HEAD").split()      # lock 1 descends from it
    check = tmp_path / "select-key"
    check.mkdir()
    shutil.copy(w.draw_path(), check / PD.DRAW)
    w.M.select(w.setup(key_root=check))
    made = json.loads((check / PD.KEY).read_text(encoding="utf-8"))
    fields = ("row", "block", "condition", "attempt", "selection", "replaces")
    by_position = sorted(made["items"], key=lambda i: i["position"])
    assert made["excluded"] == w.res["excluded"] and made["fractions"] == w.res["fractions"]
    assert sorted(tuple(str(i[f]) for f in fields) for i in made["items"]) == \
        sorted(tuple(str(t[f]) for f in fields) for t in w.res["taken"])
    assert [i["row"] for i in by_position] == [t["row"] for t in B.shuffled(w.res["taken"], made["seed"])]
    # the variants of this file make each check fail alone, and the refusals of `select` among them
    assert {next(iter(f)) for _, f in VARIANTS.values() if len(f) == 1} == set(V.CHECKS) and len(VARIANTS) >= 60
    assert made["index_sha256"] == V.sha(w.disk_index()) == w.key_obj["index_sha256"]
    assert made["draw_sha256"] == V.sha(w.disk_draw()) == w.key_obj["draw_sha256"]


# ============================================================================================== the result
def test_verify_returns_the_path_the_digest_and_the_count(rich):
    built(rich)
    path, digest, counts = rich.done
    assert Path(path) == rich.w.key / "verification.json"
    assert digest == V.sha(written(rich.w))
    assert counts == {"items": len(rich.w.items)} and len(rich.w.items) == 16


def test_verification_json_is_exactly_what_the_record_says(rich):
    built(rich)
    assert written(rich.w) == rich.w.expected_bytes()


def test_verification_json_is_written_as_draw_json_is(rich):
    data = written(built(rich).w)
    obj = json.loads(data.decode("utf-8"))
    assert data == (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    assert data.endswith(b"}\n") and not data.endswith(b"\n\n") and b'\n  "checks": {\n    "commitment": true' in data


def test_verification_json_has_exactly_the_keys_of_the_record(rich):
    obj = result_of(rich)
    assert tuple(sorted(obj)) == V.RESULT_KEYS


def test_verification_seed_is_the_private_seed_of_the_key(rich):
    obj = result_of(rich)
    assert obj["seed"] == rich.w.seed and SHA64.fullmatch(obj["seed"])


def test_verification_hashes_are_those_of_the_files_read(rich):
    obj = result_of(rich)
    w = rich.w
    assert obj["key_sha256"] == V.sha(w.disk_key()) == w.key_sha
    assert obj["draw_sha256"] == V.sha(w.disk_draw())
    assert obj["index_sha256"] == V.sha(w.disk_index())


def test_verification_commitment_commit_is_the_commit_that_holds_the_commitment(rich):
    obj = result_of(rich)
    w = rich.w
    assert COMMIT40.fullmatch(obj["commitment_commit"])
    assert obj["commitment_commit"] == w.c_key
    assert obj["commitment_commit"] not in (w.c_draw, w.c_lock1, w.c_lock2, w.c_head)


def test_verification_checks_are_the_five_names_all_true(rich):
    obj = result_of(rich)
    assert obj["checks"] == {"commitment": True, "draw": True, "index": True, "selection": True, "order": True}
    assert all(v is True for v in obj["checks"].values())


def test_verification_order_is_by_position_with_the_five_keys_and_no_more(rich):
    obj = result_of(rich)
    order = obj["order"]
    assert [o["position"] for o in order] == list(range(1, 17))
    for entry in order:
        assert tuple(sorted(entry)) == V.ORDER_KEYS, entry
        assert type(entry["position"]) is int and type(entry["row"]) is int and type(entry["block"]) is int
        assert re.fullmatch(r"[0-9a-f]{8}", entry["id"]) and entry["condition"] in V.CONDITIONS


def test_verification_order_gives_no_attempt_selection_or_replacement(rich):
    obj = result_of(rich)
    text = written(rich.w).decode("utf-8")
    for word in ("attempt", "replaces", "excluded", "fractions", "outcomes"):
        assert f'"{word}"' not in text, word
    assert all(a not in text for a in (i["attempt"] for i in rich.w.items))
    assert len({o["id"] for o in obj["order"]}) == 16 and len({o["row"] for o in obj["order"]}) == 16


def test_verification_order_is_the_independent_shuffle_of_the_selection(rich):
    obj = result_of(rich)
    taken = rich.w.res["taken"]
    want = B.shuffled(taken, rich.w.seed)
    assert [(o["row"], o["block"], o["condition"]) for o in obj["order"]] == [(t["row"], t["block"], t["condition"]) for t in want]


def test_verification_order_is_by_position_whatever_the_order_of_the_keys_items(tmp_path, vtemplate):
    def by_id(key):
        key["items"].sort(key=lambda i: i["id"])
        return key
    w = mk(tmp_path, vtemplate, key_edit=by_id)
    assert [i["position"] for i in w.items] != list(range(1, 17))
    r = SimpleNamespace(w=w, done=None, error=None)
    r.done, r.error = run_world(w)
    obj = result_of(r)
    assert [o["position"] for o in obj["order"]] == list(range(1, 17))
    assert obj == w.expected()


def test_verification_json_is_the_function_and_the_command_line_alike(tmp_path, vtemplate):
    a = mk(tmp_path / "a", vtemplate)
    b = mk(tmp_path / "b", vtemplate)
    ra = SimpleNamespace(w=a, done=None, error=None)
    ra.done, ra.error = run_world(a)
    assert built(ra) and written(a) == a.expected_bytes()
    proc = b.cli_verify()
    assert proc.returncode == 0, proc.stderr
    assert written(b) == b.expected_bytes()


# ============================================================================================== the terminal
def test_cli_prints_its_hash_and_the_count_and_nothing_else(rich_cli):
    proc, w = rich_cli.proc, rich_cli.w
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == f"{V.sha(written(w))}\nitems 16\n" and proc.stderr == ""


def test_cli_never_prints_the_seed_an_id_an_attempt_key_a_row_or_a_block(rich_cli):
    proc, w = rich_cli.proc, rich_cli.w
    assert proc.stdout.splitlines() == [V.sha(written(w)), "items 16"]
    out = proc.stdout + proc.stderr
    assert not leaks_in(w, out), leaks_in(w, out)
    for condition in V.CONDITIONS:
        assert condition not in out.replace("items", "")


def test_main_in_process_prints_the_hash_and_the_count(tmp_path, vtemplate, capsys):
    w = mk(tmp_path, vtemplate)
    code = w.M.main(w.argv(), w.setup())
    out = capsys.readouterr()
    assert code == 0, out.err
    assert out.out == f"{V.sha(written(w))}\nitems 16\n" and out.err == ""
    assert written(w) == w.expected_bytes()


def test_main_in_process_counts_the_items_of_a_short_selection(tmp_path, vtemplate, capsys):
    w = mk(tmp_path, vtemplate, scenario="shortfalls of one to four")
    n = len(w.items)
    assert n < 16
    assert w.M.main(w.argv(), w.setup()) == 0
    assert capsys.readouterr().out == f"{V.sha(written(w))}\nitems {n}\n"


# ============================================================================================== I1 and I3
def _unchanged_but_the_output(r):
    before, after = r.before, r.after
    key_after = dict(after["key"])
    assert key_after.pop("verification.json", None) is not None, "verification.json was not added to the key root"
    assert key_after == before["key"], "something else changed in the key root"
    for part in ("review", "kept", "repo", "head", "status", "branches"):
        assert after[part] == before[part], f"{part} changed"


def test_i1_function_adds_only_verification_json_to_the_key_root(rich):
    built(rich)
    _unchanged_but_the_output(rich)


def test_i1_command_adds_only_verification_json_to_the_key_root(rich_cli):
    assert rich_cli.proc.returncode == 0, rich_cli.proc.stderr
    _unchanged_but_the_output(rich_cli)


def test_i1_the_review_root_forms_stay_read_only_and_the_index_stays_as_it_was(rich):
    built(rich)
    w = rich.w
    assert all(w.form(n).stat().st_mode & 0o777 == 0o444 for n in (1, 2))
    assert V.sha(w.disk_index()) == w.expected()["index_sha256"]
    assert rich.after["kept"] == rich.before["kept"] and rich.after["review"] == rich.before["review"]


def test_i3_the_same_inputs_give_the_same_verification_json(tmp_path, vtemplate):
    w = mk(tmp_path, vtemplate)
    r = SimpleNamespace(w=w, done=None, error=None)
    r.done, r.error = run_world(w)
    first = written(built(r).w)
    w.out_path().unlink()
    proc = w.cli_verify()
    assert proc.returncode == 0, proc.stderr
    assert written(w) == first == w.expected_bytes()


# ============================================================================================== worlds that hold
@pytest.mark.parametrize("name", list(B.SCENARIOS))
def test_verify_holds_for_every_scenario_of_the_selection(tmp_path, vtemplate, name):
    w = mk(tmp_path, vtemplate, scenario=name)
    r = SimpleNamespace(w=w, done=None, error=None)
    r.done, r.error = run_world(w)
    built(r)
    assert written(w) == w.expected_bytes()
    assert r.done[2] == {"items": len(w.items)}


def test_verify_holds_when_lock_1_records_the_commit_of_the_commitment_itself(tmp_path, vtemplate):
    w = mk(tmp_path, vtemplate, lock1_at="commitment")
    assert w.c_lock1 == w.c_key
    r = SimpleNamespace(w=w, done=None, error=None)
    r.done, r.error = run_world(w)
    assert result_of(r)["commitment_commit"] == w.c_key


@pytest.mark.parametrize("text", [lambda d: f" Key commitment {d}.", lambda d: f" (`{d}`)", lambda d: f" Key commitment {d}, frozen.",
                                  lambda d: f" [{d}]"], ids=["full stop", "backticks", "comma", "brackets"])
def test_verify_finds_the_digest_as_a_whole_word_next_to_punctuation(tmp_path, vtemplate, text):
    w = mk(tmp_path, vtemplate, status_text=text)
    r = SimpleNamespace(w=w, done=None, error=None)
    r.done, r.error = run_world(w)
    assert result_of(r)["commitment_commit"] == w.c_key


@pytest.mark.parametrize("later", ["removed", "removed and re-added"])
def test_verify_takes_the_first_commit_that_held_the_commitment_even_when_it_was_removed_or_repeated(tmp_path, vtemplate, later):
    w = mk(tmp_path, vtemplate, later=later)
    r = SimpleNamespace(w=w, done=None, error=None)
    r.done, r.error = run_world(w)
    obj = result_of(r)
    assert obj["commitment_commit"] == w.c_key
    assert obj["commitment_commit"] != w.c_head
    assert (w.key_sha in B.ref_status_line(B.git(w.repo, "show", f"HEAD:{PD.SPEC}"))) == (later == "removed and re-added")


def test_verify_ignores_a_pycache_that_is_not_committed(tmp_path, vtemplate):
    def dirty(repo):
        (repo / "analysis" / "__pycache__").mkdir()
        (repo / "analysis" / "__pycache__" / "x.pyc").write_bytes(b"\0")
    w = mk(tmp_path, vtemplate, dirty=dirty)
    r = SimpleNamespace(w=w, done=None, error=None)
    r.done, r.error = run_world(w)
    assert written(built(r).w) == w.expected_bytes()


def test_verify_a_draw_older_than_head_still_holds(tmp_path, vtemplate):
    w = mk(tmp_path, vtemplate)
    draw = json.loads(w.disk_draw().decode("utf-8"))
    assert draw["commit"] != w.c_head and draw["commit"] != w.c_draw
    r = SimpleNamespace(w=w, done=None, error=None)
    r.done, r.error = run_world(w)
    assert written(built(r).w) == w.expected_bytes()


# ============================================================================================== each check failing
def _item_edit(field, fn, idx=0):
    def edit(key):
        key["items"][idx][field] = fn(key["items"][idx][field])
        return key
    return edit


def _key_edit(fn):
    def edit(key):
        fn(key)
        return key
    return edit


def _swap_positions(key):
    a, b = key["items"][0], key["items"][1]
    a["position"], b["position"] = b["position"], a["position"]
    key["items"].sort(key=lambda i: i["position"])
    return key


def _reserve_swap(d):
    perm = d["permutations"]["A"]
    perm[18], perm[19] = perm[19], perm[18]
    return d


def _set_key(k, v):
    def edit(key):
        key[k] = v
        return key
    return edit


def _replace_lines_of(row, outcomes):
    info = next(r for r in SCHED if int(r["row"]) == row)

    def edit(lines):
        kept = [l for l in lines if l["row"] != str(row)]
        return kept + [B.idx_line(row, info["block"], info["position"], info["condition"], n, o) for n, o in enumerate(outcomes, 1)]
    return edit


def _edit_lines(row, fn):
    def edit(lines):
        for l in lines:
            if l["row"] == str(row):
                fn(l)
                return lines
        raise AssertionError("no line")
    return edit


def _wholesale(lines_fn):
    return lambda lines: lines_fn()


PILOT = lambda lines: lines + B.pilot_lines()                                        # noqa: E731
A0, A1, BM0, BM1 = PERMS["A"][0], PERMS["A"][1], PERMS["B-md"][0], PERMS["B-md"][1]

VARIANTS: dict[str, tuple[dict, set]] = {
    # commitment alone
    "the key changed after its commitment (a field no check reads)":
        (dict(key_after=lambda b: b.replace(b'"python": "3.11.6"', b'"python": "3.11.7"')), {"commitment"}),
    "the key given a trailing space after its commitment": (dict(key_after=lambda b: b + b" "), {"commitment"}),
    "the key given one line more after its commitment": (dict(key_after=lambda b: b + b"\n"), {"commitment"}),
    "the commitment committed only after lock 1's commit": (dict(lock1_at="before"), {"commitment"}),
    "lock 1's commit on a branch that does not descend from the commitment": (dict(lock1_at="side"), {"commitment"}),
    "the commitment committed on a branch that is not in HEAD's history": (dict(commit_key="side"), {"commitment"}),
    "the commitment written in the record but not committed": (dict(commit_key="uncommitted"), {"commitment"}),
    "the commitment never written in the record": (dict(commit_key="absent"), {"commitment"}),
    "the commitment in the title of the record": (dict(commit_key="the title"), {"commitment"}),
    "the commitment on the Decisions line": (dict(commit_key="the Decisions line"), {"commitment"}),
    "the commitment in section 1": (dict(commit_key="section 1"), {"commitment"}),
    "the commitment on a later Status line": (dict(commit_key="a later Status line"), {"commitment"}),
    "the commitment as the end of a longer word": (dict(status_text=lambda d: f" Key commitment {d}ab."), {"commitment"}),
    "the commitment as the end of a longer word (before)": (dict(status_text=lambda d: f" Key commitment x{d}."), {"commitment"}),
    "a shortened commitment": (dict(status_text=lambda d: f" Key commitment {d[:63]}."), {"commitment"}),
    # draw alone
    "the draw's seed changed": (dict(draw_edit=lambda d: {**d, "seed": 1}), {"draw"}),
    "the draw's schedule hash changed": (dict(draw_edit=lambda d: {**d, "schedule_sha256": "0" * 64}), {"draw"}),
    "two places of a reserve swapped in the draw": (dict(draw_edit=_reserve_swap), {"draw"}),
    "the draw rewritten with another indent (its hash is not the key's)":
        (dict(draw_bytes_edit=lambda b: (json.dumps(json.loads(b), indent=4, sort_keys=True) + "\n").encode(), key_follows_draw=False),
         {"draw"}),
    "the draw given a trailing line (its hash is not the key's)":
        (dict(draw_bytes_edit=lambda b: b + b"\n", key_follows_draw=False), {"draw"}),
    "the key's draw hash changed": (dict(key_edit=_set_key("draw_sha256", "0" * 64)), {"draw"}),
    # index alone
    "a pilot line added to the index": (dict(disk_edit=PILOT, key_follows_index=False), {"index"}),
    "the index with CRLF line ends": (dict(disk_bytes=lambda b: b.replace(b"\n", b"\r\n"), key_follows_index=False), {"index"}),
    "the key's index hash changed": (dict(key_edit=_set_key("index_sha256", "0" * 64)), {"index"}),
    # selection alone (the key's items, excluded or fractions differ from the draw and the index)
    "the attempt of an item changed in the key": (dict(key_edit=_key_edit(lambda k: k["items"][0].update(attempt="other-attempt"))),
                                                  {"selection"}),
    "the attempt of the last item changed in the key": (dict(key_edit=_key_edit(lambda k: k["items"][-1].update(attempt="x"))),
                                                         {"selection"}),
    "an item's selection changed in the key": (dict(key_edit=_item_edit("selection", lambda v: "replacement" if v == "primary" else "primary")),
                                               {"selection"}),
    "an item's replaces changed in the key": (dict(key_edit=_item_edit("replaces", lambda v: 1 if v is None else None)), {"selection"}),
    "an item's block changed in the key": (dict(key_edit=_item_edit("block", lambda v: v + 1)), {"selection"}),
    "a fraction changed in the key": (dict(key_edit=_key_edit(lambda k: k["fractions"]["A"].update(shortfall=1))), {"selection"}),
    "the selected count of a fraction changed in the key": (dict(key_edit=_key_edit(lambda k: k["fractions"]["C"].update(selected=3))),
                                                            {"selection"}),
    "an excluded row's outcomes changed in the key": (dict(key_edit=_key_edit(lambda k: k["excluded"][0].update(outcomes=["valid"]))),
                                                      {"selection"}),
    "an excluded row dropped from the key": (dict(key_edit=_key_edit(lambda k: k["excluded"].pop())), {"selection"}),
    "an excluded row added to the key": (dict(key_edit=_key_edit(lambda k: k["excluded"].append(dict(k["excluded"][0], row=1)))),
                                         {"selection"}),
    "two excluded rows in another order in the key": (dict(key_edit=_key_edit(lambda k: k["excluded"].insert(0, k["excluded"].pop()))),
                                                      {"selection"}),
    "another attempt for a taken row in the index": (dict(disk_edit=_edit_lines(A0, lambda l: l.update(key=l["key"] + "-other"))),
                                                     {"selection"}),
    "another replacement: a primary failed in the index": (dict(disk_edit=_replace_lines_of(BM0, B.failures(BM0))), {"selection"}),
    "an excluded row with other outcomes in the index": (dict(disk_edit=_edit_lines(A1, lambda l: l.update(outcome="failure 9"))),
                                                         {"selection"}),
    "a condition with three valid rows in the index": (dict(disk_edit=_wholesale(lambda: B.build_lines(SCHED, B.sc_three_valid(PERMS)))),
                                                       {"selection"}),
}
for _name, _fn in B.LINE_REFUSALS.items():
    VARIANTS[f"an index select would refuse: {_name}"] = (dict(disk_edit=(lambda f: lambda lines: f(SCHED, PERMS))(_fn)), {"selection"})
for _name, _fn in B.NOT_ENDED.items():
    VARIANTS[f"an index select would stop on: {_name}"] = \
        (dict(disk_edit=(lambda f: lambda lines: B.build_lines(SCHED, f(PERMS)))(_fn)), {"selection"})
VARIANTS.update({
    # order alone
    "two positions swapped in the key": (dict(key_edit=_swap_positions), {"order"}),
    "another private seed in the key": (dict(key_edit=_set_key("seed", V.OTHER_SEED)), {"order"}),
})
for _name in ("public seed 20261206", "seed read as a number", "no shuffle", "sample instead of shuffle", "taken in reverse",
              "taken sorted by row"):
    VARIANTS[f"an order of presentation that is wrong: {_name}"] = (dict(order_mutant=_name), {"order"})
VARIANTS.update({
    # several at once
    "the key changed and a pilot line added": (dict(key_after=lambda b: b + b" ", disk_edit=PILOT, key_follows_index=False),
                                               {"commitment", "index"}),
    "the draw's seed and the key's seed": (dict(draw_edit=lambda d: {**d, "seed": 1}, key_edit=_set_key("seed", V.OTHER_SEED)),
                                           {"draw", "order"}),
    "another attempt in the index that the key does not follow":
        (dict(disk_edit=_edit_lines(A0, lambda l: l.update(key=l["key"] + "-other")), key_follows_index=False), {"index", "selection"}),
    "every check fails at once": (dict(key_after=lambda b: b + b" ", draw_edit=lambda d: {**d, "seed": 1},
                                       key_edit=_set_key("seed", V.OTHER_SEED), key_follows_index=False,
                                       disk_edit=lambda lines: B.LINE_REFUSALS["four lines for a row"](SCHED, PERMS)),
                                  set(V.CHECKS)),
})


@pytest.mark.parametrize("name", list(VARIANTS))
def test_verify_refuses_naming_only_the_checks_that_failed(tmp_path, vtemplate, name):
    kw, failed = VARIANTS[name]
    assert_refused(mk(tmp_path, vtemplate, **kw), failed)


@pytest.mark.parametrize("name", list(VARIANTS))
def test_verification_checks_returns_each_name_with_its_boolean(tmp_path, vtemplate, name):
    kw, failed = VARIANTS[name]
    w = mk(tmp_path, vtemplate, **kw)
    got = w.M.verification_checks(**w.checks_args())
    assert got == {c: c not in failed for c in V.CHECKS}, got
    assert all(type(v) is bool for v in got.values())


# ============================================================================================== verification_checks
def test_verification_checks_all_hold_and_names_are_the_five(tmp_path, vtemplate):
    w = mk(tmp_path, vtemplate)
    got = w.M.verification_checks(**w.checks_args())
    assert got == {"commitment": True, "draw": True, "index": True, "selection": True, "order": True}
    assert set(got) == set(V.CHECKS) and len(got) == 5 and all(type(v) is bool for v in got.values())


def test_verification_checks_judges_the_commitment_against_the_lock_1_commit_it_is_given(tmp_path, vtemplate):
    w = mk(tmp_path, vtemplate)
    args = w.checks_args()
    ok = {c: True for c in V.CHECKS}
    assert w.M.verification_checks(**args) == ok
    assert w.M.verification_checks(**{**args, "lock1_commit": w.c_key}) == ok                       # the commit itself
    assert w.M.verification_checks(**{**args, "lock1_commit": w.c_head}) == ok                      # a later commit
    assert w.M.verification_checks(**{**args, "lock1_commit": w.c_draw}) == {**ok, "commitment": False}   # an ancestor of it


def test_verification_checks_judges_the_key_by_the_bytes_it_is_given(tmp_path, vtemplate):
    w = mk(tmp_path, vtemplate)
    args = w.checks_args()
    assert w.M.verification_checks(**args) == {c: True for c in V.CHECKS}
    got = w.M.verification_checks(**{**args, "key_bytes": args["key_bytes"] + b" "})
    assert got == {**{c: True for c in V.CHECKS}, "commitment": False}


def test_verification_checks_judges_the_draw_and_the_index_by_the_bytes_it_is_given(tmp_path, vtemplate):
    w = mk(tmp_path, vtemplate)
    args = w.checks_args()
    ok = {c: True for c in V.CHECKS}
    assert w.M.verification_checks(**args) == ok
    assert w.M.verification_checks(**{**args, "draw_bytes": args["draw_bytes"] + b"\n"}) == {**ok, "draw": False}
    assert w.M.verification_checks(**{**args, "index_bytes": B.index_bytes(w.lines + B.pilot_lines())}) == {**ok, "index": False}


def test_verification_checks_order_does_not_read_the_index(tmp_path, vtemplate):
    w = mk(tmp_path, vtemplate)
    args = w.checks_args()
    ok = {c: True for c in V.CHECKS}
    assert w.M.verification_checks(**args) == ok
    header_only = B.index_bytes([])                                       # parses; select would stop on it: no row has a line
    got = w.M.verification_checks(**{**args, "index_bytes": header_only})
    assert got == {**ok, "index": False, "selection": False}
    all_valid = B.index_bytes(B.build_lines(SCHED))                       # another index that parses and gives another selection
    got = w.M.verification_checks(**{**args, "index_bytes": all_valid})
    assert got["order"] is True and got["index"] is False and got["selection"] is False


def test_verification_checks_order_fails_for_a_wrong_key_whatever_the_index(tmp_path, vtemplate):
    w = mk(tmp_path, vtemplate, key_edit=_swap_positions)
    args = w.checks_args()
    assert w.M.verification_checks(**args) == {c: c != "order" for c in V.CHECKS}
    got = w.M.verification_checks(**{**args, "index_bytes": B.index_bytes([])})
    assert got["order"] is False and got["commitment"] is True and got["draw"] is True
    got = w.M.verification_checks(**{**args, "index_bytes": B.index_bytes(B.build_lines(SCHED))})
    assert got["order"] is False


def test_verification_checks_a_selection_that_would_refuse_is_a_failed_check_not_an_error(tmp_path, vtemplate):
    w = mk(tmp_path, vtemplate)
    args = w.checks_args()
    assert w.M.verification_checks(**args) == {c: True for c in V.CHECKS}
    for name in ("four lines for a row", "two valid lines for a row", "an empty key"):
        lines = B.LINE_REFUSALS[name](SCHED, PERMS)
        got = w.M.verification_checks(**{**args, "index_bytes": B.index_bytes(lines)})
        assert got["selection"] is False and got["order"] is True, name


# ============================================================================================== first_commitment
@pytest.fixture
def history(tmp_path, M):
    return V.History(tmp_path, M)


D1 = V.sha(b"first digest")
D2 = V.sha(b"second digest")
D3 = V.sha(b"third digest")


def test_first_commitment_is_the_first_commit_that_holds_the_digest_in_the_status_line(history):
    history.add_record()
    c2 = history.append_status(f" Key commitment {D1}.")
    history.empty()
    history.edit(lambda t: t + "\nmore\n")
    got = history.M.first_commitment(history.setup(), D1)
    assert got == c2 and COMMIT40.fullmatch(got)


def test_first_commitment_is_none_when_no_commit_holds_the_digest(history):
    history.add_record()
    c2 = history.append_status(f" Key commitment {D1}.")
    assert history.M.first_commitment(history.setup(), D1) == c2                                  # the control
    assert history.M.first_commitment(history.setup(), D2) is None


def test_first_commitment_is_none_for_a_digest_that_is_in_no_record_at_all(history):
    history.add_record()
    c = history.empty()
    assert history.M.first_commitment(history.setup(), D1) is None
    history.append_status(f" Key commitment {D1}.")
    assert history.M.first_commitment(history.setup(), D1) not in (None, c)


def test_first_commitment_a_digest_only_in_a_later_commit_is_found_there(history):
    history.add_record(f" Key commitment {D2}.")
    c1 = history.commits[-1]
    history.empty()
    history.empty()
    c4 = history.append_status(f" Key commitment {D1}.")
    history.empty()
    assert history.M.first_commitment(history.setup(), D1) == c4
    assert history.M.first_commitment(history.setup(), D2) == c1


def test_first_commitment_a_digest_removed_again_later_is_still_found_at_its_first_commit(history):
    history.add_record()
    plain = (history.repo / V.SPEC).read_text(encoding="utf-8")
    c2 = history.append_status(f" Key commitment {D1}.")
    history.edit(lambda t: plain, "removed")
    history.empty()
    assert D1 not in V.read_record(history.repo, "HEAD")
    assert history.M.first_commitment(history.setup(), D1) == c2


def test_first_commitment_a_digest_removed_and_put_back_is_found_at_its_first_commit(history):
    history.add_record()
    plain = (history.repo / V.SPEC).read_text(encoding="utf-8")
    c2 = history.append_status(f" Key commitment {D1}.")
    history.edit(lambda t: plain, "removed")
    history.append_status(f" Key commitment {D1}.")
    assert history.M.first_commitment(history.setup(), D1) == c2


def test_first_commitment_a_digest_that_stays_in_every_later_commit_is_found_at_the_first(history):
    c1 = history.add_record(f" Key commitment {D1}.")
    history.empty()
    history.edit(lambda t: t + "\nmore\n")
    assert history.M.first_commitment(history.setup(), D1) == c1


def test_first_commitment_a_digest_that_is_part_of_a_longer_word_is_not_found(history):
    history.add_record()
    history.append_status(f" Key commitment {D1}ab. Another x{D1}. And {D1}0.")
    c3 = history.append_status(f" Third {D3}.")
    assert history.M.first_commitment(history.setup(), D3) == c3                                  # the control
    assert history.M.first_commitment(history.setup(), D1) is None


@pytest.mark.parametrize("text", [" ({d})", " `{d}`", " {d}, frozen", " [{d}]", " {d}."], ids=["parens", "backticks", "comma", "brackets", "stop"])
def test_first_commitment_a_digest_next_to_punctuation_is_found(history, text):
    history.add_record()
    c2 = history.append_status(text.format(d=D1))
    assert history.M.first_commitment(history.setup(), D1) == c2


def test_first_commitment_a_digest_outside_the_status_line_is_not_found(history):
    history.add_record()
    history.edit(lambda t: t.replace("# The human review packages", f"# The human review packages {D1}", 1), "the title")
    history.edit(lambda t: t.replace("Decisions: ", f"Decisions: {D1} ", 1), "the Decisions line")
    history.edit(lambda t: t + f"\nStatus: {D1}\n", "a later Status line")
    c5 = history.append_status(f" Key commitment {D2}.")
    assert history.M.first_commitment(history.setup(), D2) == c5                                  # the control
    assert history.M.first_commitment(history.setup(), D1) is None


def test_first_commitment_reads_the_record_at_each_commit_even_where_there_is_none(history):
    assert not (history.repo / V.SPEC).exists()
    history.empty()
    c = history.add_record(f" Key commitment {D1}.")
    assert history.M.first_commitment(history.setup(), D1) == c


def test_first_commitment_only_walks_the_history_of_head(history):
    history.add_record()
    base = history.commits[-1]
    main = V.branch_name(history.repo)
    B.git(history.repo, "checkout", "-q", "-b", "side")
    history.append_status(f" Key commitment {D1}.")
    B.git(history.repo, "checkout", "-q", main)
    c = history.append_status(f" Key commitment {D2}.")
    assert B.head(history.repo) == c and base != c
    assert history.M.first_commitment(history.setup(), D2) == c                                   # the control
    assert history.M.first_commitment(history.setup(), D1) is None


# ============================================================================================== refusals: locks (R2, check 7)
def _first(w):
    return min(w.items, key=lambda i: i["position"])["id"]


def _t_lock_gone(n):
    return lambda w: (w.key / f"lock-{n}.json").unlink()


def _t_lock_garbage(n):
    return lambda w: (w.key / f"lock-{n}.json").write_bytes(b"this is not json")


def _t_lock_list(n):
    return lambda w: (w.key / f"lock-{n}.json").write_bytes(b"[]\n")


def _t_form_changed(n):
    def tamper(w):
        w.edit_form(n, lambda b: b.replace(b",yes,", b",no,", 1))
    return tamper


def _t_form_trailing(n):
    return lambda w: w.edit_form(n, lambda b: b + b"\n")


def _t_pkg_changed(n):
    def tamper(w):
        p = w.folder(n) / _first(w) / ("evidence.md" if n == 1 else "stream.jsonl")
        p.write_bytes(p.read_bytes() + b"x")
    return tamper


def _t_pkg_added(n):
    return lambda w: (w.folder(n) / _first(w) / "added.txt").write_bytes(b"new\n")


def _t_pkg_removed(n):
    return lambda w: (w.folder(n) / _first(w) / ("evidence.md" if n == 1 else "stream.jsonl")).unlink()


def _t_manifest_changed(n):
    return lambda w: (w.key / f"manifest-{n}.json").write_bytes((w.key / f"manifest-{n}.json").read_bytes() + b"\n")


def _t_form_gone(n):
    return lambda w: w.form(n).unlink()


LOCK_TAMPERS = {}
for _n in (1, 2):
    LOCK_TAMPERS.update({
        f"lock {_n} missing": _t_lock_gone(_n), f"lock {_n} not JSON": _t_lock_garbage(_n), f"lock {_n} not an object": _t_lock_list(_n),
        f"form {_n} changed after its lock": _t_form_changed(_n), f"form {_n} given a trailing line after its lock": _t_form_trailing(_n),
        f"a package file of pass {_n} changed": _t_pkg_changed(_n), f"a file added to pass {_n}": _t_pkg_added(_n),
        f"a file of pass {_n} removed": _t_pkg_removed(_n), f"manifest {_n} changed": _t_manifest_changed(_n),
        f"form {_n} missing": _t_form_gone(_n)})


@pytest.mark.parametrize("name", list(LOCK_TAMPERS))
def test_verify_refuses_a_lock_that_does_not_hold(tmp_path, vtemplate, name):
    w = mk(tmp_path, vtemplate)
    LOCK_TAMPERS[name](w)
    assert_refused(w)


@pytest.mark.parametrize("locks", [("missing", "holds"), ("holds", "missing"), ("missing", "missing")],
                         ids=["lock 1 never written", "lock 2 never written", "neither lock written"])
def test_verify_is_refused_before_both_passes_are_locked(tmp_path, vtemplate, locks):
    assert_refused(mk(tmp_path, vtemplate, locks=locks))


# ============================================================================================== refusals: inputs
INPUTS = {
    "key.json missing": dict(put_key=False),
    "key.json not JSON": dict(key_after=lambda b: b"{not json"),
    "key.json not UTF-8": dict(key_after=lambda b: b"\xff\xfe\x00 not utf-8"),
    "key.json empty": dict(key_after=lambda b: b""),
    "draw.json missing": dict(put_draw=False),
    "draw.json not JSON": dict(draw_bytes_edit=lambda b: b"{not json"),
    "draw.json not UTF-8": dict(draw_bytes_edit=lambda b: b"\xff\xfe\x00 not utf-8"),
    "index.csv missing": dict(put_index=False),
    "index.csv not UTF-8": dict(disk_bytes=lambda b: b"\xff\xfe\x00 not utf-8"),
    "index.csv without the outcome column": dict(disk_bytes=lambda b: b.replace(b",outcome\n", b",result\n", 1)),
    "index.csv empty": dict(disk_bytes=lambda b: b""),
}


@pytest.mark.parametrize("name", list(INPUTS))
def test_verify_refuses_an_input_that_is_missing_or_does_not_parse(tmp_path, vtemplate, name):
    assert_refused(mk(tmp_path, vtemplate, **INPUTS[name]))


# ============================================================================================== refusals: R1 and R2
@pytest.mark.parametrize("name", ["verification.json", "link:verification.json"])
def test_verify_refuses_an_output_that_exists(tmp_path, vtemplate, name):
    assert_refused(mk(tmp_path, vtemplate, pre_existing=(name,)))


def test_verify_an_output_that_exists_keeps_its_bytes(tmp_path, vtemplate):
    w = mk(tmp_path, vtemplate, pre_existing=("verification.json",))
    assert_refused(w)
    assert w.out_path().read_text() == "existing\n"


def _untracked(repo):
    (repo / "analysis" / "extra.py").write_text("x = 1\n", encoding="utf-8")


def _modified(repo):
    p = repo / "analysis" / "review_packages.py"
    p.write_text(p.read_text(encoding="utf-8") + "\n# a change\n", encoding="utf-8")


def _staged(repo):
    (repo / "analysis" / "staged.py").write_text("y = 2\n", encoding="utf-8")
    B.git(repo, "add", "analysis/staged.py")


def _schedule(repo):
    p = repo / "protocol" / "schedule.csv"
    p.write_bytes(p.read_bytes() + b"\n")


DIRTY = {"an untracked file under analysis": _untracked, "a modified file under analysis": _modified,
         "a staged file under analysis": _staged, "a modified schedule": _schedule}


@pytest.mark.parametrize("name", list(DIRTY))
def test_verify_refuses_an_uncommitted_change(tmp_path, vtemplate, name):
    assert_refused(mk(tmp_path, vtemplate, dirty=DIRTY[name]))


def _link_into(real_of, name):
    def where(w, key="key"):
        real = real_of(w)
        real.mkdir(parents=True, exist_ok=True)
        link = w.tmp / name
        link.symlink_to(real, target_is_directory=True)
        return {key: link}
    return where


ROOTS = {
    "the key root inside the repository": lambda w: {"key": w.repo / "keyroot"},
    "the review root inside the repository": lambda w: {"review": w.repo / "reviewroot"},
    "the key root inside the kept root": lambda w: {"key": w.kept / "keyroot"},
    "the review root inside the kept root": lambda w: {"review": w.kept / "reviewroot"},
    "the key root inside the results root": lambda w: {"key": w.results / "keyroot"},
    "the review root inside the results root": lambda w: {"review": w.results / "reviewroot"},
    "the review root inside the key root": lambda w: {"review": w.key / "reviewroot"},
    "the key root inside the review root": lambda w: {"key": w.review / "keyroot"},
    "the key root through a link into the repository": lambda w: _link_into(lambda x: x.repo / "real-key", "key-alias")(w, "key"),
    "the review root through a link into the kept root":
        lambda w: _link_into(lambda x: x.kept / "real-review", "review-alias")(w, "review"),
}


@pytest.mark.parametrize("name", list(ROOTS))
def test_verify_refuses_a_root_out_of_place(tmp_path, vtemplate, name):
    assert_refused(mk(tmp_path, vtemplate, where=ROOTS[name]))


def test_verify_a_command_line_refusal_prints_nothing_to_stdout_and_writes_nothing(tmp_path, vtemplate):
    w = mk(tmp_path, vtemplate, key_after=lambda b: b + b" ")
    before = w.state()
    proc = w.cli_verify()
    assert proc.returncode == 2 and proc.stdout == "", (proc.returncode, proc.stdout)
    assert "commitment" in clean(proc.stderr, w)
    assert w.state() == before and not w.out_path().exists()
    assert not leaks_in(w, clean(proc.stderr, w))


def test_verify_a_changed_key_is_detected_and_a_key_that_is_not_changed_is_not(tmp_path, vtemplate):
    changed = mk(tmp_path / "changed", vtemplate, key_after=lambda b: b.replace(b'"python": "3.11.6"', b'"python": "3.11.7"'))
    assert_refused(changed, {"commitment"})
    kept = mk(tmp_path / "kept", vtemplate)
    r = SimpleNamespace(w=kept, done=None, error=None)
    r.done, r.error = run_world(kept)
    assert built(r) and written(kept) == kept.expected_bytes()
