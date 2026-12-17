# Terminal to Finder

[![GitHub stars](https://img.shields.io/github/stars/usgy/terminal-to-finder?style=flat&logo=github&label=Stars&color=efb73d)](https://github.com/usgy/terminal-to-finder/stargazers)
[![macOS release](https://img.shields.io/github/v/release/usgy/terminal-to-finder?label=macOS&color=2469c6)](https://github.com/usgy/terminal-to-finder/releases/latest)
[![MIT License](https://img.shields.io/badge/license-MIT-197966)](LICENSE)

**English** · [日本語](README.ja.md)

**Select a path in macOS Terminal. Press <kbd>⌥</kbd> <kbd>⌘</kbd> <kbd>F</kbd>. Finder selects the file.**

When Claude Code, Codex or Antigravity CLI prints a path across two lines, select both lines. Terminal to Finder works out where the break belongs and keeps the spaces in the real filename.

![A path wraps halfway through review.pdf. Option Command F selects quarterly review.pdf in Finder.](docs/demo.svg)

[**Download for macOS**](https://github.com/usgy/terminal-to-finder/releases/latest/download/terminal-to-finder.zip) · [What's in the release](https://github.com/usgy/terminal-to-finder/releases/latest) · [How it works](#how-it-works)

## Try it in a minute

1. Unzip the download. Open `Install.command` in the extracted folder. The installer adds two Quick Actions for your macOS account. It needs Apple's Python 3. If prompted, run `xcode-select --install` and retry after installation.
2. In **Terminal.app**, run `printf '%s\n' '~/Downloads'`. Select just the printed path and choose **Terminal → Services → Reveal Selected Path in Finder**. Finder should highlight Downloads.
3. In a supported CLI, drag over a visible path. If the CLI copies on selection, press **⌥⌘F** immediately. Otherwise press **⌘C**, then **⌥⌘F** in that tab.

Prefer to inspect the source first?

```sh
git clone https://github.com/usgy/terminal-to-finder.git
cd terminal-to-finder
./Install.command --check
./Install.command
```

`--check` builds the workflows in memory without changing any settings. Use `./Install.command --no-shortcut` to keep all key bindings untouched.

## What can I select?

| Selection | Where it looks |
| --- | --- |
| `~/Downloads/design draft.pdf` | Your home directory, preserving real spaces |
| `./reports/summary.csv` or `../assets` | The working directory of the foreground process in the active tab |
| `reports/quarterly re`<br>`  view.pdf` | The same directory and optional [additional folders](#additional-folders), with line wrapping repaired |
| `結果.xlsx` | Local matches, Downloads and exact filenames in Spotlight |
| `open -R "./final draft.pdf"` | The quoted path. The command text is never executed |

Finder reveals the item without launching its app. If several files match, choose a location or cancel. Select just one path, leaving out prompts, bullets and line numbers.

## How it works

- **Native selection** · `Reveal Selected Path in Finder` receives selected text through macOS Services. It doesn't read the clipboard.
- **CLI selection** · Some terminal interfaces handle the mouse themselves. `Terminal to Finder` first tries an available native selection. Only when invoked in a supported foreground CLI can it read clipboard text and check it against the visible tab. If the tab, process or clipboard changes during that check, it stops.
- **Path matching** · Exact paths take priority. For wrapped text, the resolver tries plausible space and line break combinations against existing files. It passes the result directly to `open -R` as an argument.

There is no background watcher, clipboard history, analytics or network client in the tool. An old copy can still match a path on screen. Copy the intended path immediately before using the shortcut.

### Additional folders

Optional for project-relative paths. Create `~/.config/terminal-to-finder/roots.txt` and list up to 16 search folders, one per line. For example, add `~/Projects` to resolve `sample/docs/guide.md` from outside the sample project. A leading `./` limits the search to the current working directory.

### If the shortcut does nothing

- **Check the menu first.** For the CLI shortcut, choose **Terminal → Services → Terminal to Finder**. To use native selection, hold **fn** while dragging and choose **Reveal Selected Path in Finder**.
- **Check for conflicts.** The installer leaves conflicting service bindings alone. In **System Settings → Keyboard → Keyboard Shortcuts → Services**, assign an available key to **Terminal to Finder**. macOS can prioritize the no-input action if both actions share a key.
- **Check access.** macOS may ask for Automation access to Terminal. If the working directory is unavailable, try an absolute path with the native selection service. Spotlight can miss recent or unindexed files.
- **Check the terminal.** The clipboard shortcut targets local Apple Terminal tabs running Claude Code (`claude`), Codex (`codex`) or Antigravity CLI (`agy`). Other terminal apps, wrappers, SSH and multiplexers may not expose a supported process. Remote files aren't fetched.

### Remove or update

Run `./Install.command --uninstall` from the same version. This removes matching Quick Actions only. It leaves optional roots and any remembered macOS key preferences in place. Before upgrading, remove the previous version. If you customized a workflow, move it out of `~/Library/Services` first.

## Contribute

[View macOS test runs](https://github.com/usgy/terminal-to-finder/actions/workflows/macos.yml)

Run `/usr/bin/python3 -B -m unittest discover -s tests -v` on macOS. If you find a path that fails, [open an issue](https://github.com/usgy/terminal-to-finder/issues/new) with a made-up example that preserves the spaces and line breaks. Include your macOS version, CLI and selection method. Please leave private paths, screenshots and clipboard contents out of reports.

If this saved you from piecing a path back together, **star this repository** to find it again.

[MIT](LICENSE) © usgy
