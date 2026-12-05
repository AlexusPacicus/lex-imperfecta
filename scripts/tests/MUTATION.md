# Mutation of the scripts

cosmic-ray 8.9 on `prepare_case.py` and `split_tests.py` at `bab1e9a`, against `scripts/tests`
(`mutate_scripts.py`); the survivors were then run again against the tests their classes asked for.
1076 mutants applied (870 killed, 206 survived); 0 not applied. Columns are the tests (their item numbers; g is the guard); a cell counts the mutants of that row the test killed first (the suite stops at its first failure). The variants of `/` are left out: here `/` only joins `Path` objects, and every variant raises `TypeError`.

| Script | Requirement | Mutants | Killed | Survived | 01 | 01 | 02 | 04 | 05 | 07 | 07 | 09 | 09 | 09 | 10 | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 14 | 15 | 15 | 17 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `prepare_case.py` | I2 | 49 | 49 | 0 |  | 31 | 14 |  |  |  |  |  |  |  |  |  | 4 |  |  |  |  |  |  |  |  |  |
| `prepare_case.py` | I7 | 1 | 1 | 0 |  | 1 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| `prepare_case.py` | R1 | 18 | 12 | 6 |  | 12 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| `prepare_case.py` | R4 | 49 | 49 | 0 |  | 31 | 14 |  |  |  |  |  |  |  |  |  | 4 |  |  |  |  |  |  |  |  |  |
| `prepare_case.py` | R6 | 32 | 26 | 6 |  | 16 |  |  |  |  |  |  |  |  |  |  | 10 |  |  |  |  |  |  |  |  |  |
| `prepare_case.py` | R10 | 2 | 2 | 0 |  | 1 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  |  |
| `prepare_case.py` | R15 | 2 | 2 | 0 |  | 1 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  |
| `prepare_case.py` | R16 | 46 | 30 | 16 |  | 28 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 2 |
| `prepare_case.py` | R17 | 37 | 20 | 17 | 10 | 5 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 5 |  |  |  |  |
| `prepare_case.py` | S3 | 8 | 5 | 3 |  | 5 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| `prepare_case.py` | S6 | 118 | 102 | 16 | 13 | 63 | 11 |  |  |  |  |  |  |  |  | 1 | 14 |  |  |  |  |  |  |  |  |  |
| `split_tests.py` | I4 | 118 | 103 | 15 |  | 69 |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 34 |  |  |  |  |  |
| `split_tests.py` | I5 | 26 | 24 | 2 |  | 21 |  | 1 |  |  |  |  |  |  |  |  |  |  |  |  | 2 |  |  |  |  |  |
| `split_tests.py` | I8 | 95 | 74 | 21 |  | 58 |  | 2 |  | 1 |  | 6 |  | 5 |  |  |  |  |  |  | 2 |  |  |  |  |  |
| `split_tests.py` | I11 | 46 | 31 | 15 |  | 24 |  | 1 |  | 6 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| `split_tests.py` | R1 | 18 | 12 | 6 |  | 12 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| `split_tests.py` | R10 | 2 | 2 | 0 |  | 2 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| `split_tests.py` | R11 | 89 | 75 | 14 |  | 64 |  | 1 |  | 6 | 1 |  |  |  |  |  |  |  |  |  | 1 |  |  | 2 |  |  |
| `split_tests.py` | R12 | 164 | 163 | 1 |  | 145 |  | 6 | 1 | 5 | 1 |  |  |  |  |  |  |  |  |  |  |  |  | 5 |  |  |
| `split_tests.py` | R13 | 151 | 103 | 48 |  | 86 |  |  |  | 1 |  |  |  |  |  |  |  |  |  |  | 11 |  |  |  | 5 |  |
| `split_tests.py` | R14 | 13 | 13 | 0 |  | 1 |  |  |  |  |  |  | 1 |  |  |  |  |  |  |  | 11 |  |  |  |  |  |
| `split_tests.py` | R15 | 2 | 2 | 0 |  | 1 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  |
| `split_tests.py` | R16 | 11 | 9 | 2 |  | 8 |  |  |  |  |  |  |  |  | 1 |  |  |  |  |  |  |  |  |  |  |  |
| `split_tests.py` | R17 | 48 | 22 | 26 | 10 | 5 |  |  |  |  |  |  |  |  |  |  |  | 1 |  | 1 |  | 5 |  |  |  |  |
| `split_tests.py` | S3 | 27 | 20 | 7 |  | 20 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| `split_tests.py` | S4 | 31 | 31 | 0 |  | 27 |  |  |  |  |  |  |  |  |  |  |  |  |  | 4 |  |  |  |  |  |  |
| `split_tests.py` | S6 | 289 | 244 | 45 | 22 | 154 |  | 1 |  |  |  |  |  |  |  |  |  | 28 | 2 |  | 37 |  |  |  |  |  |

## Survivors

