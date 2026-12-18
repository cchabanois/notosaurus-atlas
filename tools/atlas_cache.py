"""The atlas's steps kept (tools/atlas.py): each step's result stored under a key made of what
it reads (the sources' bytes, what the steps before it made, its parameters) and of its
code (its function's code, the code of every function of the build (its module's and those
beside it, tools/atlas_*.py) and the value of every constant it reaches, however deep), so
that a build redoes only the steps whose code or data changed, and gives what a whole build
gives: a result kept is the very object the step made (pickled), and every step is given its
own copy of what it reads (a step that changes its input changes nobody else's). A step reading
another is keyed by what that one made (its result's sha256, kept beside it), not by its key: a
step whose code changed but whose result did not (a helper rewritten, a refactoring) keeps every
step after it, those reading only sources and values keyed as ever.

  cache = Cache(folder, salt="the libraries' versions")
  borders = cache.source("ohm-1914.json", lambda: load(...), cache.file_key(path))
  states = cache.step(past_states, borders, named, year=1914)
  states.get()  # kept: read back; else made (its inputs made or read back first), then kept
"""

import ast
import dis
import hashlib
import inspect
import json
import multiprocessing
import os
import pickle
import sys
import textwrap
import threading
import time
import types
from collections.abc import Callable
from concurrent import futures
from pathlib import Path
from typing import Any

_PICKLE = 5  # one protocol, whatever Python's default becomes: the same bytes, the same key


def _digest(*parts: str | bytes) -> str:
    h = hashlib.sha256()
    for part in parts:
        data = part.encode() if isinstance(part, str) else part
        h.update(len(data).to_bytes(8, "little"))
        h.update(data)
    return h.hexdigest()


def _codes(code: types.CodeType):
    """A code object and those inside it (its functions, lambdas, comprehensions)."""
    yield code
    for const in code.co_consts:
        if isinstance(const, types.CodeType):
            yield from _codes(const)


def _constant(value: Any, root: Path | None) -> str:
    """A constant as its key reads it, the same in every run and every checkout: a set's items
    in order (its repr's follows the strings' hashes, other each run), a path within `root`
    relative to it, a dict's, a list's, a tuple's items so, anything else by its repr."""
    if isinstance(value, (set, frozenset)):
        return f"{type(value).__name__}({sorted(_constant(v, root) for v in value)!r})"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{_constant(k, root)}: {_constant(v, root)}" for k, v in value.items()) + "}"
    if isinstance(value, (list, tuple)):
        return f"{type(value).__name__}[" + ", ".join(_constant(v, root) for v in value) + "]"
    if isinstance(value, Path) and root is not None and value.is_relative_to(root):
        return f"Path({value.relative_to(root).as_posix()!r})"
    return repr(value)


def _code(code: types.CodeType) -> str:
    """A code object as its key reads it: its instructions, each constant one reads by its
    value (the functions inside it so), the names it uses; not its file nor its lines (a
    function moved keys the same), nor its comments (never compiled) nor its docstrings (a
    constant no instruction reads), and read from what Python runs, not from the file (edited
    meanwhile, perhaps)."""
    # (a constant by its value, not by its place among the code's constants: a docstring
    # added shifts them, Python 3.14's; EXTENDED_ARG only says that place is beyond 255)
    instructions = [
        (i.opname, _code(i.argval) if isinstance(i.argval, types.CodeType) else _constant(i.argval, None))
        if i.opcode in dis.hasconst
        else (i.opname, i.arg)
        for i in dis.get_instructions(code)
        if i.opname != "EXTENDED_ARG"
    ]
    return repr((code.co_name, instructions, code.co_names, code.co_varnames, code.co_freevars))


def _parsed(value: Any) -> ast.Module | None:
    """A class's or a function's source parsed, its docstrings left out (its comments, never
    parsed, with them); none when Python has no source for it."""
    try:
        tree = ast.parse(textwrap.dedent(inspect.getsource(value)))
    except (OSError, TypeError, SyntaxError):
        return None
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            first = node.body[0]
            said = first.value.value if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) else None
            if isinstance(said, str):
                node.body = node.body[1:] or [ast.Pass()]
    return tree


def _class(value: type) -> str:
    """A class as its key reads it: its source (`_parsed`), else its repr."""
    tree = _parsed(value)
    return ast.dump(tree) if tree is not None else repr(value)


def _decorators(function: Callable) -> str:
    """A decorated function's decorators as its key reads them: their expressions, their
    arguments (`_parsed`)."""
    tree = _parsed(function)
    defined = tree.body[0] if tree is not None and tree.body else None
    return ast.dump(ast.List(getattr(defined, "decorator_list", []))) if defined else ""


