"""tools/atlas_cache.py: an atlas step is made again when what it reads or its code changes,
read back otherwise; small synthetic steps, no atlas built."""

import importlib.util
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # (inspect finds a function's source by its module)
    spec.loader.exec_module(module)
    return module


atlas_cache = _load("atlas_cache", ROOT / "tools" / "atlas_cache.py")

STEPS = """
import functools
from pathlib import Path

LIMIT = 2
NAMES = ["Saône", "Somme"]
UNUSED = 1
HERE = Path({root!r}) / "data.json"

def helper(x):
    return x * LIMIT

def double(data):
    return [helper(x) for x in data]

def named(data):
    return [n for n in NAMES if n] + [len(data), HERE.name]

def other(data):
    return UNUSED

class Box:
    '''A box.'''

    def __init__(self, x):
        self.x = x  # its value

@functools.lru_cache(maxsize=8)
def cached(x):
    '''Kept.'''
    return x + 1

def scaled(data):
    '''Each scaled.'''
    # (a comment)
    def by(x, factor=3):
        '''By the factor.'''
        return x * factor
    return [by(cached(Box(x).x)) for x in data]
"""


def steps(tmp_path: Path, name: str = "steps", root: Path | None = None, **changes: str):
    """A module of steps written in `tmp_path`, `changes` replacing a line of it."""
    text = STEPS.format(root=str(root or tmp_path))
    for old, new in changes.items():
        text = text.replace(old, new)
    path = tmp_path / f"{name}.py"
    path.write_text(textwrap.dedent(text), encoding="utf-8")
    return _load(name, path)


def build(cache_dir: Path, module, data: list, step: str = "double", root: Path | None = None, **params):
    cache = atlas_cache.Cache(cache_dir, salt="test", root=root)
    function = getattr(module, step)
    source = cache.value("data", data)
    made = cache.step(function, source, **params)
    return made.get(), cache.made, made.key


def test_a_step_is_read_back_when_nothing_changed(tmp_path):
    module = steps(tmp_path)
    first, made, key = build(tmp_path / "cache", module, [1, 2])
    again, made_again, key_again = build(tmp_path / "cache", module, [1, 2])
    assert first == again == [2, 4]
    assert made == ["double"] and made_again == [] and key == key_again


def test_a_step_made_is_timed_without_its_inputs(tmp_path):
    """Each step made has its own time (where a build's time goes), not the time of the steps
    it reads, made first."""
    import time as clock

    cache = atlas_cache.Cache(tmp_path / "cache", salt="test")
    slow = cache.step(lambda: clock.sleep(0.3) or [1], name="slow")
    quick = cache.step(lambda data: data * 2, slow, name="quick")
    assert quick.get() == [1, 1]
    assert cache.made == ["slow", "quick"]
    assert cache.seconds["slow"] >= 0.3 and cache.seconds["quick"] < 0.1


def test_steps_made_side_by_side_are_as_made_alone(tmp_path, monkeypatch):
    """The past's years made side by side, each in a process of its own: each result the
    same as made alone, kept as one is, timed; a step kept already read back, not made."""
    # (the processes import the steps' module and atlas_cache, as tools/atlas.py's find them)
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    module = steps(tmp_path, name="side_steps")
    alone = [build(tmp_path / "alone", module, data)[0] for data in ([1], [2, 3], [4])]
    build(tmp_path / "cache", module, [4])  # (kept already)
    cache = atlas_cache.Cache(tmp_path / "cache", salt="test")
    made = [cache.step(module.double, cache.value("data", data), name=f"double {data}") for data in ([1], [2, 3], [4])]
    cache.make_all(made, workers=2)
    assert sorted(cache.made) == ["double [1]", "double [2, 3]"] and set(cache.seconds) == set(cache.made)
    assert [step.get() for step in made] == alone == [[2], [4, 6], [8]]
    again = atlas_cache.Cache(tmp_path / "cache", salt="test")
    assert [again.step(module.double, again.value("data", d)).get() for d in ([1], [2, 3])] == [[2], [4, 6]]
    assert again.made == []


