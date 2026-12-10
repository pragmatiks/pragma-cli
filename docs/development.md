# Development

Tasks, toolchain, working against a local SDK checkout, testing, and code patterns.

## Tasks

Always use mise tasks (`mise tasks` lists them all):

| Command | Purpose |
|---------|---------|
| `mise run install` | Write the `.miserc.toml` mise ceiling, install the locked mise toolchain, the locked environment into `.venv`, and the pre-commit and commit-msg hooks |
| `mise run format` | Format with ruff |
| `mise run check` | Lint + type check against `.venv`, whatever `VIRTUAL_ENV` the shell carries, and the test layout check |
| `mise run check:test-files` | Fail when a file under `tests` or `scripts/tests` is not a `conftest.py` or a `test_<module>.py` mirroring a source module or script, a test file defines a class, or a script has no test file |
| `mise run test` | Run the unit tests, then the integration tests |
| `mise run test:unit` | Run the unit tests with the redundancy check and a 30 s run ceiling |
| `mise run test:integration` | Run the integration tests with the redundancy check and a 120 s run ceiling |
| `mise run lock:toolchain` | Regenerate `mise.lock` and `.mise/locks/` for macOS arm64 and Linux x64 without bumping a tool; runs only on those hosts and only with mise at the `min_version` in `mise.toml` |
| `mise run check:mise-pins` | Fail when a `jdx/mise-action` step's `version:` or `sha256:` differs from `min_version` and its runner's mise binary checksum |
| `mise run check:toolchain-scripts` | Fail when a shared toolchain script under `scripts/tasks/` or the git hook `scripts/git_hooks/hook.sh` differs from the public repositories' copies (same-named branch, else `main`) |

## Toolchain

mise is the only toolchain source, on the Mac, in Linux cloud sessions and in CI. On a fresh clone run `mise trust`, then `mise run install`.

- `mise.toml` pins python, uv, pre-commit, commitizen and yq; `mise.lock` and `.mise/locks/` lock them; `locked = true` in `[settings]` makes every mise install fail on a tool the lockfile does not record.
- `mise.toml` points uv at mise's Python (`UV_PYTHON`, `UV_PYTHON_PREFERENCE`), so `.venv` always runs the pinned interpreter.
- `[tool.uv] required-version` in `pyproject.toml` equals the uv pin in `mise.toml`; uv refuses to run at any other version, and the `Toolchain` workflow fails a pull request where they differ.
- Changing a tool version in `mise.toml` means running `mise run lock:toolchain` and committing the lock; the `Toolchain` workflow fails a pull request whose lock is stale.
- The mise version is pinned in three places and moves in one sweep across every Pragmatiks repo: `min_version` in `mise.toml`, and every `jdx/mise-action` `version:` and `sha256:` (the plain mise binary's checksum for the step's runner) under `.github/workflows`; the `Toolchain` workflow fails a step whose pins do not match.
- `scripts/tasks/` holds the shared toolchain scripts and `scripts/git_hooks/hook.sh` the installed git hook, both byte-identical across every Pragmatiks repo; `mise run check:toolchain-scripts` fails on any difference (hub `docs/runbooks/local-dev-setup.md`, Shared toolchain scripts).

## Local SDK checkout

To work against an unreleased pragma-sdk, set an absolute `PRAGMA_SDK_DIRECTORY` in the checkout's own gitignored `mise.local.toml` and run `mise trust` once:

```toml
[env]
PRAGMA_SDK_DIRECTORY = "/absolute/path/to/pragma-sdk"
```

- `mise run check` validates the path (absolute, contains `src/pragma_sdk`), prints it, and type-checks against the local SDK checkout layered over the locked environment.
- Run the CLI against it with `uv run --with-editable "$PRAGMA_SDK_DIRECTORY" pragma …`.
- `pyproject.toml` and `uv.lock` never change; never `uv add --editable` a sibling checkout.
- Code that uses names only in an unreleased SDK passes `mise run check` with the variable set, but the pre-commit ty hook rejects it until that SDK is released, because committed code must work against the registry SDK.

