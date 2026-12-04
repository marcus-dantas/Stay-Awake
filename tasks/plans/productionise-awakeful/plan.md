# Productionise Stay-Awake → publish as `awakeful`

Turn the completed cross-platform rewrite into a tool other people can actually
install and rely on, and restructure the README to lead with the quality-of-life
work.

## Decisions (locked)

- **PyPI distribution name: `awakeful`** (`stay-awake` is taken on PyPI by an
  unrelated project — Kuldeep Singh Sidhu, v0.3).
- **Console command stays `stay-awake`**; **import package stays `stay_awake`**;
  `python -m stay_awake` keeps working. Only the *distribution* name changes
  (dist-name ≠ import-name is standard, e.g. pillow/PIL).
- **`pyautogui` moves to an `[input]` extra.** Core install = `wakepy` only.

## Invariants (must not regress)

- 54 tests pass; `ruff check .` clean; `mypy stay_awake` strict clean.
- Headless-safe: importing any module must not require a display or GUI stack.
- `stay-awake`, `python -m stay_awake`, and `python src/awake.py` all keep working.
- Ghost mode: no commits/pushes and no AI attribution unless Marcus says so.

## Open question (non-blocking; default chosen)

- Full rebrand to `awakeful` throughout (command + import)? **Default: no** — keep
  the `stay-awake` command and `stay_awake` package to avoid breaking the verified
  surface. Revisit only if Marcus wants a single coherent brand.

---

## Phase 1 — Make it installable & discoverable (P0/P1)

1. **Dependency restructure** (`pyproject.toml`)
   - `dependencies = ["wakepy>=1.0"]`
   - `optional-dependencies`: `input = ["pyautogui>=0.9.54"]`,
     `gui = ["pystray>=0.19", "pillow>=9"]`,
     `all = ["awakeful[input,gui]"]`, `dev = [... + pytest]`.
   - `_dependency_error()` already degrades gracefully → mostly a metadata change.
   - Update `requirements.txt` comments to match the new extras story.
2. **Rename distribution → `awakeful`** (`[project] name`), keep
   `[project.scripts] stay-awake = "stay_awake.cli:main"`.
3. **Single-source the version** — `dynamic = ["version"]` via setuptools
   `attr = "stay_awake.__version__"`; drop the hardcoded `version =` line so
   `__init__.py` is the one source of truth.
4. **Ship typing** — add `stay_awake/py.typed` (PEP 561) + package-data wiring.
5. **PyPI Trusted Publishing** — `.github/workflows/release.yml` on GitHub Release:
   `python -m build` → `pypa/gh-action-pypi-publish` via OIDC (no stored token).
6. **README rewrite** — badges; new **"Why Stay-Awake"** highlight reel; a small
   comparison table (vs caffeinate / Amphetamine / mouse-jigglers); fold macOS
   Accessibility + headless-Linux into a Troubleshooting section; install block
   uses `awakeful` + extras (`awakeful[input]`, `awakeful[gui]`, `awakeful[all]`).
7. **CHANGELOG.md** (Keep-a-Changelog, SemVer) seeded with 1.0.0.

Verification gate for Phase 1: 54 tests green, ruff/mypy clean, `python -m build`
produces a wheel whose metadata name is `awakeful` and whose console script is
`stay-awake`, and a clean-venv `pip install dist/*.whl` exposes the command.

## Phase 2 — Robustness (P1/P2)

- **U1 Graceful SIGTERM** — handler that unwinds the keep-awake `ExitStack` and
  prints the tidy "stopped" line (with a test). Matters for service/`kill` use.
- **U4** — power-only path should not busy-wake every interval to no-op `tick()`.
- **U3** — `--print-config` (show resolved settings + winning source) and
  `--write-config` (scaffold `config.toml` at the OS path).
- pre-commit config (ruff+mypy), coverage in CI (`pytest --cov`) + badge,
  Dependabot for Actions/deps.

## Phase 3 — Delight (P2)

- **U2** `stay-awake doctor` / `--check`: per-platform availability report
  (power via caffeinate/STES/D-Bus; input needs Accessibility/X).
- **U5** desktop notification on auto-stop + tray tooltip countdown (gui extra).
- Extra distribution channels: Homebrew tap / Scoop manifest.

## Review section
(to be filled in as phases land)
