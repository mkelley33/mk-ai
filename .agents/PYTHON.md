# Python

Rules for any Python code.

**Defaults, not mandates:** the tools named here are the defaults for a new project. In an existing project, what
`pyproject.toml` already configures decides.

## Tooling

- **`uv` runs everything:** `uv run`, `uv add`, `uv sync`. `pip` and a global `python` stay out of it, so every command
  uses the project's locked environment.
- **Ruff formats and lints:** `uv run ruff format .` then `uv run ruff check .`. Its settings in `pyproject.toml`
  settle every style question.
- **A type checker runs in strict mode** — pyright or mypy, whichever the project configures.
- **The language level is the project's:** read `requires-python` in `pyproject.toml` and use the syntax that version
  offers.

## Types

- **Every function signature is fully annotated,** parameters and return value, `-> None` included.
- **Modern annotation syntax:** built-in generics and unions (`list[str]`, `dict[str, int]`, `str | None`), and
  abstract parameter types from `collections.abc` (`Sequence`, `Mapping`, `Iterable`, `Callable`).
- **`object` instead of `Any`:** a value of unknown type is annotated `object` and narrowed with `isinstance` before
  use.
- **Structured data gets a declared shape:** a frozen dataclass for a value the code owns
  (`@dataclass(frozen=True, slots=True)`), a `TypedDict` for a dict whose shape something else dictates, such as JSON.
- **A closed set of values is an `Enum` or a `Literal`.**
- **An interface the code owns is a `typing.Protocol`,** declared beside the code that depends on it, so a database,
  clock, or HTTP client plugs in from outside and a test passes a fake.

## Idioms

- **`pathlib.Path` for every filesystem path,** built with `/`.
- **Comprehensions and generator expressions** for a transform or a filter; a plain `for` loop once the body needs
  statements.
- **`zip(..., strict=True)`** when the sequences must be the same length.
- **Default arguments are immutable:** default to `None` and build the list or dict inside the function.
- **`logging` for diagnostics, `print` for a command's actual output.** Create the logger with
  `logging.getLogger(__name__)`.
- **A script has a `main() -> int`** behind `if __name__ == "__main__":`, so importing the module runs nothing and a
  test can call `main` directly.
- **A leading underscore marks what a module keeps to itself.** Everything without one is public interface.

## Errors

- **Raise the built-in that fits** (`ValueError`, `TypeError`, `LookupError`), or a project exception derived from one
  base class when callers need to tell failures apart.
- **Chain when translating:** `raise ConfigError(f"cannot read {path}") from error` keeps the original traceback.
- **A message names the value at fault and the form it should take.**

## Docstrings

- **Google style on every module, class, and public function:** one summary line, then `Args:`, `Returns:`, and
  `Raises:` where they apply. The annotations carry the types, so the docstring states meaning.

## Testing

- **pytest,** with tests in `tests/` as `test_<module>.py` and plain `assert` statements.
- **Built-in fixtures isolate a test:** `tmp_path` for files, `monkeypatch` for environment variables and the working
  folder, `capsys` for output.
- **`pytest.mark.parametrize` for the same behavior over several inputs.**
- **`pytest.raises(..., match=...)` for a failure path,** asserting on the message as well as the type.
- **Pass a fake through a parameter** in preference to patching a name inside the module under test.