def test_steps_reading_each_other_made_side_by_side_in_order(tmp_path, monkeypatch):
    """A past year's two steps (its shapes, then their writing) made side by side with the
    other years': each the same as made alone, a step made only once the one it reads is."""
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    module = steps(tmp_path, name="chained_steps")
    cache = atlas_cache.Cache(tmp_path / "cache", salt="test")
    made = []
    for data in ([1], [2, 3], [4]):
        first = cache.step(module.double, cache.value("data", data), name=f"double {data}")
        made += [first, cache.step(module.scaled, first, name=f"scaled {data}")]
    cache.make_all(made, workers=2)
    assert [step.get() for step in made] == [[2], [9], [4, 6], [15, 21], [8], [27]]
    assert sorted(cache.made) == sorted(step.name for step in made)
    for data in ([1], [2, 3], [4]):
        assert cache.made.index(f"double {data}") < cache.made.index(f"scaled {data}")


def test_a_step_is_made_again_when_its_input_changes(tmp_path):
    module = steps(tmp_path)
    build(tmp_path / "cache", module, [1, 2])
    value, made, _ = build(tmp_path / "cache", module, [1, 3])
    assert value == [2, 6] and made == ["double"]


def test_a_step_is_made_again_when_its_parameters_change(tmp_path):
    module = steps(tmp_path)
    cache = atlas_cache.Cache(tmp_path / "cache")
    data = cache.value("data", [1])
    assert cache.step(module.double, data).key == cache.step(module.double, data).key
    assert cache.step(min, data, default=1).key != cache.step(min, data, default=2).key


@pytest.mark.parametrize(
    "change",
    [
        {"    return [helper(x) for x in data]": "    return [helper(x) + 0 for x in data]"},  # its own code
        {"    return x * LIMIT": "    return LIMIT * x"},  # a helper's it calls
        {"LIMIT = 2": "LIMIT = 3"},  # a constant its helper reads
    ],
)
def test_a_step_is_made_again_when_its_code_changes(tmp_path, change):
    build(tmp_path / "cache", steps(tmp_path, "before"), [1, 2])
    changed = steps(tmp_path, "after", **change)
    value, made, _ = build(tmp_path / "cache", changed, [1, 2])
    assert made == ["double"]
    assert value == changed.double([1, 2])


def test_a_list_of_names_changed_makes_again_only_the_steps_reading_it(tmp_path):
    before = steps(tmp_path, "names")
    build(tmp_path / "cache", before, [1], step="named")
    build(tmp_path / "cache", before, [1], step="double")
    after = steps(tmp_path, "names_after", **{'NAMES = ["Saône", "Somme"]': 'NAMES = ["Saône", "Somme", "Loire"]'})
    value, made, _ = build(tmp_path / "cache", after, [1], step="named")
    assert value == ["Saône", "Somme", "Loire", 1, "data.json"] and made == ["named"]
    assert build(tmp_path / "cache", after, [1], step="double")[1] == []  # (it reads no names)


def test_what_a_step_never_reads_changes_nothing(tmp_path):
    build(tmp_path / "cache", steps(tmp_path, "unused"), [1])
    changed = steps(tmp_path, "unused_after", **{"UNUSED = 1": "UNUSED = 2"})
    assert build(tmp_path / "cache", changed, [1])[1] == []


def test_a_path_within_the_root_keys_the_same_in_every_checkout(tmp_path):
    one, two = tmp_path / "one", tmp_path / "two"
    one.mkdir(), two.mkdir()
    keys = [
        build(tmp_path / "cache", steps(folder, f"checkout_{folder.name}", root=folder), [1], step="named", root=folder)
        for folder in (one, two)
    ]
    assert keys[0][2] == keys[1][2] and keys[1][1] == []


def test_a_step_made_after_another_keys_by_the_one_before(tmp_path):
    module = steps(tmp_path)

    def run(data: list) -> tuple[list, list]:
        cache = atlas_cache.Cache(tmp_path / "cache", salt="test")
        first = cache.step(module.double, cache.value("data", data))
        second = cache.step(module.double, first, name="again")
        return second.get(), cache.made

    assert run([1]) == ([4], ["double", "again"])
    assert run([1]) == ([4], [])  # (the first step never read: the second is kept)
    assert run([2]) == ([8], ["double", "again"])


