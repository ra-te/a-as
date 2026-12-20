# a-as

Gamification and utility Add-Ons for Anki. Bloat free.

Targets modern Anki (**23.10+ / 24.x / 25.x**, Qt6). Zero third-party Python dependencies.

---

## Add-Ons

### 1. `aas_gamification` — a-as Gamification
Duolingo-inspired polish for daily Anki reviews without extra databases or clutter.

- **Duolingo-Style 3D Answer Buttons** — Tactile raised **Again**, **Hard**, **Good**, **Easy**, and **Show Answer** buttons with crisp hover/press states and light/dark mode support.
- **Audio Feedback** — Low-latency synthesized Duolingo-inspired chimes via Web Audio API (never interrupts card audio/TTS), with configurable volume/mute and optional custom `.wav`/`.mp3`/`.ogg`/`.m4a`/`.flac` overrides.
- **Main Screen Streak** — Current streak, longest streak, today's review count, and studied-today flame state computed directly from your existing Anki review history (respecting Anki's day-rollover hour).
- **Main Screen Activity Heatmap** — Compact SVG review calendar with adaptive intensity scaling, instant hover tooltips, and 4 color themes (`duolingo`, `github`, `flame`, `ocean`) tuned for both light and dark mode.

### 2. `aas_batch_edit` — a-as Batch Edit
Edit a field across multiple selected cards/notes at once directly from the Anki Card Browser.

- **Access from Browser** — `Notes → Batch Edit Fields...` (default shortcut `Ctrl+Alt+E`) or right-click selected cards/notes.
- **5 Core Edit Modes**:
  - **Replace** — Set the chosen field to a new value (e.g., set `Chapter` to `3-A`).
  - **Prepend** — Insert text at the start of the field.
  - **Append** — Add text to the end of the field.
  - **Clear** — Empty the field.
  - **Find & Replace** — Replace text with optional case sensitivity and regular expressions.
- **Mixed Note Types Safe** — Shows how many selected notes contain each field and safely skips notes that don't have it.
- **Live Preview Summary** — Shows exact counts of affected/skipped/unchanged notes and a live before → after example before applying.
- **Single-Step Undo** — Uses Anki's native `CollectionOp` and undo merge so `Ctrl+Z` reverts the entire batch cleanly in one step.

---

## Installation

### Option A: Install `.ankiaddon` package (Recommended)
1. Build the `.ankiaddon` packages (or download from GitHub Releases once published):
   ```bash
   python build.py
   ```
   This outputs:
   - `dist/aas_gamification.ankiaddon`
   - `dist/aas_batch_edit.ankiaddon`
2. In Anki, open **Tools → Add-ons → Install from file...** and select the `.ankiaddon` file (or double-click the `.ankiaddon` file directly).
3. Restart Anki.

### Option B: Manual / Development Install
Copy or symlink `addons/aas_gamification` and/or `addons/aas_batch_edit` into Anki's `addons21` folder:
- **Windows:** `%APPDATA%\Anki2\addons21\`
- **macOS:** `~/Library/Application Support/Anki2/addons21/`
- **Linux:** `~/.local/share/Anki2/addons21/`

---

## Configuration

Both add-ons are configured natively in Anki via **Tools → Add-ons → Select Add-on → Config**.

### `aas_gamification` Highlights
- Toggle buttons, Show Answer styling, sounds, streak, or heatmap independently.
- Adjust `sound_volume` (`0.0`–`1.0`), `heatmap_theme` (`duolingo`, `github`, `flame`, `ocean`), `heatmap_weeks` (`8`–`53`), `streak_min_reviews`, and `deck_browser_position` (`bottom` or `top`).
- **Custom Sound Overrides:** Drop `again.wav`, `hard.wav`, `good.wav`, or `easy.wav` (or `.mp3`/`.ogg`/`.m4a`/`.flac`) into the add-on's `user_files/sounds/` folder — automatically detected and preserved across updates — or set file paths in `custom_sounds`.

### `aas_batch_edit` Highlights
- Customize `shortcut` (default `"Ctrl+Alt+E"`), `default_mode`, and `preserve_html_by_default`.

---

## Development

```bash
# Validate manifests and configs
python build.py --check

# Build .ankiaddon archives into ./dist
python build.py

# Run unit tests (Python stdlib only)
python -m unittest discover -s tests -v
```

---

## License

[MIT](LICENSE) © 2026 ra-te
