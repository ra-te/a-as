# Gamification Configuration

All changes apply the next time the Deck Browser or Reviewer renders.

## Reviewer Buttons & Audio
- **`enable_duolingo_buttons`** (`true` / `false`): Apply Duolingo-inspired 3D styles to the Again / Hard / Good / Easy answer buttons.
- **`style_show_answer_button`** (`true` / `false`): Also style the **Show Answer** button to match.
- **`enable_sounds`** (`true` / `false`): Play audio feedback when rating a card.
- **`sound_volume`** (`0.0` to `1.0`): Playback volume (default `0.6`).
- **`play_show_answer_sound`** (`true` / `false`): Play a subtle pop sound when flipping a card to reveal the answer.
- **`enable_deck_complete_jingle`** (`true` / `false`): Play a celebratory jingle when finishing the last card of a deck (replaces the normal card rating sound).
- **`enable_deck_complete_sparkle`** (`true` / `false`): Show a subtle, brief sparkle overlay on screen when you finish a deck.
- **`custom_sounds`**: Optional custom `.wav`, `.mp3`, `.ogg`, `.m4a`, or `.flac` overrides for `again`, `hard`, `good`, `easy`, `show_answer`, and `deck_complete`.
  - Leave empty (`""`) to use the built-in crisp synthesized tones.
  - You can also simply drop `again.wav`, `hard.wav`, `good.wav`, `easy.wav`, or `deck_complete.wav` (or `.mp3` / `.ogg`) into the add-on's `user_files/sounds/` folder for automatic detection (preserved across add-on updates).
  - Or specify a filename inside `user_files/sounds/` or a full path on disk.

## Main Screen (Streak & Heatmap)
- **`show_streak`** (`true` / `false`): Show the streak header (current streak, longest streak, today's count) on the main screen.
- **`show_heatmap`** (`true` / `false`): Show the activity heatmap grid on the main screen.
- **`streak_min_reviews`** (integer `>= 1`): Minimum reviews required per day for a day to count toward your streak.
- **`heatmap_weeks`** (`8` to `53`): Number of weeks shown in the activity heatmap (default `52`).
- **`heatmap_theme`**: Color palette for the heatmap — `"duolingo"`, `"github"`, `"flame"`, or `"ocean"`.
- **`deck_browser_position`**: Where to place the widget on the main screen — `"bottom"` (below deck list) or `"top"` (above deck list).
