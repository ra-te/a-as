# a-as Batch Edit Configuration

- **`shortcut`** (string): Keyboard shortcut in the Card Browser to open **Batch Edit Fields...** (default `"Ctrl+Alt+E"`). Set to `""` to disable the shortcut. Restart the Browser window to apply shortcut changes.
- **`default_mode`**: Initial mode selected when the dialog opens — `"replace"`, `"prepend"`, `"append"`, `"clear"`, or `"find_replace"`.
- **`preserve_html_by_default`** (`true` / `false`): Whether **Treat input as raw HTML** starts checked. When `false` (default), plain text characters like `<`, `>`, `&` and line breaks are safely converted for Anki fields.