## Testing

Two layers under the hub's guardrails (pragma-os `docs/context/testing-policy.md`). Tests run only through `mise run test`, `mise run test:unit` and `mise run test:integration`.

- **Layout.** Unit tests live in `tests/unit`, integration tests in `tests/integration`; nothing else sits under `tests`. `tests/<layer>/<sub>/test_<name>.py` tests `src/pragma_cli/<sub>/<name>.py`. A layer holds only `conftest.py` and such files, with no `__init__.py`, and tests are module-level functions, never classes; `mise run check:test-files` fails otherwise. Every test has a one-line docstring, no comments, and no `_and_` or `_or_` in its name.
- **Scripts.** The Python scripts under `scripts/` carry the same two layers, `scripts/tests/unit` and `scripts/tests/integration`, by the same rules: `scripts/tests/<layer>/<sub>/test_<name>.py` tests `scripts/<sub>/<name>.py`, and every script outside `scripts/tests` has a test file in at least one layer, with no exemption; `mise run check:test-files` fails otherwise. Each layer task runs them beside the matching CLI layer. pytest's `pythonpath = ["scripts"]` lets a test import a script by its bare module name (`import check_test_files`), and a test calls the script's functions in-process, never through a `python` subprocess.
- **No mocks.** ruff `TID251` bans `unittest.mock`, `mock`, `pytest_mock`, `pytest.MonkeyPatch`, `freezegun`, `time_machine`, `respx`, `responses`, `pytest_httpx`, `aioresponses` and `asynctest`; the `pragma lint check` rule `pra-no-test-double-fixture` bans a `monkeypatch` or `mocker` fixture. `TID251` runs in `mise run check` and pre-commit, the fixture ban in `mise run check:lint`, part of `mise run check:ci`.
- **Unit layer.** A unit test covers a pure decision function. pytest-test-categories runs in strict mode and the root `conftest.py` marks every test under `tests/unit` or `scripts/tests/unit` `small`: filesystem, network, subprocess and sleeping fail it, and so does a test over 1 s.
- **Integration layer.** An integration test invokes a command in process through Typer's `CliRunner`, so coverage records its arcs, and does local I/O only, never the API; a script's integration test calls its functions over files under `tmp_path`. The root `conftest.py` marks every test under `tests/integration` or `scripts/tests/integration` `medium`. Its `runner` fixture (`tests/integration/conftest.py`) points `XDG_CONFIG_HOME` at the test's `tmp_path` and unsets the `PRAGMA_*` and proxy variables. The `test:integration` task pins `COLUMNS`, `NO_COLOR` and `TERM` and unsets `FORCE_COLOR` and `TTY_COMPATIBLE` for the whole run, because the commands' Rich consoles read them once, at import.
- **Warnings fail.** pytest runs with `filterwarnings = ["error"]`, so a dependency that warns at import, such as an SDK release adding a `DeprecationWarning`, fails the run until the CLI adapts.
- **Redundancy.** Each layer runs under branch coverage of `pragma_cli` and the scripts under `scripts/`, with `scripts/tests` omitted so a test's own lines never count, and one coverage context per test, then `scripts/check_test_redundancy.py` fails the layer when a test covers no arc that the other kept tests leave uncovered. Cases that differ only inside one line are one arc, so they share one test.
- **Ceilings.** The unit run fails past 30 s and the integration run past 120 s (`--run-ceiling-seconds`, enforced by the root `conftest.py`).
- **CI.** The `Unit and integration tests` job of `.github/workflows/ci.yaml` runs `mise run test` on every pull request and every push to `main`. `update-sdk.yaml` opens and merges its pull request with the workflow token, which starts no CI run, so it runs `mise run check:ci` and `mise run test` itself and reports `Check, pre-commit and lint` and `Unit and integration tests` as check runs on the pull request's commit before it merges.

## Patterns

- Typer for command definitions
- Rich console for formatted output
- SDK client for all API operations
- YAML for resource definitions
