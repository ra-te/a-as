# Progress Bar Configuration

Changes apply immediately when saved (or on the next screen update).

## Gradient & Colors
- **`colors`** (list of hex strings): Color stops for the progress bar from start to finish.
  - Default: `["#ff4b4b", "#ffd43b", "#58cc02"]` (red → yellow → green).
  - Supports any number of hex colors (`#RGB` or `#RRGGBB`), e.g. 2 colors `["#ef4444", "#22c55e"]`, 4+ stops, or 1 color for a solid bar.
- **`gradient_mode`**: How the gradient fills as you make progress:
  - `"reveal"` *(default)*: Gradient spans the full bar width (red on the left, yellow in the middle, green on the right) and is revealed progressively as you complete cards.
  - `"stretch"`: The full color gradient stretches across the filled portion of the bar.
  - `"solid"`: Smoothly transitions a single solid color along your color stops based on current percentage.

## Appearance & Visibility
- **`height`** (`4` to `36`): Bar height in pixels (default `16`). Text is automatically hidden below `12px`.
- **`show_text`** (`true` / `false`): Show progress text centered inside the bar (default `true`).
- **`text_format`** (string): Label template supporting `{done}`, `{remaining}`, `{total}`, `{percent}`, `{new}`, `{learn}`, and `{review}`.
- **`background_color`** (hex string or `""`): Empty track color. Leave `""` to follow Anki's light/dark theme automatically.
- **`text_color`** (hex string or `""`): Overlay text color. Leave `""` for automatic high-contrast white text.
- **`only_during_review`** (`true` / `false`): When `false` *(default)*, stays visible at the top across Deck Browser, Deck Overview, and Reviewer. Set `true` to show only while reviewing.
- **`animate`** (`true` / `false`): Smoothly animate bar fill transitions (default `true`).