| Script:line | Operator | Mutated line |
|---|---|---|
| `prepare_case.py:75` | NumberReplacer#4 | `raise SystemExit( 2)` |
| `prepare_case.py:78` | ReplaceTrueWithFalse#0 | `def git(repo: Path, *args: str, check: bool = False) -> subprocess.CompletedProcess:` |
| `prepare_case.py:83` | AddNot#0 | `if not check and done.returncode != 0:` |
| `prepare_case.py:83` | ReplaceComparisonOperator_NotEq_Gt#0 | `if check and done.returncode > 0:` |
| `prepare_case.py:83` | ReplaceComparisonOperator_NotEq_Lt#0 | `if check and done.returncode < 0:` |
| `prepare_case.py:91` | ReplaceFalseWithTrue#0 | `done = git(ests, "cat-file", "blob", f"{commit}:{path}", check=True)` |
| `prepare_case.py:92` | ReplaceComparisonOperator_NotEq_Gt#1 | `if done.returncode > 0:` |
| `prepare_case.py:92` | ReplaceComparisonOperator_NotEq_Lt#1 | `if done.returncode < 0:` |
| `prepare_case.py:139` | NumberReplacer#14 | `if m and m.group(1) in CITATION_FIELDS and m.group( 2) not in fields:` |
| `prepare_case.py:139` | NumberReplacer#15 | `if m and m.group(1) in CITATION_FIELDS and m.group( 0) not in fields:` |
| `prepare_case.py:141` | ReplaceComparisonOperator_NotEq_Lt#3 | `if set(fields) < set(CITATION_FIELDS):` |
| `prepare_case.py:142` | ReplaceBinaryOperator_Sub_BitAnd#1 | `stop(f"CITATION.cff lacks {sorted(set(CITATION_FIELDS) & set(fields))}")` |
| `prepare_case.py:142` | ReplaceBinaryOperator_Sub_BitOr#1 | `stop(f"CITATION.cff lacks {sorted(set(CITATION_FIELDS) | set(fields))}")` |
| `prepare_case.py:142` | ReplaceBinaryOperator_Sub_BitXor#1 | `stop(f"CITATION.cff lacks {sorted(set(CITATION_FIELDS) ^ set(fields))}")` |
| `prepare_case.py:152` | ReplaceBinaryOperator_Mul_Div#0 | `def prepare(ests: Path, root: Path, /, force: bool = False, commit: str = PIN,` |
| `prepare_case.py:152` | ReplaceFalseWithTrue#1 | `def prepare(ests: Path, root: Path, *, force: bool = True, commit: str = PIN,` |
| `prepare_case.py:158` | ReplaceComparisonOperator_NotEq_Gt#4 | `if git(ests, "cat-file", "-e", f"{commit}^{{commit}}", check=False).returncode > 0:` |
| `prepare_case.py:158` | ReplaceComparisonOperator_NotEq_Lt#4 | `if git(ests, "cat-file", "-e", f"{commit}^{{commit}}", check=False).returncode < 0:` |
| `prepare_case.py:158` | ReplaceFalseWithTrue#2 | `if git(ests, "cat-file", "-e", f"{commit}^{{commit}}", check=True).returncode != 0:` |
| `prepare_case.py:186` | ReplaceComparisonOperator_Eq_GtE#0 | `assert tuple(sorted(contents)) >= OUTPUTS` |
| `prepare_case.py:186` | ReplaceComparisonOperator_Eq_IsNot#0 | `assert tuple(sorted(contents)) is not OUTPUTS` |
| `prepare_case.py:186` | ReplaceComparisonOperator_Eq_LtE#0 | `assert tuple(sorted(contents)) <= OUTPUTS` |
| `prepare_case.py:191` | ReplaceTrueWithFalse#4 | `root.mkdir(parents=False, exist_ok=True)` |
| `prepare_case.py:196` | ReplaceTrueWithFalse#6 | `target.parent.mkdir(parents=False, exist_ok=True)` |
| `prepare_case.py:221` | ReplaceTrueWithFalse#8 | `shutil.rmtree(scratch, ignore_errors=False)` |
| `prepare_case.py:232` | ReplaceBinaryOperator_BitOr_Add#0 | `def pytest_version() -> str + None:` |
| `prepare_case.py:232` | ReplaceBinaryOperator_BitOr_BitAnd#0 | `def pytest_version() -> str & None:` |
| `prepare_case.py:232` | ReplaceBinaryOperator_BitOr_BitXor#0 | `def pytest_version() -> str ^ None:` |
| `prepare_case.py:232` | ReplaceBinaryOperator_BitOr_Div#0 | `def pytest_version() -> str / None:` |
| `prepare_case.py:232` | ReplaceBinaryOperator_BitOr_FloorDiv#0 | `def pytest_version() -> str // None:` |
| `prepare_case.py:232` | ReplaceBinaryOperator_BitOr_LShift#0 | `def pytest_version() -> str << None:` |
| `prepare_case.py:232` | ReplaceBinaryOperator_BitOr_Mod#0 | `def pytest_version() -> str % None:` |
| `prepare_case.py:232` | ReplaceBinaryOperator_BitOr_Mul#0 | `def pytest_version() -> str * None:` |
| `prepare_case.py:232` | ReplaceBinaryOperator_BitOr_Pow#0 | `def pytest_version() -> str ** None:` |
| `prepare_case.py:232` | ReplaceBinaryOperator_BitOr_RShift#0 | `def pytest_version() -> str >> None:` |
| `prepare_case.py:232` | ReplaceBinaryOperator_BitOr_Sub#0 | `def pytest_version() -> str - None:` |
| `prepare_case.py:248` | NumberReplacer#24 | `tmp.write_text(json.dumps(record, indent= 3, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")` |
| `prepare_case.py:248` | NumberReplacer#25 | `tmp.write_text(json.dumps(record, indent= 1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")` |
| `prepare_case.py:248` | ReplaceFalseWithTrue#3 | `tmp.write_text(json.dumps(record, indent=2, ensure_ascii=True, sort_keys=True) + "\n", encoding="utf-8")` |
| `prepare_case.py:248` | ReplaceTrueWithFalse#11 | `tmp.write_text(json.dumps(record, indent=2, ensure_ascii=False, sort_keys=False) + "\n", encoding="utf-8")` |
| `prepare_case.py:253` | ReplaceBinaryOperator_BitOr_Add#1 | `def main(argv: list[str] + None = None) -> int:` |
| `prepare_case.py:253` | ReplaceBinaryOperator_BitOr_BitAnd#1 | `def main(argv: list[str] & None = None) -> int:` |
| `prepare_case.py:253` | ReplaceBinaryOperator_BitOr_BitXor#1 | `def main(argv: list[str] ^ None = None) -> int:` |
| `prepare_case.py:253` | ReplaceBinaryOperator_BitOr_Div#1 | `def main(argv: list[str] / None = None) -> int:` |
| `prepare_case.py:253` | ReplaceBinaryOperator_BitOr_FloorDiv#1 | `def main(argv: list[str] // None = None) -> int:` |
| `prepare_case.py:253` | ReplaceBinaryOperator_BitOr_LShift#1 | `def main(argv: list[str] << None = None) -> int:` |
| `prepare_case.py:253` | ReplaceBinaryOperator_BitOr_Mod#1 | `def main(argv: list[str] % None = None) -> int:` |
| `prepare_case.py:253` | ReplaceBinaryOperator_BitOr_Mul#1 | `def main(argv: list[str] * None = None) -> int:` |
| `prepare_case.py:253` | ReplaceBinaryOperator_BitOr_Pow#1 | `def main(argv: list[str] ** None = None) -> int:` |
| `prepare_case.py:253` | ReplaceBinaryOperator_BitOr_RShift#1 | `def main(argv: list[str] >> None = None) -> int:` |
| `prepare_case.py:253` | ReplaceBinaryOperator_BitOr_Sub#1 | `def main(argv: list[str] - None = None) -> int:` |
| `prepare_case.py:254` | NumberReplacer#26 | `ap = argparse.ArgumentParser(description=__doc__.splitlines()[ 1])` |
| `prepare_case.py:254` | NumberReplacer#27 | `ap = argparse.ArgumentParser(description=__doc__.splitlines()[ -1])` |
| `prepare_case.py:255` | ReplaceTrueWithFalse#12 | `ap.add_argument("--ests", required=False, type=Path, help="a local esTS clone that holds the pinned commit")` |
| `prepare_case.py:263` | ReplaceComparisonOperator_Eq_LtE#1 | `if __name__ <= "__main__":` |
| `split_tests.py:124` | NumberReplacer#4 | `raise SystemExit( 2)` |
| `split_tests.py:127` | ReplaceTrueWithFalse#0 | `def git(repo: Path, *args: str, check: bool = False) -> subprocess.CompletedProcess:` |
| `split_tests.py:132` | AddNot#0 | `if not check and done.returncode != 0:` |
| `split_tests.py:132` | ReplaceComparisonOperator_NotEq_Gt#0 | `if check and done.returncode > 0:` |
| `split_tests.py:132` | ReplaceComparisonOperator_NotEq_Lt#0 | `if check and done.returncode < 0:` |
| `split_tests.py:139` | ReplaceFalseWithTrue#0 | `done = git(ests, "cat-file", "blob", f"{commit}:{path}", check=True)` |
| `split_tests.py:140` | ReplaceComparisonOperator_NotEq_Gt#1 | `if done.returncode > 0:` |
| `split_tests.py:140` | ReplaceComparisonOperator_NotEq_Lt#1 | `if done.returncode < 0:` |
| `split_tests.py:176` | ReplaceComparisonOperator_Eq_GtE#0 | `if path.suffix >= ".tsv":` |
| `split_tests.py:177` | NumberReplacer#10 | `found += [f"{rel}: a data row of {len(r.split(chr( 10)))} fields (I8)"` |
| `split_tests.py:177` | NumberReplacer#11 | `found += [f"{rel}: a data row of {len(r.split(chr( 8)))} fields (I8)"` |
| `split_tests.py:179` | ReplaceComparisonOperator_Eq_GtE#1 | `if path.name >= "test_syllables.py":` |
| `split_tests.py:192` | ReplaceComparisonOperator_Eq_GtE#2 | `if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id >= name for t in node.targets):` |
| `split_tests.py:192` | ReplaceComparisonOperator_Eq_Is#2 | `if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id is name for t in node.targets):` |
| `split_tests.py:206` | ReplaceBinaryOperator_Sub_BitAnd#0 | `stop(f"test functions D2 does not list: {sorted(set(found) & set(UPSTREAM))}; "` |
| `split_tests.py:206` | ReplaceBinaryOperator_Sub_BitOr#0 | `stop(f"test functions D2 does not list: {sorted(set(found) | set(UPSTREAM))}; "` |
| `split_tests.py:206` | ReplaceBinaryOperator_Sub_BitXor#0 | `stop(f"test functions D2 does not list: {sorted(set(found) ^ set(UPSTREAM))}; "` |
| `split_tests.py:207` | ReplaceBinaryOperator_Sub_BitAnd#1 | `f"missing: {sorted(set(UPSTREAM) & set(found))}")` |
| `split_tests.py:207` | ReplaceBinaryOperator_Sub_BitOr#1 | `f"missing: {sorted(set(UPSTREAM) | set(found))}")` |
| `split_tests.py:207` | ReplaceBinaryOperator_Sub_BitXor#1 | `f"missing: {sorted(set(UPSTREAM) ^ set(found))}")` |
| `split_tests.py:211` | ReplaceBinaryOperator_BitXor_BitAnd#0 | `stop(f"{name}: assertions D2 does not place: {sorted(set(asserts) & set(UPSTREAM[name]))}")` |
| `split_tests.py:211` | ReplaceBinaryOperator_BitXor_BitOr#0 | `stop(f"{name}: assertions D2 does not place: {sorted(set(asserts) | set(UPSTREAM[name]))}")` |
| `split_tests.py:211` | ReplaceBinaryOperator_BitXor_Sub#0 | `stop(f"{name}: assertions D2 does not place: {sorted(set(asserts) - set(UPSTREAM[name]))}")` |
| `split_tests.py:219` | ReplaceComparisonOperator_Eq_GtE#3 | `if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id >= "WORD_LISTS" for t in node.targets):` |
| `split_tests.py:219` | ReplaceComparisonOperator_Eq_Is#3 | `if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id is "WORD_LISTS" for t in node.targets):` |
| `split_tests.py:224` | ReplaceComparisonOperator_NotEq_Gt#6 | `if key.lineno > value.end_lineno:` |
| `split_tests.py:224` | ReplaceComparisonOperator_NotEq_IsNot#2 | `if key.lineno is not value.end_lineno:` |
| `split_tests.py:224` | ReplaceComparisonOperator_NotEq_Lt#6 | `if key.lineno < value.end_lineno:` |
| `split_tests.py:250` | NumberReplacer#27 | `words = next(n for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[ -1], "id", "") == "WORDS")` |
| `split_tests.py:250` | ReplaceComparisonOperator_Eq_GtE#4 | `words = next(n for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") >= "WORDS")` |
| `split_tests.py:250` | ReplaceComparisonOperator_Eq_Is#4 | `words = next(n for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") is "WORDS")` |
| `split_tests.py:251` | ReplaceBinaryOperator_Sub_BitXor#4 | `comment = lines[words.lineno ^ 2]` |
| `split_tests.py:252` | ReplaceComparisonOperator_NotEq_Gt#9 | `if comment > D3_TESTS[0][0]:` |
| `split_tests.py:252` | ReplaceComparisonOperator_NotEq_Is#3 | `if comment is D3_TESTS[0][0]:` |
| `split_tests.py:252` | ReplaceComparisonOperator_NotEq_Lt#9 | `if comment < D3_TESTS[0][0]:` |
| `split_tests.py:264` | NumberReplacer#36 | `printed.append(f"D3: tests/test_syllables.py:{number + 2}: removed {line.strip()!r}")` |
| `split_tests.py:264` | NumberReplacer#37 | `printed.append(f"D3: tests/test_syllables.py:{number + 0}: removed {line.strip()!r}")` |
| `split_tests.py:264` | ReplaceBinaryOperator_Add_BitAnd#2 | `printed.append(f"D3: tests/test_syllables.py:{number & 1}: removed {line.strip()!r}")` |
| `split_tests.py:264` | ReplaceBinaryOperator_Add_BitOr#2 | `printed.append(f"D3: tests/test_syllables.py:{number | 1}: removed {line.strip()!r}")` |
| `split_tests.py:264` | ReplaceBinaryOperator_Add_BitXor#2 | `printed.append(f"D3: tests/test_syllables.py:{number ^ 1}: removed {line.strip()!r}")` |
| `split_tests.py:264` | ReplaceBinaryOperator_Add_Div#2 | `printed.append(f"D3: tests/test_syllables.py:{number / 1}: removed {line.strip()!r}")` |
| `split_tests.py:264` | ReplaceBinaryOperator_Add_FloorDiv#2 | `printed.append(f"D3: tests/test_syllables.py:{number // 1}: removed {line.strip()!r}")` |
| `split_tests.py:264` | ReplaceBinaryOperator_Add_LShift#2 | `printed.append(f"D3: tests/test_syllables.py:{number << 1}: removed {line.strip()!r}")` |
| `split_tests.py:264` | ReplaceBinaryOperator_Add_Mod#2 | `printed.append(f"D3: tests/test_syllables.py:{number % 1}: removed {line.strip()!r}")` |
| `split_tests.py:264` | ReplaceBinaryOperator_Add_Mul#2 | `printed.append(f"D3: tests/test_syllables.py:{number * 1}: removed {line.strip()!r}")` |
| `split_tests.py:264` | ReplaceBinaryOperator_Add_Pow#2 | `printed.append(f"D3: tests/test_syllables.py:{number ** 1}: removed {line.strip()!r}")` |
| `split_tests.py:264` | ReplaceBinaryOperator_Add_RShift#2 | `printed.append(f"D3: tests/test_syllables.py:{number >> 1}: removed {line.strip()!r}")` |
| `split_tests.py:264` | ReplaceBinaryOperator_Add_Sub#2 | `printed.append(f"D3: tests/test_syllables.py:{number - 1}: removed {line.strip()!r}")` |
| `split_tests.py:271` | NumberReplacer#38 | `stop(f"tests/test_syllables.py:{number + 2}: a WORDS line that is neither a comment nor a tuple")` |
| `split_tests.py:271` | NumberReplacer#39 | `stop(f"tests/test_syllables.py:{number + 0}: a WORDS line that is neither a comment nor a tuple")` |
| `split_tests.py:271` | ReplaceBinaryOperator_Add_BitAnd#3 | `stop(f"tests/test_syllables.py:{number & 1}: a WORDS line that is neither a comment nor a tuple")` |
| `split_tests.py:271` | ReplaceBinaryOperator_Add_BitOr#3 | `stop(f"tests/test_syllables.py:{number | 1}: a WORDS line that is neither a comment nor a tuple")` |
| `split_tests.py:271` | ReplaceBinaryOperator_Add_BitXor#3 | `stop(f"tests/test_syllables.py:{number ^ 1}: a WORDS line that is neither a comment nor a tuple")` |
| `split_tests.py:271` | ReplaceBinaryOperator_Add_Div#3 | `stop(f"tests/test_syllables.py:{number / 1}: a WORDS line that is neither a comment nor a tuple")` |
| `split_tests.py:271` | ReplaceBinaryOperator_Add_FloorDiv#3 | `stop(f"tests/test_syllables.py:{number // 1}: a WORDS line that is neither a comment nor a tuple")` |
| `split_tests.py:271` | ReplaceBinaryOperator_Add_LShift#3 | `stop(f"tests/test_syllables.py:{number << 1}: a WORDS line that is neither a comment nor a tuple")` |
| `split_tests.py:271` | ReplaceBinaryOperator_Add_Mod#3 | `stop(f"tests/test_syllables.py:{number % 1}: a WORDS line that is neither a comment nor a tuple")` |
| `split_tests.py:271` | ReplaceBinaryOperator_Add_Mul#3 | `stop(f"tests/test_syllables.py:{number * 1}: a WORDS line that is neither a comment nor a tuple")` |
| `split_tests.py:271` | ReplaceBinaryOperator_Add_Pow#3 | `stop(f"tests/test_syllables.py:{number ** 1}: a WORDS line that is neither a comment nor a tuple")` |
| `split_tests.py:271` | ReplaceBinaryOperator_Add_RShift#3 | `stop(f"tests/test_syllables.py:{number >> 1}: a WORDS line that is neither a comment nor a tuple")` |
| `split_tests.py:271` | ReplaceBinaryOperator_Add_Sub#3 | `stop(f"tests/test_syllables.py:{number - 1}: a WORDS line that is neither a comment nor a tuple")` |
| `split_tests.py:276` | ReplaceComparisonOperator_NotEq_Gt#10 | `if lines[words.end_lineno - 1] > "]":` |
| `split_tests.py:276` | ReplaceComparisonOperator_NotEq_IsNot#4 | `if lines[words.end_lineno - 1] is not "]":` |
| `split_tests.py:276` | ReplaceComparisonOperator_NotEq_Lt#10 | `if lines[words.end_lineno - 1] < "]":` |
| `split_tests.py:279` | NumberReplacer#48 | `printed.append(f"D3: tests/test_syllables.py:{words.lineno - 2}: {D3_TESTS[0][1]!r}")` |
| `split_tests.py:279` | NumberReplacer#49 | `printed.append(f"D3: tests/test_syllables.py:{words.lineno - 0}: {D3_TESTS[0][1]!r}")` |
| `split_tests.py:279` | ReplaceBinaryOperator_Sub_Add#7 | `printed.append(f"D3: tests/test_syllables.py:{words.lineno + 1}: {D3_TESTS[0][1]!r}")` |
| `split_tests.py:279` | ReplaceBinaryOperator_Sub_BitAnd#7 | `printed.append(f"D3: tests/test_syllables.py:{words.lineno & 1}: {D3_TESTS[0][1]!r}")` |
| `split_tests.py:279` | ReplaceBinaryOperator_Sub_BitOr#7 | `printed.append(f"D3: tests/test_syllables.py:{words.lineno | 1}: {D3_TESTS[0][1]!r}")` |
| `split_tests.py:279` | ReplaceBinaryOperator_Sub_BitXor#7 | `printed.append(f"D3: tests/test_syllables.py:{words.lineno ^ 1}: {D3_TESTS[0][1]!r}")` |
| `split_tests.py:279` | ReplaceBinaryOperator_Sub_Div#7 | `printed.append(f"D3: tests/test_syllables.py:{words.lineno / 1}: {D3_TESTS[0][1]!r}")` |
| `split_tests.py:279` | ReplaceBinaryOperator_Sub_FloorDiv#7 | `printed.append(f"D3: tests/test_syllables.py:{words.lineno // 1}: {D3_TESTS[0][1]!r}")` |
| `split_tests.py:279` | ReplaceBinaryOperator_Sub_LShift#7 | `printed.append(f"D3: tests/test_syllables.py:{words.lineno << 1}: {D3_TESTS[0][1]!r}")` |
| `split_tests.py:279` | ReplaceBinaryOperator_Sub_Mod#7 | `printed.append(f"D3: tests/test_syllables.py:{words.lineno % 1}: {D3_TESTS[0][1]!r}")` |
| `split_tests.py:279` | ReplaceBinaryOperator_Sub_Mul#7 | `printed.append(f"D3: tests/test_syllables.py:{words.lineno * 1}: {D3_TESTS[0][1]!r}")` |
| `split_tests.py:279` | ReplaceBinaryOperator_Sub_Pow#7 | `printed.append(f"D3: tests/test_syllables.py:{words.lineno ** 1}: {D3_TESTS[0][1]!r}")` |
| `split_tests.py:279` | ReplaceBinaryOperator_Sub_RShift#7 | `printed.append(f"D3: tests/test_syllables.py:{words.lineno >> 1}: {D3_TESTS[0][1]!r}")` |
| `split_tests.py:330` | ReplaceBinaryOperator_Sub_BitXor#8 | `extra = sorted(set(entries) ^ set(WORD_LISTS))` |
| `split_tests.py:343` | ReplaceComparisonOperator_Eq_Is#6 | `keys = [k for k, (_, s) in WORD_LISTS.items() if s is side]` |
| `split_tests.py:359` | ReplaceBinaryOperator_Sub_BitXor#9 | `if lines[number ^ 1] != old:` |
| `split_tests.py:360` | NumberReplacer#76 | `stop(f"tests/data/syllables.tsv:{number} is not D3's: {lines[number - 2]!r}")` |
| `split_tests.py:360` | NumberReplacer#77 | `stop(f"tests/data/syllables.tsv:{number} is not D3's: {lines[number - 0]!r}")` |
| `split_tests.py:360` | ReplaceBinaryOperator_Sub_Add#10 | `stop(f"tests/data/syllables.tsv:{number} is not D3's: {lines[number + 1]!r}")` |
| `split_tests.py:360` | ReplaceBinaryOperator_Sub_BitAnd#10 | `stop(f"tests/data/syllables.tsv:{number} is not D3's: {lines[number & 1]!r}")` |
| `split_tests.py:360` | ReplaceBinaryOperator_Sub_BitOr#10 | `stop(f"tests/data/syllables.tsv:{number} is not D3's: {lines[number | 1]!r}")` |
| `split_tests.py:360` | ReplaceBinaryOperator_Sub_BitXor#10 | `stop(f"tests/data/syllables.tsv:{number} is not D3's: {lines[number ^ 1]!r}")` |
| `split_tests.py:360` | ReplaceBinaryOperator_Sub_Div#10 | `stop(f"tests/data/syllables.tsv:{number} is not D3's: {lines[number / 1]!r}")` |
| `split_tests.py:360` | ReplaceBinaryOperator_Sub_FloorDiv#10 | `stop(f"tests/data/syllables.tsv:{number} is not D3's: {lines[number // 1]!r}")` |
| `split_tests.py:360` | ReplaceBinaryOperator_Sub_LShift#10 | `stop(f"tests/data/syllables.tsv:{number} is not D3's: {lines[number << 1]!r}")` |
| `split_tests.py:360` | ReplaceBinaryOperator_Sub_Mod#10 | `stop(f"tests/data/syllables.tsv:{number} is not D3's: {lines[number % 1]!r}")` |
| `split_tests.py:360` | ReplaceBinaryOperator_Sub_Mul#10 | `stop(f"tests/data/syllables.tsv:{number} is not D3's: {lines[number * 1]!r}")` |
| `split_tests.py:360` | ReplaceBinaryOperator_Sub_Pow#10 | `stop(f"tests/data/syllables.tsv:{number} is not D3's: {lines[number ** 1]!r}")` |
| `split_tests.py:360` | ReplaceBinaryOperator_Sub_RShift#10 | `stop(f"tests/data/syllables.tsv:{number} is not D3's: {lines[number >> 1]!r}")` |
| `split_tests.py:361` | ReplaceBinaryOperator_Sub_BitXor#11 | `lines[number ^ 1] = new` |
| `split_tests.py:365` | NumberReplacer#80 | `for number, line in enumerate(lines, 2):` |
| `split_tests.py:365` | NumberReplacer#81 | `for number, line in enumerate(lines, 0):` |
| `split_tests.py:401` | ReplaceComparisonOperator_NotEq_Gt#14 | `if done.returncode > 0:` |
| `split_tests.py:401` | ReplaceComparisonOperator_NotEq_Lt#14 | `if done.returncode < 0:` |
| `split_tests.py:408` | ReplaceBinaryOperator_BitOr_Add#0 | `fixed_md: Path + None = None) -> dict[str, str]:` |
| `split_tests.py:408` | ReplaceBinaryOperator_BitOr_BitAnd#0 | `fixed_md: Path & None = None) -> dict[str, str]:` |
| `split_tests.py:408` | ReplaceBinaryOperator_BitOr_BitXor#0 | `fixed_md: Path ^ None = None) -> dict[str, str]:` |
| `split_tests.py:408` | ReplaceBinaryOperator_BitOr_Div#0 | `fixed_md: Path / None = None) -> dict[str, str]:` |
| `split_tests.py:408` | ReplaceBinaryOperator_BitOr_FloorDiv#0 | `fixed_md: Path // None = None) -> dict[str, str]:` |
| `split_tests.py:408` | ReplaceBinaryOperator_BitOr_LShift#0 | `fixed_md: Path << None = None) -> dict[str, str]:` |
| `split_tests.py:408` | ReplaceBinaryOperator_BitOr_Mod#0 | `fixed_md: Path % None = None) -> dict[str, str]:` |
| `split_tests.py:408` | ReplaceBinaryOperator_BitOr_Mul#0 | `fixed_md: Path * None = None) -> dict[str, str]:` |
| `split_tests.py:408` | ReplaceBinaryOperator_BitOr_Pow#0 | `fixed_md: Path ** None = None) -> dict[str, str]:` |
| `split_tests.py:408` | ReplaceBinaryOperator_BitOr_RShift#0 | `fixed_md: Path >> None = None) -> dict[str, str]:` |
| `split_tests.py:408` | ReplaceBinaryOperator_BitOr_Sub#0 | `fixed_md: Path - None = None) -> dict[str, str]:` |
| `split_tests.py:421` | ReplaceComparisonOperator_NotEq_Gt#16 | `if git(ests, "cat-file", "-e", f"{commit}^{{commit}}", check=False).returncode > 0:` |
| `split_tests.py:421` | ReplaceComparisonOperator_NotEq_Lt#16 | `if git(ests, "cat-file", "-e", f"{commit}^{{commit}}", check=False).returncode < 0:` |
| `split_tests.py:421` | ReplaceFalseWithTrue#3 | `if git(ests, "cat-file", "-e", f"{commit}^{{commit}}", check=True).returncode != 0:` |
| `split_tests.py:425` | ReplaceAndWithOr#11 | `if files_under(case) != sorted(PREPARED) and not (force or set(PREPARED) <= set(files_under(case))):` |
| `split_tests.py:425` | ReplaceComparisonOperator_LtE_IsNot#0 | `if files_under(case) != sorted(PREPARED) and not (force and set(PREPARED) is not set(files_under(case))):` |
| `split_tests.py:425` | ReplaceComparisonOperator_LtE_Lt#0 | `if files_under(case) != sorted(PREPARED) and not (force and set(PREPARED) < set(files_under(case))):` |
| `split_tests.py:425` | ReplaceComparisonOperator_LtE_NotEq#0 | `if files_under(case) != sorted(PREPARED) and not (force and set(PREPARED) != set(files_under(case))):` |
| `split_tests.py:425` | ReplaceComparisonOperator_NotEq_Gt#17 | `if files_under(case) > sorted(PREPARED) and not (force and set(PREPARED) <= set(files_under(case))):` |
| `split_tests.py:425` | ReplaceComparisonOperator_NotEq_Is#8 | `if files_under(case) is sorted(PREPARED) and not (force and set(PREPARED) <= set(files_under(case))):` |
| `split_tests.py:425` | ReplaceComparisonOperator_NotEq_Lt#17 | `if files_under(case) < sorted(PREPARED) and not (force and set(PREPARED) <= set(files_under(case))):` |
| `split_tests.py:427` | ReplaceOrWithAnd#1 | `if (reference.exists() and any((case / p).exists() for p in KEPT)) and not force:` |
| `split_tests.py:429` | AddNot#32 | `if not force and set(files_under(case)) - set(PREPARED) - set(KEPT):` |
| `split_tests.py:429` | ReplaceBinaryOperator_Sub_BitXor#13 | `if force and set(files_under(case)) - set(PREPARED) ^ set(KEPT):` |
| `split_tests.py:457` | ReplaceTrueWithFalse#7 | `(built_case / rel).parent.mkdir(parents=False, exist_ok=True)` |
| `split_tests.py:472` | ReplaceComparisonOperator_NotEq_Gt#19 | `if files_under(built_case) > sorted(PREPARED + KEPT) or files_under(built_ref) != sorted(REFERENCE):` |
| `split_tests.py:472` | ReplaceComparisonOperator_NotEq_Gt#20 | `if files_under(built_case) != sorted(PREPARED + KEPT) or files_under(built_ref) > sorted(REFERENCE):` |
| `split_tests.py:472` | ReplaceComparisonOperator_NotEq_Is#10 | `if files_under(built_case) is sorted(PREPARED + KEPT) or files_under(built_ref) != sorted(REFERENCE):` |
| `split_tests.py:472` | ReplaceComparisonOperator_NotEq_Is#11 | `if files_under(built_case) != sorted(PREPARED + KEPT) or files_under(built_ref) is sorted(REFERENCE):` |
| `split_tests.py:472` | ReplaceComparisonOperator_NotEq_Lt#19 | `if files_under(built_case) < sorted(PREPARED + KEPT) or files_under(built_ref) != sorted(REFERENCE):` |
| `split_tests.py:472` | ReplaceComparisonOperator_NotEq_Lt#20 | `if files_under(built_case) != sorted(PREPARED + KEPT) or files_under(built_ref) < sorted(REFERENCE):` |
| `split_tests.py:472` | ReplaceOrWithAnd#3 | `if files_under(built_case) != sorted(PREPARED + KEPT) and files_under(built_ref) != sorted(REFERENCE):` |
| `split_tests.py:493` | ReplaceTrueWithFalse#10 | `(case / rel).parent.mkdir(parents=False, exist_ok=True)` |
| `split_tests.py:499` | NumberReplacer#94 | `tmp.write_text(json.dumps(record, indent= 3, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")` |
| `split_tests.py:499` | NumberReplacer#95 | `tmp.write_text(json.dumps(record, indent= 1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")` |
| `split_tests.py:499` | ReplaceFalseWithTrue#4 | `tmp.write_text(json.dumps(record, indent=2, ensure_ascii=True, sort_keys=True) + "\n", encoding="utf-8")` |
| `split_tests.py:499` | ReplaceTrueWithFalse#12 | `tmp.write_text(json.dumps(record, indent=2, ensure_ascii=False, sort_keys=False) + "\n", encoding="utf-8")` |
| `split_tests.py:502` | ReplaceTrueWithFalse#13 | `shutil.rmtree(scratch, ignore_errors=False)` |
| `split_tests.py:518` | ReplaceBinaryOperator_BitOr_Add#1 | `def main(argv: list[str] + None = None) -> int:` |
| `split_tests.py:518` | ReplaceBinaryOperator_BitOr_BitAnd#1 | `def main(argv: list[str] & None = None) -> int:` |
| `split_tests.py:518` | ReplaceBinaryOperator_BitOr_BitXor#1 | `def main(argv: list[str] ^ None = None) -> int:` |
| `split_tests.py:518` | ReplaceBinaryOperator_BitOr_Div#1 | `def main(argv: list[str] / None = None) -> int:` |
| `split_tests.py:518` | ReplaceBinaryOperator_BitOr_FloorDiv#1 | `def main(argv: list[str] // None = None) -> int:` |
| `split_tests.py:518` | ReplaceBinaryOperator_BitOr_LShift#1 | `def main(argv: list[str] << None = None) -> int:` |
| `split_tests.py:518` | ReplaceBinaryOperator_BitOr_Mod#1 | `def main(argv: list[str] % None = None) -> int:` |
| `split_tests.py:518` | ReplaceBinaryOperator_BitOr_Mul#1 | `def main(argv: list[str] * None = None) -> int:` |
| `split_tests.py:518` | ReplaceBinaryOperator_BitOr_Pow#1 | `def main(argv: list[str] ** None = None) -> int:` |
| `split_tests.py:518` | ReplaceBinaryOperator_BitOr_RShift#1 | `def main(argv: list[str] >> None = None) -> int:` |
| `split_tests.py:518` | ReplaceBinaryOperator_BitOr_Sub#1 | `def main(argv: list[str] - None = None) -> int:` |
| `split_tests.py:519` | NumberReplacer#96 | `ap = argparse.ArgumentParser(description=__doc__.splitlines()[ 1])` |
| `split_tests.py:519` | NumberReplacer#97 | `ap = argparse.ArgumentParser(description=__doc__.splitlines()[ -1])` |
| `split_tests.py:520` | ReplaceTrueWithFalse#14 | `ap.add_argument("--ests", required=False, type=Path, help="a local esTS clone that holds the pinned commit")` |
| `split_tests.py:528` | ReplaceComparisonOperator_Eq_LtE#7 | `if __name__ <= "__main__":` |

## The survivors, by class

None of the 206 survivors changes an output, a hash or whether a control can fail:

| Class | Survivors |
|---|---|
| A message only (the text of a stop, a print or a help) | 72 |
| A signature, a type annotation, or a default the tests always set | 48 |
| An exit code compared with `< 0` or `> 0` (exit codes are never negative) | 14 |
| Flags of `mkdir` and `rmtree` on folders that exist, or the layout of the JSON | 14 |
| Equivalent on these inputs (`SystemExit(2)`, `>=` where no other value exists, `is` on interned strings, `check=True` where the script stops anyway) | 23 |
| A check another check already makes (the line above `WORDS`, its closing `]`, a one-line `WORD_LISTS` entry) | 15 |
| A state of `--force` no run reaches (only one of `reference/` and the kept tests present) | 10 |
| A self-check that cannot fail on correct outputs (the file lists before the move) | 10 |
