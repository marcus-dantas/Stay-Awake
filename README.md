# Stay-Awake

Keep your machine awake — and your status active — on **macOS, Windows and Linux**.

"Keeping a computer awake" is really two jobs that people often conflate, and Stay-Awake
does both, letting you pick:

| Job | What it means | How Stay-Awake does it |
| --- | --- | --- |
| **Prevent sleep / lock** | Stop the display sleeping and the machine locking during a long task or while you're away. | Native OS power assertions via [`wakepy`](https://github.com/fohrloop/wakepy) — no permissions, nothing to click. |
| **Appear active to apps** | Keep Teams/Slack "green", or defeat an app's own idle timeout, which power settings alone won't do. | A tiny synthetic input nudge: a 2‑pixel cursor jiggle that returns to exactly where it was, plus a harmless `shift` tap. |

Pick with `--method power`, `--method input`, or `--method both` (the default).

## Install

```bash
pipx install stay-awake          # recommended: isolated, on your PATH
# or
pip install stay-awake

# with the system-tray GUI:
pipx install "stay-awake[gui]"
```

## Usage

```bash
stay-awake                       # both methods, nudging every 3 minutes
stay-awake -i 5                  # every 5 minutes
stay-awake -m power              # native inhibit only (no cursor movement)
stay-awake -m input -i 2         # cursor/keyboard nudge only, every 2 minutes
stay-awake -d 90m                # auto-stop after 90 minutes (also: 2h, 1h30m, 45s)
stay-awake --until 17:00         # auto-stop at 5pm
stay-awake --tray                # run as a system-tray app (needs the [gui] extra)
stay-awake -q                    # quiet;  -v / --verbose for debug detail
```

Stop it any time with `Ctrl+C`. With the input method you can also fling the cursor into a
screen corner — PyAutoGUI's fail-safe — to stop it instantly.

The tray app (`--tray`) honours `--duration`/`--until` (it closes itself when the limit is
reached) and its **Pause** fully suspends keeping-awake — releasing the native assertion so
the machine can sleep — until you **Resume**.

`python -m stay_awake ...` works identically. The legacy `python src/awake.py` invocation is
kept as a thin shim — it still needs the package installed (`pip install -e .`) so its
dependencies are available; if one is missing, the tool now says exactly which and how to fix it.

## Configuration

Settings resolve in this order (highest priority first):

1. Command-line flags
2. Environment variables — `STAY_AWAKE_INTERVAL`, `STAY_AWAKE_METHOD`, `STAY_AWAKE_DURATION`,
   `STAY_AWAKE_UNTIL`, `STAY_AWAKE_JITTER`, `STAY_AWAKE_QUIET`, `STAY_AWAKE_VERBOSE`
3. A TOML config file
4. Built-in defaults (`method = both`, `interval = 3`)

Config file location:

- **Linux/macOS:** `~/.config/stay-awake/config.toml` (honours `$XDG_CONFIG_HOME`)
- **Windows:** `%APPDATA%\stay-awake\config.toml`

```toml
# config.toml
interval = 5
method = "both"
jitter = 2
```

## Platform notes

- **`--method power`** needs no special permissions on any OS (Windows `SetThreadExecutionState`,
  macOS `caffeinate`, Linux D-Bus/systemd inhibitors — the last needs the pure-Python `jeepney`,
  pulled in automatically on Linux).
- **`--method input`** simulates real input, so on **macOS** you must grant Accessibility
  permission to the app running it (System Settings → Privacy & Security → Accessibility → add
  your terminal/IDE). On headless Linux it needs an X session.

## Development

```bash
git clone https://github.com/marcus-dantas/Stay-Awake
cd Stay-Awake
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev,gui]"

pytest            # tests (headless — no display or network needed)
ruff check .      # lint
mypy stay_awake   # type check (strict)
```

CI runs the above across macOS, Windows and Linux on Python 3.11–3.13.

## Licence

Eclipse Public License 1.0 — see [LICENSE](LICENSE).