def _folder(value: Any) -> Path | None:
    """The folder of the file a function, a class or a module is defined in; none for what
    Python has no file of (a built-in)."""
    if isinstance(value, types.ModuleType):
        file = getattr(value, "__file__", None)
    elif isinstance(value, types.FunctionType):
        file = value.__code__.co_filename
    else:
        file = getattr(sys.modules.get(getattr(value, "__module__", "")), "__file__", None)
    return Path(file).resolve().parent if file else None


def code_key(function: Callable, root: Path | None = None) -> str:
    """What a step's code is: its function's code, and that of every function of the build it
    names and the value of every constant it names, then of those they name, and so on (a
    helper's change, a list of names', a threshold's: a new key; a comment's or a docstring's,
    none: `_code`). The build's functions: those of its module and of the modules beside it
    (tools/atlas_*.py), named as imported or as a module's (`atlas_shapes.area`). What other
    modules give (shapely, json) is the caller's salt: their versions."""
    module = getattr(function, "__module__", None)
    home = _folder(function)
    seen: dict[str, str] = {}
    pending: list[Callable] = [function]
    done: set[int] = set()
    decorated: set[int] = set()  # (the functions found decorated, by their id)

    def label(value: Any) -> str:
        """A function's or a class's name in the key: its module's too, but the step's own
        (two modules' functions of one name, both keyed)."""
        own = getattr(value, "__module__", None)
        return value.__qualname__ if own == module else f"{own}.{value.__qualname__}"

    while pending:
        current = pending.pop()
        if id(current) in done:
            continue
        done.add(id(current))
        code = getattr(current, "__code__", None)
        if code is None:  # (a class)
            seen[f"{label(current)}()"] = _class(current)
            continue
        defaults = (getattr(current, "__defaults__", None), getattr(current, "__kwdefaults__", None))
        seen[f"{label(current)}()"] = _code(code) + repr(defaults)
        if id(current) in decorated:
            seen[f"{label(current)}()"] += _decorators(current)
        found = getattr(current, "__globals__", {})
        prefix = "" if current.__module__ == module else f"{current.__module__}."
        used = sorted({n for c in _codes(code) for n in c.co_names})
        named: list[tuple[str, Any]] = []
        for name in used:
            value = found.get(name)
            if isinstance(value, types.ModuleType):
                # (a module of the build, its names read as its attributes: those the code names)
                if _folder(value) == home:
                    named += [(f"{value.__name__}.{n}", getattr(value, n)) for n in used if hasattr(value, n)]
            elif name in found:
                named.append((prefix + name, value))
        for name, value in named:
            if name in seen:
                continue
            # (a function decorated, `functools.cache`'s: the one it wraps, and its decorators)
            wrapped = getattr(value, "__wrapped__", None) if not isinstance(value, type) else None
            if isinstance(wrapped, types.FunctionType):
                decorated.add(id(wrapped))
                value = wrapped
            if isinstance(value, (types.FunctionType, type)):
                if _folder(value) == home:
                    pending.append(value)
                continue
            if isinstance(value, types.ModuleType):
                continue
            if callable(value) and not isinstance(value, (dict, list, tuple, set, frozenset)):
                continue  # (another module's function: shapely's `shape`)
            seen[name] = _constant(value, root)
    return _digest(*(f"{name}\n{text}" for name, text in sorted(seen.items())))


class Node:
    """A source or a step's result: its key known before its value, its value made only when
    asked (a step whose key is kept never reads what it was made from)."""

    key: str
    name: str

    def get(self) -> Any:
        raise NotImplementedError

    def content(self) -> str:
        """What a step reading it is keyed by: what it holds (a source's or a value's key is)."""
        return self.key

    def known_content(self) -> str | None:
        """`content`, when known without making anything: always, for a source or a value."""
        return self.key


class Source(Node):
    """A file read (or downloaded) by `load`, its key what it holds."""

    def __init__(self, name: str, load: Callable[[], Any], key: str):
        self.name, self._load, self.key = name, load, key

    def get(self) -> Any:
        return self._load()  # read again for each step: its own copy


class Value(Node):
    """A value made outside the cache (a list kept in git, a parameter), its key its pickle."""

    def __init__(self, name: str, value: Any):
        self.name, self._bytes = name, pickle.dumps(value, protocol=_PICKLE)
        self.key = _digest("value", self._bytes)

    def get(self) -> Any:
        return pickle.loads(self._bytes)


