# Jiraインシデント自動反映 — 現場用Claude Code実装キット

本番インシデントのJiraチケット（事象・根本原因・再発防止策）を、テスト、CI、レビュースキル、設計・運用ガードレールの**改善案**へ変換できるかを、現場のClaude Codeで安全に検証するための、一般化した設計・実装キットです。設計書は [docs/design.md](docs/design.md)（Markdown正本）に収録しています。

> **公開リポジトリとしての注意**
> - 実在組織の内部情報、実チケット、個人情報、認証情報は含みません。fixtureはすべて架空です。
> - Phase 1読み取り専用PoC用です。Phase 2以降（B部）は未承認の設計案であり、このキットの実装対象ではありません。
> - 利用組織の規程、データ利用条件、権限、製品仕様の確認が前提です。確認なしに実チケットや製品コードを外部サービスへ送らないでください。
> - ライセンスは [MIT](LICENSE) です。無保証であり、利用組織の規程・権限確認の代替にはなりません。

## このキットで作るもの／作らないもの

| 作る（Phase 0〜1） | 作らない（Phase 2以降・今回は承認しない） |
|---|---|
| Phase 0確認・棚卸しの記録 | 定常ポーリング、Webhook受信 |
| 過去チケットの読み取り専用PoC | 自動MR／課題作成、Jira書き戻し |
| 秘匿化＋独立再スキャン＋人の監査 | 製品コードの変更・実行、配布 |
| 根拠付き抽出、分類案、提案案、fixture eval | 実MR shadow、パターンのactive／blocking化 |
| 人の採点とGo／条件付きGo／No-Go／再PoC判定 | 本導入・拡大 |

PoCのGoは「Phase 2の対象選定へ進む」という意味だけです。実装や本導入の承認ではありません。手作業編纂、テスト化への集中、チケット品質改善が合理的という結論も、PoCの成功した結論です。

## 成果物の形

スキルだけでは作りません。次のリポジトリとして実装します。

- **スキル**（`skills/`）: 進行、抽出・分類・パターン案、採点補助というAI判断の手順
- **決定的スクリプト**: 取得、許可リスト適用、秘匿化、ハッシュ、スキーマ検証、実行記録、集計
- **スキーマ**（`schemas/`）: 抽出、実行パターン案、実行記録、PoC採点、fixture
- **設定**（`config/`）: Phase 0確認結果と件数閾値。秘密値は入れず環境変数名だけ
- **テスト**（`tests/`、`fixtures/`）: 架空チケットでの完走とP1受け入れ条件

言語とリポジトリ構成は現場の既存規約に合わせます。このキットは勝手に固定しません。

## 最初に人がやること

1. [docs/design.md](docs/design.md) のA部と、このREADMEを読む。B部は今回承認しない範囲の確認だけに使う。
2. [docs/phase0-checklist.md](docs/phase0-checklist.md)（会議用1枚。正本はdesign.md A2・A3）で確認項目、担当、期限、停止条件を揃え、`config/phase0.yaml` の意思決定シート（承認範囲、責任者／最終判断者／最終承認者、投資上限、判断日、対象範囲、データ条件）を埋める。最終判断者は推進・実装当事者以外にする。
3. 実装者以外の秘匿化監査者と採点者を決める。実在しなければ開始しない。
4. 資格情報は現場の承認された方法で用意し、このリポジトリには環境変数**名**だけを書く。実値をファイル、プロンプト、ログへ入れない。
5. 下の最初のプロンプトをClaude Codeへ渡す。

未記入の設定がある間、実装は実データ処理を拒否しなければなりません（ダミーfixtureでの開発は可）。架空fixtureは `synthetic_dummy` として実データ区分と分け、ダミー入口はキットのfixtureと事前承認・記録済みの置き場だけに制限します。`reference_only` の実チケットから本文由来の値や内容を持つ提案案を作らず、隔離・取得不能・処理失敗を含む実行を成功扱いにしません。

## Claude Codeへ渡す最初のプロンプト

