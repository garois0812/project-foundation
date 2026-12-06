# Project Foundation

A reusable foundation for consistent and automated software development.

## Purpose

個人開発における開発規約、プロジェクト構成、AIエージェントの作業手順を標準化し、プロジェクトの立ち上げと開発プロセスを自動化する。

## Design Principles

- **Single Source of Truth** — 共通開発規約の正本を一元管理する。
- **Simplicity** — 不必要な複雑さを排除する。
- **Reusability** — 開発基盤を複数のプロジェクトで再利用する。
- **Consistency** — 開発規約と作業手順を統一する。
- **Extensibility** — プロジェクト固有の規約を追加できるようにする。
- **Automation** — 反復的な開発作業を自動化する。
- **Human Control** — 重要な意思決定と承認は人間が行う。

## Scope

- Project initialization
- Development conventions
- Project templates
- Agent skills
- Git and GitHub workflows
- Release management

## 初期化

macOS または Linux で Python 3 と Git 2.28 以降を使います。Foundation のチェックアウトから次のコマンドを実行します。`--ref` には配布ファイルを含むコミット SHA、タグ、ブランチを指定します。

```sh
python3 skills/initialize-project/scripts/initialize-project.py \
  --ref HEAD --git "$HOME/Projects/my-project"
```

出力先の親ディレクトリは事前に用意してください。出力先には存在しないディレクトリか空のディレクトリを指定します。ファイル一式の準備後に出力先を一度に配置するため、空のディレクトリを指定した場合は同じパーミッションのディレクトリに置き換わります。新規ディレクトリのパーミッションは `0700` です。シンボリックリンクを含むパスには `pwd -P` で確認した実体パスを使ってください。`--git` を付けるとローカルの Git リポジトリを `main` ブランチで初期化します。

生成先には [共通開発規約](CONTRIBUTING.md)、EditorConfig、gitignore、プロジェクト用の README と AGENTS.md、リポジトリ用の2つの Skill が入ります。README と AGENTS.md にプロジェクト固有の内容を記入してください。生成先の開発・リリース手順は生成先にそろいます。

## Codex から使う

`develop-feature` と `release-version` は各リポジトリの `.agents/skills/` に配置します。既存プロジェクトで同名の Skill を使っている場合は、現在の Skill を利用してください。

`initialize-project` をどのプロジェクトからも呼び出す場合は、個別承認を得てから次のようにユーザー共通の Skill ディレクトリにリンクします。実行前に、Codex が探索する既存の Skill ディレクトリで同名 Skill が登録されていないことを確認してください。Foundation の正本はリポジトリの自動探索範囲外に置くため、このリンクで同じ Skill が二重に検出されることを避けられます。 [Codex の Skill ガイド](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)

```sh
foundation=/absolute/path/to/project-foundation
mkdir -p "$HOME/.agents/skills"
link="$HOME/.agents/skills/initialize-project"
if [ ! -e "$link" ] && [ ! -L "$link" ]; then
  ln -s "$foundation/skills/initialize-project" "$link"
fi
```

## 採用版の確認と更新

生成先の `.foundation-version` は、初期化時に使用した Foundation コミットの完全な SHA を1行で記録します。未コミットの変更は配布に含まれません。取得済みの新しいタグまたはコミットを使い、Foundation 内で採用版からの変更を確認できます。

```sh
installed=$(cat /absolute/path/to/my-project/.foundation-version)
git diff "$installed" NEW_REF -- CONTRIBUTING.md .editorconfig .gitignore templates/project .agents/skills
```

更新候補は空の別ディレクトリに初期化し、導入先と比較します。導入先のプロジェクト固有の変更を保ちながら共通部分をレビューして反映し、その更新に使った完全な SHA を `.foundation-version` に記録します。