class Step(Node):
    """A step: its key its function's code, its salt, its parameters and what its inputs hold
    (`content`: a step's, its result's sha256, known once it is made or read back, or from the
    record kept beside its result: no step made nor read for it)."""

    def __init__(self, cache: "Cache", function: Callable, inputs: tuple[Node, ...], params: dict, name: str):
        self._cache, self._function, self._inputs, self._params, self.name = cache, function, inputs, params, name
        self._bytes: bytes | None = None
        self._key: str | None = None
        self._content: str | None = None
        self._head = (function.__qualname__, cache.salt, cache.code(function), repr(sorted(params.items())))

    def _keyed(self, contents: list[str]) -> str:
        name, salt, code, params = self._head
        return _digest("step", name, salt, code, *contents, params)

    @property
    def key(self) -> str:
        """Its key, its inputs' contents found first (each read back, or made, when not recorded)."""
        if self._key is None:
            self._key = self._keyed([i.content() for i in self._inputs])
        return self._key

    def known_key(self) -> str | None:
        """Its key when its inputs' contents are known without making anything; else none."""
        if self._key is None:
            contents = [i.known_content() for i in self._inputs]
            if any(c is None for c in contents):
                return None
            self._key = self._keyed(contents)  # type: ignore[arg-type]
        return self._key

    def known_content(self) -> str | None:
        if self._content is None:
            key = self.known_key()
            if key is not None:
                self._content = self._cache.recorded(key)
        return self._content

    def content(self) -> str:
        if self._content is None and self.known_content() is None:
            _pickled(self)  # (read back or made: its content found then)
        assert self._content is not None
        return self._content

    def get(self) -> Any:
        if self._bytes is None:
            self._bytes = self._cache.load(self)
        return pickle.loads(self._bytes)

    def make(self) -> bytes:
        # (its inputs read or made first: not counted in its time)
        made, self._cache.seconds[self.name] = _timed(self._function, [i.get() for i in self._inputs], self._params)
        return made


def _result(data: bytes) -> str:
    """A step's result as the steps reading it are keyed: its pickle's sha256 (a result pickled
    otherwise each run, a set of strings', only keys them otherwise: made again, never mistaken)."""
    return hashlib.sha256(data).hexdigest()


def _made_from_pickles(function: Callable, inputs: list[bytes], params: dict) -> tuple[bytes, float]:
    """A step made in a process of its own from its inputs as pickled (`_timed`)."""
    return _timed(function, [pickle.loads(i) for i in inputs], params)


def _pickled(node: Node) -> bytes:
    """What a node holds, as pickled: a step's or a value's own bytes (no copy made), a source
    read and pickled."""
    if isinstance(node, Step) and node._bytes is None:
        node._bytes = node._cache.load(node)  # (read back or made, never unpickled here)
    held = getattr(node, "_bytes", None)
    return held if held is not None else pickle.dumps(node.get(), protocol=_PICKLE)


def _timed(function: Callable, inputs: list, params: dict) -> tuple[bytes, float]:
    """A step's function run (here, or in a process of its own): its result pickled, and how
    long it took."""
    started = time.monotonic()
    made = pickle.dumps(function(*inputs, **params), protocol=_PICKLE)
    return made, time.monotonic() - started