def test_every_step_reads_its_own_copy(tmp_path):
    cache = atlas_cache.Cache(None)
    shared = cache.step(list, cache.value("data", [1, 2]))
    shared.get().append(3)
    assert shared.get() == [1, 2]  # (a step changing what it reads changes nobody else's)


def test_a_source_keys_by_its_bytes(tmp_path):
    """A source changed (its date with it): keyed again by its bytes. Its date set apart as a
    download's would be: written twice in the same instant, the same size, a coarse clock
    (Windows) gave it the same date, and its hash was taken as known."""
    cache = atlas_cache.Cache(tmp_path / "cache")
    file = tmp_path / "source.json"
    file.write_text("[1]")
    os.utime(file, ns=(1_000_000_000, 1_000_000_000))
    before = cache.source("source", lambda: None, cache.file_key(file)).key
    file.write_text("[2]")
    os.utime(file, ns=(2_000_000_000, 2_000_000_000))
    assert cache.source("source", lambda: None, cache.file_key(file)).key != before


def test_the_salt_keys_the_steps(tmp_path):
    module = steps(tmp_path)
    keys = []
    for salt in ("shapely 2.1", "shapely 2.2"):
        cache = atlas_cache.Cache(tmp_path / "cache", salt=salt)
        keys.append(cache.step(module.double, cache.value("data", [1])).key)
    assert keys[0] != keys[1]


def test_a_comment_or_a_function_moved_keys_the_same(tmp_path):
    before = steps(tmp_path, "moved")
    after = steps(tmp_path, "moved_after", **{"def helper(x):": "# a comment\n\n\ndef helper(x):"})
    assert atlas_cache.code_key(before.double) == atlas_cache.code_key(after.double)


@pytest.mark.parametrize(
    "change",
    [
        {"    # (a comment)": "    # (a comment, said otherwise)"},
        {"'''Each scaled.'''": "'''Each one scaled.'''"},  # its docstring
        {"'''By the factor.'''": "'''By its factor.'''"},  # a function's in it
        {"        '''By the factor.'''\n": ""},  # gone (Python 3.14: its constants shifted)
        {"'''Kept.'''": "'''Kept, said otherwise.'''"},  # a helper's
        {"self.x = x  # its value": "self.x = x  # the value"},  # a class's comment
        {"    '''A box.'''\n": ""},  # its docstring, gone
    ],
)
def test_a_comment_or_a_docstring_changed_makes_no_step_again(tmp_path, change):
    """A step is keyed by its code, not its words: #80's ".json" to ".cbor" in docstrings made
    every past year and the sea ways again (23 minutes of the next pull request's run)."""
    build(tmp_path / "cache", steps(tmp_path, "documented"), [1, 2], step="scaled")
    assert build(tmp_path / "cache", steps(tmp_path, "documented_after", **change), [1, 2], step="scaled")[1] == []


@pytest.mark.parametrize(
    "change",
    [
        {"        return x * factor": "        return x * factor + 0"},  # a function's in it
        {"def by(x, factor=3):": "def by(x, factor=4):"},  # its default
        {"self.x = x  # its value": "self.x = -x  # its value"},  # a class's code
        {"    return x + 1": "    return x + 2"},  # a decorated helper's code
        {"maxsize=8": "maxsize=9"},  # its decorator's
    ],
)
def test_a_change_of_the_code_in_a_step_or_what_it_reaches_makes_it_again(tmp_path, change):
    build(tmp_path / "cache", steps(tmp_path, "reached"), [1, 2], step="scaled")
    changed = steps(tmp_path, "reached_after", **change)
    value, made, _ = build(tmp_path / "cache", changed, [1, 2], step="scaled")
    assert made == ["scaled"] and value == changed.scaled([1, 2])


HELPERS = """
LIMIT = 2

def helper(x):
    '''Doubled.'''
    # (a comment)
    return x * LIMIT
"""

CROSSED = """
import helpers
from helpers import helper

def imported(data):
    return [helper(x) for x in data]

def attribute(data):
    return [helpers.helper(x) for x in data]
"""


