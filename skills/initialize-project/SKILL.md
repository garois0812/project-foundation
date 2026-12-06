---
name: initialize-project
description: プロジェクト名・目的・設計原則から Project Foundation を採用する新規プロジェクトを立ち上げる。ローカル初期化から、承認を得た GitHub リポジトリの作成と初回 push まで扱う。
---

# プロジェクトの初期化

## ローカルで準備する

依頼からプロジェクト名、目的、設計原則、出力先、Foundation の採用版を確定する。目的から設計原則の候補を作れる場合は、README に記載してレビュー時に示す。採用版の指定がなければ、この Skill が指す Foundation のチェックアウトの `HEAD` を候補にし、完全なコミット SHA に解決して提示する。

GitHub まで立ち上げる場合は、作成先を `OWNER/REPO` で確定する。所有者の指定がなければ認証済み GitHub ユーザーを候補とする。公開範囲の既定値は Private。作成先が既に存在する場合は、この初期化で作ったリポジトリだと確認できるときだけ再開する。ローカルのみの依頼では GitHub の工程を省く。

README にプロジェクト名、目的、設計原則を記載し、AGENTS.md に共通規約・Skill への参照と、依頼で確認できた固有の規約を記載する。両方を一時ファイルに用意する。出力先の親は実在するパスを指定し、CLI に文書と採用元 SHA を渡す。GitHub まで立ち上げる場合は `--git` を付ける。

```sh
python3 /path/to/initialize-project/scripts/initialize-project.py \
  --ref SHA --git --readme-file /path/to/draft-readme.md \
  --agents-file /path/to/draft-agents.md /absolute/path/to/project
```

スクリプトのパスはこの Skill の位置から解決する。出力を検証し、`.foundation-version` の SHA、文書、Git の状態を確認する。非空の出力先が以前の実行で既に生成されている場合は、採用元とローカルのファイル・Git の状態を確認して続きから進める。別プロジェクトか判断できない場合は停止する。既存プロジェクトの規約更新には Foundation の README の更新手順を使う。

## 承認を得て GitHub に作成する

1. 生成先が意図した Git ルートであることを確認し、初回コミットの対象を明示的にステージする。ステージ済みのファイル一覧と差分を確認して、機密情報や端末固有の情報を除く。**承認前に**対象ファイル一覧、コミット内容と `git write-tree` の SHA、作成先 `OWNER/REPO`、公開範囲、`origin` と push 対象の `main` を提示する。初回コミット、リポジトリ作成、remote 登録、push は一括承認できる。Public は一括承認の中でも公開範囲の明示承認が必要。対象や内容が変われば改めて承認を得る。
2. 承認されたツリー SHA をコミット直前に照合し、初回コミットを作る。作成後と再開時は `main` にある親なしの初回コミットが承認済みツリーと一致することを確認する。一致する初回コミットがあれば再利用し、既存の履歴や承認済みツリーとの不一致があれば停止する。Git コマンドは対象の作業ツリーと `.git` に対して実行し、別のリポジトリやインデックスを指定する環境変数の影響を除く。
3. 対象の存在と権限を再確認し、承認後に GitHub の作成 API で空のリポジトリを作る。個人用は `POST /user/repos`、組織用は `POST /orgs/OWNER/repos` を使い、`auto_init` は無効にして承認された公開範囲を明示する。作成成功を示すレスポンスのリポジトリ ID を、元の作成先・公開範囲と併せてローカル Git 設定に記録する。再開時は記録済み ID を GitHub の実際の応答と照合する。作成結果が不明で同名リポジトリがある場合、作成レスポンスなどで同一性を確認できるまで停止する。既存の別リポジトリは使用しない。
4. GitHub から取得した ID、`OWNER/REPO`、公開範囲を承認内容および記録と照合してから、GitHub が返した URL を `origin` に登録する。push 直前にも照合し、`git remote get-url --all origin` と `git remote get-url --push --all origin` の結果が承認済み URL の各1件であることを確認する。ID、作成先、公開範囲、URL のいずれかが不一致なら停止する。`git ls-remote origin` が成功して参照を返さない場合は、`git push --no-follow-tags origin SHA:refs/heads/main` で承認済みの初回コミットだけを送る。リモート `main` がその SHA と一致する場合は push 済みとして扱う。予期しないリモート履歴があれば停止する。force push は禁止する。
5. GitHub 側の URL、リポジトリ ID、公開範囲、既定ブランチ、リモート `main` の SHA を照合する。出力先と採用元 SHA、初回コミット SHA、GitHub URL を報告する。途中で失敗した場合は完了した工程と確認できた Git・GitHub の状態を報告し、承認済みで検証できる残りの工程から再開する。
