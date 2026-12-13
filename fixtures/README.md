# fixtures

すべて架空です。実在組織、実チケット、個人情報、認証情報を含みません。秘匿情報らしき文字列のケースも、実在しない例示文字列だけを使います。

- `tickets.json` — 通常・機械化向き、レビュー向き、運用向き、設計向き、記載不足、重複、一回性、複数要因、秘匿情報らしき文字列、抽象策のみ、差し戻し、本文中の命令、取得不能の13件。各件に期待する扱い、反映先、注意点を持つ。
- `examples/` — スキーマ検証用の最小サンプル（抽出、パターン案、実行記録、採点）。

期待値はダミー完走の確認用であり、実チケットの正解分類ではありません。実データの正解ラベルは人が付けます。ダミー成果物の `source_kind` と `data_classification` は両方 `synthetic_dummy` とし、`reference_only` や `poc_storage` へ倒しません。

ダミー入口が既定で読めるのは `fixtures/tickets.json` だけです。任意パス、未承認の置き場、シンボリックリンク等は、`dummy-` 等の命名があっても拒否します。追加の置き場は `config/phase0.yaml` の `dummy_fixtures.approved_additional_locations` へ使用前に承認・記録されたリポジトリ内の架空fixtureだけです（設計の正本は `docs/design.md` A7）。

検証: リポジトリ直下で `python3 tools/validate_kit.py`