def crossed(folder: Path, **changes: str):
    """A module of steps calling a function of another module beside it (as tools/atlas.py's
    steps call atlas_past's, atlas_world's…), both written in `folder`, `changes` replacing a
    line of the other."""
    folder.mkdir()
    text = HELPERS
    for old, new in changes.items():
        text = text.replace(old, new)
    (folder / "helpers.py").write_text(textwrap.dedent(text), encoding="utf-8")
    (folder / "crossed.py").write_text(textwrap.dedent(CROSSED), encoding="utf-8")
    _load("helpers", folder / "helpers.py")  # (the one crossed.py imports)
    return _load("crossed", folder / "crossed.py")


@pytest.mark.parametrize("step", ["imported", "attribute"])  # (`from helpers import helper`, `helpers.helper`)
@pytest.mark.parametrize(
    ("change", "made"),
    [
        ({"    return x * LIMIT": "    return LIMIT * x"}, True),  # its code
        ({"LIMIT = 2": "LIMIT = 3"}, True),  # a constant it reads
        ({"'''Doubled.'''": "'''Twice.'''"}, False),  # its docstring
        ({"    # (a comment)": "    # (a comment, said otherwise)"}, False),
    ],
)
def test_a_function_of_another_module_of_the_build_keys_the_step(tmp_path, step, change, made):
    """A step calling a function of another module of the build (tools/atlas_*.py) is made
    again when that function's code or a constant it reads changes (its result never served
    stale), not when its docstring or a comment does."""
    build(tmp_path / "cache", crossed(tmp_path / "before"), [1, 2], step=step)
    changed = crossed(tmp_path / "after", **change)
    value, remade, _ = build(tmp_path / "cache", changed, [1, 2], step=step)
    assert remade == ([step] if made else [])
    assert value == getattr(changed, step)([1, 2])


def test_a_set_keys_the_same_in_every_run(tmp_path):
    """A set's repr follows its strings' hashes (PYTHONHASHSEED): other in each process."""
    script = (
        f"import sys; sys.path.insert(0, {str(ROOT / 'tools')!r}); import atlas_cache\n"
        "KINDS = {'Island', 'Island group', 'Peninsula', 'Desert', 'Plain', 'Range/mtn'}\n"
        "def kind(x):\n    return x in KINDS or x in {'Gulf', 'Bay', 'Strait', 'Sound'}\n"
        "print(atlas_cache.code_key(kind))\n"
    )
    module = tmp_path / "kinds.py"
    module.write_text(script, encoding="utf-8")
    keys = {
        subprocess.run(
            [sys.executable, str(module)], env={"PYTHONHASHSEED": str(seed)}, capture_output=True, text=True, check=True
        ).stdout
        for seed in range(6)
    }
    assert len(keys) == 1


def test_a_replace_refused_for_a_moment_is_tried_again(tmp_path, monkeypatch):
    """Windows refuses a replace for a moment while another thread replaces the same file
    ("Access is denied"; it failed test_the_same_step_written_by_two_threads_at_once on
    Windows, #830's run, 2026-11-28): tried again, the step written, nothing left over."""
    replace = Path.replace
    refused = []

    def busy_once(self, target):
        if not refused:
            refused.append(target)
            raise PermissionError(13, "Access is denied")
        return replace(self, target)

    monkeypatch.setattr(Path, "replace", busy_once)
    file = tmp_path / "step.pickle"
    atlas_cache.Cache._write(file, b"made")
    assert refused == [file]
    assert file.read_bytes() == b"made"
    assert [p.name for p in tmp_path.iterdir()] == ["step.pickle"]


