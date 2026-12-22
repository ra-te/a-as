# a-as

Gamification and utility Add-Ons for Anki. Bloat free.

Targets modern Anki (**23.10+ / 24.x / 25.x**, Qt6). Zero third-party Python dependencies.

---

## Add-Ons

### 1. `gamification` — Gamification
Duolingo-inspired polish for daily Anki reviews without extra databases or clutter.

- **Duolingo-Style 3D Buttons** — Tactile raised **Again**, **Hard**, **Good**, **Easy**, **Show Answer**, **Edit**, and **More** buttons with crisp hover/press states and light/dark mode support.
- **Audio Feedback & Deck Completion Celebration** — Low-latency synthesized Duolingo-inspired chimes via Web Audio API (never interrupts card audio/TTS), plus a celebratory jingle (replacing the normal card sound) and a subtle sparkle overlay when you finish a deck. Supports configurable volume/mute and optional custom `.wav`/`.mp3`/`.ogg`/`.m4a`/`.flac` overrides.
- **Main Screen Streak** — Current streak, longest streak, today's review count, and studied-today flame state computed directly from your existing Anki review history (respecting Anki's day-rollover hour).
- **Main Screen Activity Heatmap** — Full-width responsive SVG review calendar with adaptive intensity scaling, instant hover tooltips, and 4 color themes (`duolingo`, `github`, `flame`, `ocean`) tuned for both light and dark mode.

### 2. `batch_edit` — Batch Edit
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

### 3. `progress_bar` — Progress Bar
A sleek, animated progress bar pinned to the very top of Anki tracking your **overall daily progress** across all new and due cards.

- **Accurate Overall Daily Tracking** — Combines Anki's v3 scheduler `deck_due_tree()` (respecting daily limits) with distinct cards completed today, so unfinished learning steps or pressing "Again" never falsely inflate progress, and progress persists cleanly across restarts and undos.
- **Custom Multi-Stop Color Gradient** — Defaults to a smooth **red → yellow → green** gradient (`["#ff4b4b", "#ffd43b", "#58cc02"]`), fully customizable with any list of manual hex colors and 3 fill styles (`reveal`, `stretch`, `solid`).
- **Clean & Unobtrusive** — High-contrast centered progress label, hover tooltip showing remaining New / Learning / Review breakdown, automatic light/dark mode adaptation, and live config reload.

---

## Installation

### Option A: Install `.ankiaddon` package (Recommended)
1. Build the `.ankiaddon` packages (or download from GitHub Releases once published):
   ```bash
   python build.py
   ```
   This outputs:
   - `dist/gamification.ankiaddon`
   - `dist/batch_edit.ankiaddon`
   - `dist/progress_bar.ankiaddon`
2. In Anki, open **Tools → Add-ons → Install from file...** and select the `.ankiaddon` file (or double-click the `.ankiaddon` file directly).
3. Restart Anki.

### Option B: Manual / Development Install
Copy or symlink any add-on folder under `addons/` into Anki's `addons21` folder:
- **Windows:** `%APPDATA%\Anki2\addons21\`
- **macOS:** `~/Library/Application Support/Anki2/addons21/`
- **Linux:** `~/.local/share/Anki2/addons21/`

---

## Configuration

All add-ons are configured natively in Anki via **Tools → Add-ons → Select Add-on → Config**.

- **Gamification:** Toggle buttons, Show Answer styling, sounds, deck-complete jingle/sparkle, streak, or heatmap; adjust `sound_volume`, `heatmap_theme`, `heatmap_weeks`, `streak_min_reviews`, and `deck_browser_position`. Drop `again.wav` / `hard.wav` / `good.wav` / `easy.wav` / `deck_complete.wav` (or `.mp3`/`.ogg`/`.m4a`/`.flac`) into `user_files/sounds/` to override synthesized sounds.
- **Batch Edit:** Customize `shortcut` (default `"Ctrl+Alt+E"`), `default_mode`, and `preserve_html_by_default`.
- **Progress Bar:** Customize `colors` (e.g. `["#ff4b4b", "#ffd43b", "#58cc02"]`), `gradient_mode` (`reveal`, `stretch`, `solid`), `height`, `show_text`, `text_format`, `background_color`, `text_color`, `only_during_review`, and `animate`.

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