```text
このリポジトリの CLAUDE.md、README.md、docs/design.md（prompts/01が指定する必読節A1〜A7・A11。自己判断で省略せず、報告に読んだ節と未読節を明記）、docs/implementation-plan.md を読んでください。
まだ実装も実データ取得もしないでください。

まず prompts/01-phase0-investigation.md に従い、現場の既存ハーネス／レビュースキル／リポジトリ規約と、
config/phase0.yaml の未記入・未確認事項を調査して、確認結果と「人にしか決められない事項」を分けて報告してください。
未確認の製品仕様や社内規程を推測で埋めないでください。Phase 2の自動MR・配布・active化は範囲外です。
報告後に私の承認を待ってください。
```

## 進行順と人の承認ゲート

| 段階 | プロンプト | ゲート |
|---|---|---|
| 1. Phase 0調査 | [prompts/01-phase0-investigation.md](prompts/01-phase0-investigation.md) | 人が確認結果と未決事項を承認 |
| 2. 実装計画 | [prompts/02-implementation-plan.md](prompts/02-implementation-plan.md) | 人が構成・言語・範囲を承認 |
| 3. ダミー実装 | [prompts/03-dummy-implementation.md](prompts/03-dummy-implementation.md) | fixture完走とテスト結果を人が確認 |
| 4. 実データ接続前チェック | [prompts/04-real-data-precheck.md](prompts/04-real-data-precheck.md) | Phase 0完了条件（design.md A2）を人が確認 |
| 5. PoC実行 | [prompts/05-poc-run.md](prompts/05-poc-run.md) | 送信前全件監査、人の採点 |
| 6. 最終報告 | [prompts/06-final-report.md](prompts/06-final-report.md) | 最終判断者が判定 |

段階を飛ばさないでください。特に、ダミー完走前とPhase 0完了前に実チケットをLLMへ送らないでください。

## キット自体の検証

```bash
python3 tools/validate_kit.py
```

JSON／YAMLのパース、JSON Schema自体の妥当性、fixtureとサンプルのスキーマ検証、スキーマの否定系、実行記録の件数合計、Markdownの相対リンク確認を行います。`.venv` 等の依存環境と生成物は走査から除外します。必要な依存は [tools/requirements-validate.txt](tools/requirements-validate.txt) の `jsonschema` と `PyYAML` だけで、`pytest` は不要です。依存が無い環境では、部分的な合格数を出さず、依存不足として明確に失敗し検証未完了と表示します。ダミー実装や検証の前に、利用組織で承認された環境・方法（承認済みミラーからの隔離venv、承認済み標準環境、現場のロックファイル等。例は [CLAUDE.md](CLAUDE.md) の「検証依存の扱い」）で依存を用意・確認してください。承認なしに外部から導入したり、承認された用意方法が確認できないまま代替実装へ進んだりしないでください。スキーマ検証器の自作は基準実装との同等性テストなしでは不可です。

## 完了の定義

- [tests/acceptance.md](tests/acceptance.md) のP1受け入れ条件を、ダミーと（承認された範囲の）実データで確認済み
- 版付き実行記録から入力、注入疑い、モデル、プロンプト／秘匿化版、スキーマごとの版、結果（取得不能と処理失敗を分けた件数）を辿れる
- [docs/poc-rubric.md](docs/poc-rubric.md) の判定表が分母付きで埋まり、最終判断者の判定と理由が記録されている
- MR／課題作成、Jira書き戻し、配布、実MRへの指摘表示を行っていない
- 限界（10〜20件で分からないこと）が最終報告に明記されている

## ファイル案内

- [CLAUDE.md](CLAUDE.md) — Claude Code向け恒久指示
- [docs/design.md](docs/design.md) — 設計書のMarkdown正本
- [docs/implementation-plan.md](docs/implementation-plan.md) — タスク分割と受け入れ条件
- [docs/security-and-data.md](docs/security-and-data.md) — データ区分と秘匿化監査
- [docs/poc-rubric.md](docs/poc-rubric.md) — 判定表と写像規則
- [docs/phase0-checklist.md](docs/phase0-checklist.md) — Phase 0の会議用1枚チェックリスト（正本はdesign.md A2・A3）
- [fixtures/README.md](fixtures/README.md) — 架空fixtureの説明
- [CONTRIBUTING.md](CONTRIBUTING.md) — 貢献のしかた（実データを持ち込まない、架空fixtureで再現する）
- [SECURITY.md](SECURITY.md) — 脆弱性や秘匿情報らしきものの扱い
