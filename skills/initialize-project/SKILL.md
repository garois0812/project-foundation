---
name: initialize-project
description: Project Foundation の採用版を指定し、新規または空のローカルディレクトリに共通規約とプロジェクトテンプレートを展開する。
---

# プロジェクトの初期化

出力先、Foundation のタグ・ブランチ・コミット、ローカル Git 初期化の要否を依頼から確定する。出力先には既存の親ディレクトリを持つパスを使う。既存プロジェクトへの共通規約の取り込みは、Foundation の README にある更新手順を参照する。

```sh
python3 /path/to/initialize-project/scripts/initialize-project.py --ref REF /absolute/path/to/project
```

スクリプトのパスはこの Skill の配置先を基準に解決する。依頼にローカル Git 初期化が含まれる場合は `--git` を付ける。成功したら出力先、`.foundation-version` の SHA、Git 初期化の結果を確認し、生成先の README と AGENTS.md に残る記入項目を報告する。
