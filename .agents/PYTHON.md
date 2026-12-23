# Python

These rules apply to any Python code.

**Defaults, not mandates.** The tools named here are the defaults for a new project. In an existing project, use what
`pyproject.toml` already configures.

## Tooling

- **`uv` runs every command:** `uv run`, `uv add`, and `uv sync`. Do not call `pip` or a global `python`, so that every
  command uses the project's locked environment.
- **Ruff formats and lints.** Run `uv run ruff format .`, then `uv run ruff check .`. Ruff's settings in
  `pyproject.toml` decide every style question.
- **A type checker runs in strict mode.** Use pyright or mypy, whichever the project configures.
- **The project sets the language level.** Read `requires-python` in `pyproject.toml` and use the syntax that version
  offers.

## Types

- **Annotate every function signature in full,** both the parameters and the return value, including `-> None`.
- **Use modern annotation syntax.** Write built-in generics and unions, such as `list[str]`, `dict[str, int]`, and
  `str | None`. Take abstract parameter types from `collections.abc`, such as `Sequence`, `Mapping`, `Iterable`, and
  `Callable`.
- **Use `object` instead of `Any`.** Annotate a value of unknown type as `object` and narrow it with `isinstance` before
  use.
- **Structured data has a declared shape.** Use a frozen dataclass, `@dataclass(frozen=True, slots=True)`, for a value
  the code owns. Use a `TypedDict` for a dict whose shape something else decides, such as JSON.
- **A closed set of values is an `Enum` or a `Literal`.**
- **An interface the code owns is a `typing.Protocol`,** declared beside the code that depends on it. A database, clock,
  or HTTP client is then supplied from outside, and a test passes a fake.

## Idioms

- **Use `pathlib.Path` for every filesystem path,** and join paths with `/`.
- **Use a comprehension or a generator expression** for a transform or a filter, and a plain `for` loop once the body
  needs statements.
- **Call `zip(..., strict=True)`** when the sequences must be the same length.
- **Default arguments are immutable.** Default to `None` and build the list or dict inside the function.
- **Use `logging` for diagnostics and `print` for a command's output.** Create the logger with
  `logging.getLogger(__name__)`.
- **A script has a `main() -> int`** called under `if __name__ == "__main__":`, so importing the module runs nothing and
  a test can call `main` directly.
- **A leading underscore marks a name as private to its module.** Every name without one is part of the public
  interface.

## Errors

- **Raise the built-in exception that fits,** such as `ValueError`, `TypeError`, or `LookupError`. When callers need to
  tell failures apart, raise a project exception derived from one base class.
- **Chain an exception when translating it.** `raise ConfigError(f"cannot read {path}") from error` keeps the original
  traceback.
- **An error message names the value at fault and the form it should take.**

## Docstrings

- **Write a Google-style docstring on every module, class, and public function.** It has one summary line, then `Args:`,
  `Returns:`, and `Raises:` where they apply. The annotations state the types, so the docstring states the meaning.

## Testing

- **pytest runs the tests.** Put them in `tests/` as `test_<module>.py` and write plain `assert` statements.
- **Built-in fixtures isolate a test:** `tmp_path` for files, `monkeypatch` for environment variables and the working
  folder, and `capsys` for output.
- **Use `pytest.mark.parametrize` to test the same behavior over several inputs.**
- **Use `pytest.raises(..., match=...)` for a failure path,** so the test asserts on the message as well as the type.
- **Pass a fake through a parameter** instead of patching a name inside the module under test.