def test_the_same_step_written_by_two_threads_at_once(tmp_path, monkeypatch):
    """Steps run side by side: two threads making the same one each write it whole, neither
    losing its file to the other (they once shared one, the second replace then failing)."""
    import threading

    both = threading.Barrier(2, timeout=5)
    replace = Path.replace
    waited = set()
    one = threading.Lock()
    refused = []

    def together(self, target):
        # Each has written its part: then both replace, at once. Only its first replace waits
        # for the other: one Windows refused is tried again alone (_write)
        if threading.get_ident() not in waited:
            waited.add(threading.get_ident())
            both.wait()
            with one:  # one of the two refused, as Windows does (#830's run), on every system
                if not refused:
                    refused.append(threading.get_ident())
                    raise PermissionError(13, "Access is denied")
        return replace(self, target)

    monkeypatch.setattr(Path, "replace", together)
    file = tmp_path / "step.pickle"
    failed = []

    def write(data):
        try:
            atlas_cache.Cache._write(file, data)
        except OSError as e:
            failed.append(e)

    threads = [threading.Thread(target=write, args=(b"made",)) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(refused) == 1 and failed == []  # refused once, tried again
    assert file.read_bytes() == b"made"
    assert [p.name for p in tmp_path.iterdir()] == ["step.pickle"]


def _chain(cache_dir: Path, module, data: list) -> tuple[list, list]:
    """A step (`double`), and one reading it (`again`, `scaled`, its code never changed here): the
    second's result, the steps made."""
    cache = atlas_cache.Cache(cache_dir, salt="test")
    first = cache.step(module.double, cache.value("data", data))
    second = cache.step(module.scaled, first, name="again")
    return second.get(), cache.made


def test_a_step_changed_whose_result_is_not_keeps_the_steps_after_it(tmp_path):
    """A step is keyed by what the steps it reads made, not by their keys: one whose code changed
    but whose result did not (a helper rewritten the same) is made again, the one reading it
    kept (the build's later steps, seaways', remade for nothing: minutes)."""
    assert _chain(tmp_path / "cache", steps(tmp_path), [1]) == ([9], ["double", "again"])
    rewritten = steps(tmp_path, name="rewritten", **{"return x * LIMIT": "return LIMIT * x"})
    assert _chain(tmp_path / "cache", rewritten, [1]) == ([9], ["double"])


def test_a_step_changed_whose_result_is_too_makes_the_steps_after_it_again(tmp_path):
    assert _chain(tmp_path / "cache", steps(tmp_path), [1]) == ([9], ["double", "again"])
    tripled = steps(tmp_path, name="tripled", **{"LIMIT = 2": "LIMIT = 3"})
    assert _chain(tmp_path / "cache", tripled, [1]) == ([12], ["double", "again"])


def test_a_result_pickled_otherwise_each_time_is_made_again_never_mistaken(tmp_path):
    """A result whose pickle differs each time it is made (a set of strings' order, a draw): the
    steps reading it made again from it, never read back as made from the other."""
    draws = steps(tmp_path, name="draws", **{"return x * LIMIT": "import random; return random.randrange(10**9)"})
    first, made = _chain(tmp_path / "cache", draws, [1])
    assert made == ["double", "again"]
    changed = steps(
        tmp_path, name="changed", **{"return x * LIMIT": "import random; return random.randrange(10**9) + 0"}
    )
    second, made = _chain(tmp_path / "cache", changed, [1])
    assert made == ["double", "again"] and second != first


def test_a_cache_kept_before_records_is_read_back_and_recorded(tmp_path):
    """Results kept by a build before records (no `<key>.sha256`): a step reading one reads it
    back, records what it holds, and keys by it as ever after."""
    module = steps(tmp_path)
    assert _chain(tmp_path / "cache", module, [1]) == ([9], ["double", "again"])
    for record in (tmp_path / "cache").glob("*.sha256"):
        record.unlink()
    assert _chain(tmp_path / "cache", module, [1]) == ([9], [])
    assert len(list((tmp_path / "cache").glob("*.sha256"))) == 2


def test_steps_made_side_by_side_keep_the_steps_after_a_result_unchanged(tmp_path, monkeypatch):
    """Side by side (the past's years), as alone: a year's first step rewritten the same made
    again, its second kept."""
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.syspath_prepend(str(ROOT / "tools"))

    def years(module) -> list:
        cache = atlas_cache.Cache(tmp_path / "cache", salt="test")
        made = []
        for data in ([1], [2, 3], [4]):
            first = cache.step(module.double, cache.value("data", data), name=f"double {data}")
            made += [first, cache.step(module.scaled, first, name=f"scaled {data}")]
        cache.make_all(made, workers=2)
        return [step.get() for step in made], sorted(cache.made)

    before, made = years(steps(tmp_path, name="year_steps"))
    assert len(made) == 6
    after, made = years(steps(tmp_path, name="year_steps_rewritten", **{"return x * LIMIT": "return LIMIT * x"}))
    assert after == before and made == ["double [1]", "double [2, 3]", "double [4]"]