class Cache:
    """The steps' results kept in `folder` (none: every step made, nothing kept), one file
    each, by its key; `salt` what else a result depends on (the libraries' versions)."""

    def __init__(self, folder: Path | None, salt: str = "", root: Path | None = None):
        self.folder, self.salt, self.root = folder, salt, root
        self.made: list[str] = []  # the steps made this time, by their names
        self.seconds: dict[str, float] = {}  # each one's own time (not its inputs')
        self.kept: list[str] = []  # and those read back
        self._codes: dict[int, str] = {}
        self._hashes: dict[str, list] = {}
        if folder:
            folder.mkdir(parents=True, exist_ok=True)
            try:
                self._hashes = json.loads((folder / "hashes.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self._hashes = {}

    def code(self, function: Callable) -> str:
        if id(function) not in self._codes:
            self._codes[id(function)] = code_key(function, self.root)
        return self._codes[id(function)]

    def file_key(self, path: Path) -> str:
        """What a file holds (its bytes' hash), hashed again only when its size or date changed."""
        stat = path.stat()
        known = self._hashes.get(str(path.resolve()))
        if known and known[:2] == [stat.st_size, stat.st_mtime_ns]:
            return known[2]
        key = hashlib.sha256(path.read_bytes()).hexdigest()
        self._hashes[str(path.resolve())] = [stat.st_size, stat.st_mtime_ns, key]
        if self.folder:
            self._write(self.folder / "hashes.json", json.dumps(self._hashes, indent=0).encode())
        return key

    def source(self, name: str, load: Callable[[], Any], key: str) -> Source:
        return Source(name, load, _digest("source", key))

    def value(self, name: str, value: Any) -> Value:
        return Value(name, value)

    def step(self, function: Callable, *inputs: Node, name: str | None = None, **params: Any) -> Step:
        return Step(self, function, inputs, params, name or function.__name__)

    def make_all(self, steps: list[Step], workers: int) -> None:
        """Steps made side by side, each in a process of its own (`workers` at once at most:
        each holds what it reads and makes), the result each the same as made alone; those kept
        are read back when asked, as ever. A step reading another of them is made once that one
        is; the first in `steps`' order ready is started first. Their inputs are read (or made)
        here, one step's as it starts, and sent as pickled: a step's or a value's own bytes,
        never a copy of their objects here for each step running (the countries' shapes, a
        gigabyte unpickled, read by every year)."""
        # (those whose key is known and kept read back when asked; the others, their inputs maybe
        # being made here, keyed once they are)
        todo = [s for s in steps if s._bytes is None and not self._kept(s.known_key())]
        if workers < 2 or len(todo) < 2:
            return  # (each made when asked)
        # (spawned: the same on every system and Python, no lock of this process's threads copied)
        context = multiprocessing.get_context("spawn")
        with futures.ProcessPoolExecutor(min(workers, len(todo)), mp_context=context) as pool:
            running: dict = {}
            while todo or running:
                waiting = {id(s) for s in todo} | {id(s) for s in running.values()}
                ready = [s for s in todo if not any(id(i) in waiting for i in s._inputs)]
                while ready and len(running) < workers:
                    step = ready.pop(0)
                    todo.remove(step)
                    # (its key known now its inputs are: kept after all when one was made the same)
                    if self._kept(step.key):
                        continue
                    inputs = [_pickled(i) for i in step._inputs]
                    running[pool.submit(_made_from_pickles, step._function, inputs, step._params)] = step
                if not running:
                    continue
                done, _ = futures.wait(running, return_when=futures.FIRST_COMPLETED)
                for future in done:
                    step = running.pop(future)
                    step._bytes, self.seconds[step.name] = future.result()
                    self.made.append(step.name)
                    self._kept_as(step, step._bytes, made=True)

    def _file(self, step: Step) -> Path | None:
        return self.folder / f"{step.key}.pickle" if self.folder else None

    def _kept(self, key: str | None) -> bool:
        return bool(self.folder and key and (self.folder / f"{key}.pickle").is_file())

    def recorded(self, key: str) -> str | None:
        """What the step of this key made, as recorded beside its result (its sha256); none when
        not kept, or kept by a build before records (read back then, recorded)."""
        if not self._kept(key):
            return None
        assert self.folder is not None
        try:
            return (self.folder / f"{key}.sha256").read_text(encoding="utf-8").strip() or None
        except OSError:
            return None

    def _kept_as(self, step: Step, data: bytes, made: bool) -> None:
        """A step's result known: its content, and kept with it, made (written whole, its record
        after it: a record never without what it says) or read back (its record written when a
        build before records kept none)."""
        step._content = _result(data)
        if self.folder:
            record = self.folder / f"{step.key}.sha256"
            if made:
                self._write(self.folder / f"{step.key}.pickle", data)
            if made or self.recorded(step.key) != step._content:
                self._write(record, step._content.encode())

    def load(self, step: Step) -> bytes:
        file = self._file(step)
        made = not (file and file.is_file())
        if made:
            data = step.make()
            self.made.append(step.name)
        else:
            assert file is not None
            self.kept.append(step.name)
            data = file.read_bytes()
        self._kept_as(step, data, made=made)
        return data

    @staticmethod
    def _write(file: Path, data: bytes) -> None:
        """Written whole or not at all (a build stopped halfway leaves no half a result)."""
        # (each thread its own: the steps run side by side, two may make the same one)
        part = file.with_name(f"{file.name}.{os.getpid()}.{threading.get_ident()}.part")
        part.write_bytes(data)
        # Windows refuses a replace for a moment while another thread replaces the same file
        # (PermissionError, "Access is denied"; Linux and macOS never do): tried again
        for wait in (0.05, 0.1, 0.2, 0.4, 0.8):
            try:
                part.replace(file)
                return
            except PermissionError:
                time.sleep(wait)
        part.replace(file)
