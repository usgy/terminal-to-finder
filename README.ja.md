# Terminal to Finder

[![GitHubのスター数](https://img.shields.io/github/stars/usgy/terminal-to-finder?style=flat&logo=github&label=Stars&color=efb73d)](https://github.com/usgy/terminal-to-finder/stargazers)
[![macOS release](https://img.shields.io/github/v/release/usgy/terminal-to-finder?label=macOS&color=2469c6)](https://github.com/usgy/terminal-to-finder/releases/latest)
[![MIT License](https://img.shields.io/badge/license-MIT-197966)](LICENSE)

[English](README.md) · **日本語**

**Macのターミナルでパスをドラッグして <kbd>⌥</kbd> <kbd>⌘</kbd> <kbd>F</kbd>。Finderで目的のファイルが選択されます。**

Claude Code、Codex、Antigravity CLI が表示したパスが途中で折り返されても、そのまま2行まとめて選んでください。実在するファイル名と照合し、名前に必要な空白を残して改行を補正します。

![2行に折り返されたパスを選択して⌥⌘Fを押すと、Finderでquarterly review.pdfが選択される例](docs/demo.svg)

[**macOS版をダウンロード**](https://github.com/usgy/terminal-to-finder/releases/latest/download/terminal-to-finder.zip) · [リリース情報](https://github.com/usgy/terminal-to-finder/releases/latest)

## 使い始める

1. ZIPを展開し、中の `Install.command` を開きます。ユーザー用のクイックアクションが2つ追加されます。AppleのPython 3が必要です。開発ツールの案内が出た場合は `xcode-select --install` を実行し、インストール完了後にもう一度開きます。
2. Mac標準の「ターミナル」で `printf '%s\n' '~/Downloads'` を実行します。表示された `~/Downloads` だけを選び、「ターミナル」→「サービス」→「Reveal Selected Path in Finder」を実行すると、Finderでダウンロードフォルダが選択されます。
3. 対応するCLIの画面で、パスを1つドラッグします。自動コピーされる場合はそのまま **⌥⌘F**。自動コピーされない場合は、同じタブで **⌘C → ⌥⌘F** を押します。ShiftとControlは不要です。

ソースから導入する場合は次の手順で実行できます。

```sh
git clone https://github.com/usgy/terminal-to-finder.git
cd terminal-to-finder
./Install.command --check
./Install.command
```

`--check` は設定を変えずに2つのサービスを組み立てて検査します。キー登録を省く場合は `./Install.command --no-shortcut` を使えます。

## 選択できるパス

| 選択例 | 探す場所 |
| --- | --- |
| `~/Downloads/会議 資料.pdf` | ホームフォルダから。実際のファイル名の空白を優先 |
| `./reports/summary.csv`、`../assets` | 手前のタブで実行中のプロセスの作業フォルダから |
| `reports/quarterly re`<br>`  view.pdf` | 折り返しを補正し、作業フォルダと追加の検索先を確認 |
| `結果.xlsx` | 作業フォルダ、追加の検索先、ダウンロード、Spotlightで見つかる同名ファイル |
| `open -R "./最終 版.pdf"` | 引用符内のパス。選択したコマンドは実行しません |

ファイルを開かずに保存場所を表示します。候補が複数あれば一覧から選択またはキャンセルできます。箇条書き記号や行番号を含めず、1件ずつ選択します。

プロジェクトの共通の親フォルダがある場合は、任意で `~/.config/terminal-to-finder/roots.txt` に1行1か所、最大16か所まで検索先を登録できます。例えば `~/Projects` を追加すれば、別の場所から `sample/docs/guide.md` を探せます。作業フォルダだけを対象にする場合は `./` を付けます。

## クリップボードと権限

- **Reveal Selected Path in Finder** はmacOSの選択テキストを使い、クリップボードを読みません。
- **Terminal to Finder** は実行時に通常選択を取得できれば優先します。取得できない場合、対応CLIが手前のタブで動いているときだけ、コピーした文字を画面と照合します。照合中にタブ、プロセス、コピー内容が変わると停止します。
- 常駐、コピー履歴の保存、利用状況の収集、外部送信は行いません。古いコピーと同じ文字が画面内に残っていると一致するため、目的のパスをコピーした直後に実行してください。

## うまくいかないとき

- 「ターミナル」→「サービス」→「Terminal to Finder」を試します。通常の文字選択を使いたいときは **fnを押しながらドラッグ** し、メニューで「Reveal Selected Path in Finder」を選びます。
- キーが競合している場合は「システム設定」→「キーボード」→「キーボードショートカット」→「サービス」で「Terminal to Finder」に空いているキーを割り当てます。2つのサービスに同じキーがある場合、入力なしのサービスが優先されることがあります。
- ターミナルを操作するオートメーションの許可を求められることがあります。作業場所を確認できない場合は通常選択で絶対パスを試します。ファイル名だけでは索引に未登録の項目が見つからない場合があります。
- コピーを使う操作はMac標準のターミナルで動作するClaude Code（`claude`）、Codex（`codex`）、Antigravity CLI（`agy`）が対象です。ほかの端末アプリやラッパー、SSH、マルチプレクサーでは判定できない場合があります。リモートのファイルは取得しません。

## 取り外しと更新

導入時と同じ版のフォルダで `./Install.command --uninstall` を実行します。内容が一致する2つのサービスだけを取り外し、追加の検索先やmacOSのキー設定は残します。更新時は旧版を外してから新版を導入してください。独自に変更したものは先に `~/Library/Services` の外へ退避してください。

## 開発とフィードバック

[macOSのテスト実行状況](https://github.com/usgy/terminal-to-finder/actions/workflows/macos.yml)を確認できます。手元で実行する場合は `/usr/bin/python3 -B -m unittest discover -s tests -v` を使います。

不具合の[報告](https://github.com/usgy/terminal-to-finder/issues/new)には、macOSの版、CLI名、選択方法、空白や改行の位置を再現した架空のパスをお使いください。実際のファイル名や画面、コピー内容の貼り付けは避けてください。

便利だったら、あとで見つけられるように **Star** を付けていただけるとうれしいです。

[MIT](LICENSE) © usgy
