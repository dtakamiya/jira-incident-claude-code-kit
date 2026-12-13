#!/usr/bin/env python3
"""キット自体の検証: JSON/YAML、JSON Schema、fixture/サンプル、相対リンク。
秘密値や実データは読まない。依存が無い場合は失敗として報告する。"""
import copy, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# 依存環境と生成物はキット本体ではない。中のJSON/YAML/Markdownで件数が膨らんだり誤失敗したりしないよう走査から外す。
EXCLUDED_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules", ".tox", ".nox", "runs", "outputs"}
def kit_files(pattern):
    return sorted(p for p in ROOT.rglob(pattern) if not EXCLUDED_DIRS.intersection(p.relative_to(ROOT).parts))
errors, checks = [], 0

def check(name, fn):
    global checks; checks += 1
    try: fn(); print(f"OK   {name}")
    except Exception as e: errors.append(f"{name}: {e}"); print(f"FAIL {name}: {e}")

try:
    import yaml
except ImportError:
    yaml = None
try:
    from jsonschema import Draft202012Validator
except ImportError:
    Draft202012Validator = None

missing = [n for n, m in (("PyYAML", yaml), ("jsonschema", Draft202012Validator)) if m is None]
if missing:
    # 部分的な合格数を出さない。依存不足は検証未完了として明確に失敗させる。
    print(f"FAIL dependency: {', '.join(missing)} がありません")
    print("検証未完了: 承認された環境・方法で依存を用意してから再実行してください。黙って代替実装へ進まないでください。")
    sys.exit(1)
print("OK   dependency PyYAML / jsonschema"); checks += 1

json_files = kit_files("*.json")
for p in json_files:
    check(f"json {p.relative_to(ROOT)}", lambda p=p: json.loads(p.read_text(encoding="utf-8")))
if yaml:
    for p in sorted(kit_files("*.yaml") + kit_files("*.yml")):
        check(f"yaml {p.relative_to(ROOT)}", lambda p=p: yaml.safe_load(p.read_text(encoding="utf-8")))

if Draft202012Validator:
    schemas = {}
    for p in sorted((ROOT/"schemas").glob("*.json")):
        s = json.loads(p.read_text(encoding="utf-8")); schemas[p.name] = s
        check(f"schema {p.name}", lambda s=s: Draft202012Validator.check_schema(s))
    pairs = [("fixtures/tickets.json","fixture-case.schema.json"),
             ("fixtures/examples/extraction.json","extraction.schema.json"),
             ("fixtures/examples/pattern-proposal.json","pattern-proposal.schema.json"),
             ("fixtures/examples/run-record.json","run-record.schema.json"),
             ("fixtures/examples/poc-score.json","poc-score.schema.json")]
    for data, schema in pairs:
        def run(data=data, schema=schema):
            d = json.loads((ROOT/data).read_text(encoding="utf-8"))
            errs = sorted(Draft202012Validator(schemas[schema]).iter_errors(d), key=lambda e: list(e.path))
            if errs: raise AssertionError("; ".join(f"{list(e.path)} {e.message}" for e in errs))
        check(f"validate {data} against {schema}", run)

    # 否定系: スキーマの穴が再び開いていないことを確認する
    def example(name): return json.loads((ROOT/"fixtures/examples"/name).read_text(encoding="utf-8"))
    EXAMPLES = {"run-record.schema.json": "run-record.json", "pattern-proposal.schema.json": "pattern-proposal.json", "extraction.schema.json": "extraction.json"}
    def rejects(schema, mutate, base=None):
        def run():
            d = copy.deepcopy(base() if base else example(EXAMPLES[schema])); mutate(d)
            if Draft202012Validator(schemas[schema]).is_valid(d): raise AssertionError("不正な入力が通った")
        return run
    def accepts(schema, make):
        def run():
            errs = list(Draft202012Validator(schemas[schema]).iter_errors(make()))
            if errs: raise AssertionError("; ".join(e.message for e in errs))
        return run
    check("reject run-record without needs_review", rejects("run-record.schema.json", lambda d: d["results"].pop("needs_review")))
    check("reject run-record negative needs_review", rejects("run-record.schema.json", lambda d: d["results"].update(needs_review=-1)))
    check("reject run-record non-integer needs_review", rejects("run-record.schema.json", lambda d: d["results"].update(needs_review="1")))
    check("reject owner as UNDECIDED string", rejects("pattern-proposal.schema.json", lambda d: d.update(owner="UNDECIDED")))
    check("reject decided owner with placeholder", rejects("pattern-proposal.schema.json", lambda d: d.update(owner={"decision":"decided","value":"UNDECIDED"})))
    check("reject decided expiry without value", rejects("pattern-proposal.schema.json", lambda d: d.update(expiry={"decision":"decided","value":None})))
    check("reject undecided owner with value", rejects("pattern-proposal.schema.json", lambda d: d.update(owner={"decision":"undecided","value":"someone"})))
    def undecided_ok():
        d = example("pattern-proposal.json"); d["owner"]={"decision":"undecided","value":None}; d["expiry"]={"decision":"undecided","value":None}
        errs=list(Draft202012Validator(schemas["pattern-proposal.schema.json"]).iter_errors(d))
        if errs: raise AssertionError("; ".join(e.message for e in errs))
    check("accept formally undecided owner/expiry", undecided_ok)
    check("reject run-record without unavailable", rejects("run-record.schema.json", lambda d: d["results"].pop("unavailable")))
    check("reject run-record negative unavailable", rejects("run-record.schema.json", lambda d: d["results"].update(unavailable=-1)))
    check("reject run-record without injection_suspicion", rejects("run-record.schema.json", lambda d: d["inputs"][0].pop("injection_suspicion")))
    check("reject run-record bad injection_suspicion", rejects("run-record.schema.json", lambda d: d["inputs"][0].update(injection_suspicion="confirmed")))
    check("reject run-record single versions.schema", rejects("run-record.schema.json", lambda d: d["versions"].update(schema=d["versions"].pop("schemas")["extraction"])))
    check("reject run-record schema 1.2", rejects("run-record.schema.json", lambda d: d.update(schema_version="1.2")))

    # reference_only: 参照メタ情報だけを通し、本文由来の内容値を全欄で拒否する
    def reference_only():
        d = example("extraction.json")
        d.update(source_kind="real_ticket", data_classification="reference_only", impact=None,
                 scope={"components": [], "path_candidates": [], "apis": []},
                 why_missed={"detection": None, "review": None, "test": None},
                 duplicate_candidates=[{"ref": "issue-ref", "relation": "unknown", "reason": None}],
                 open_questions=[])
        for f in ("failure_mode", "violated_invariant", "stated_countermeasure"):
            d[f].update(value=None, basis="withheld")
        for item in d["trigger_conditions"]:
            item.update(value=None, basis="withheld")
        return d
    check("accept reference_only extraction with references only", accepts("extraction.schema.json", reference_only))
    check("reject reference_only stated value", rejects("extraction.schema.json", lambda d: d["failure_mode"].update(value="content", basis="stated"), reference_only))
    check("reject reference_only trigger value", rejects("extraction.schema.json", lambda d: d["trigger_conditions"][0].update(value="content", basis="inferred"), reference_only))
    check("reject reference_only impact", rejects("extraction.schema.json", lambda d: d.update(impact="content"), reference_only))
    check("reject reference_only scope", rejects("extraction.schema.json", lambda d: d["scope"].update(components=["component"]), reference_only))
    check("reject reference_only why_missed", rejects("extraction.schema.json", lambda d: d["why_missed"].update(review="content"), reference_only))
    check("reject reference_only duplicate reason", rejects("extraction.schema.json", lambda d: d["duplicate_candidates"][0].update(reason="content"), reference_only))
    check("reject reference_only open questions", rejects("extraction.schema.json", lambda d: d.update(open_questions=["content"]), reference_only))
    def real_poc():
        d = example("extraction.json"); d.update(source_kind="real_ticket", data_classification="poc_storage"); return d
    check("accept real poc_storage extraction", accepts("extraction.schema.json", real_poc))
    check("reject real ticket as synthetic_dummy", rejects("extraction.schema.json", lambda d: d.update(source_kind="real_ticket")))
    check("reject synthetic dummy as poc_storage", rejects("extraction.schema.json", lambda d: d.update(data_classification="poc_storage")))
    check("reject withheld outside reference_only", rejects("extraction.schema.json", lambda d: d["failure_mode"].update(value=None, basis="withheld")))
    check("reject extraction schema 1.0", rejects("extraction.schema.json", lambda d: d.update(schema_version="1.0")))
    def real_proposal():
        d = example("pattern-proposal.json"); d.update(source_kind="real_ticket", data_classification="poc_storage"); return d
    check("accept real poc_storage proposal", accepts("pattern-proposal.schema.json", real_proposal))
    check("reject reference_only proposal", rejects("pattern-proposal.schema.json", lambda d: d.update(source_kind="real_ticket", data_classification="reference_only")))
    check("reject real proposal as synthetic_dummy", rejects("pattern-proposal.schema.json", lambda d: d.update(source_kind="real_ticket")))
    check("reject synthetic proposal as proposal_ok", rejects("pattern-proposal.schema.json", lambda d: d.update(data_classification="proposal_ok")))
    check("reject pattern-proposal schema 1.1", rejects("pattern-proposal.schema.json", lambda d: d.update(schema_version="1.1")))
    def counts_match(d):
        # 合計=入力件数はJSON Schema単体では強制できない。実装側も同じ検査を決定的スクリプトとテストで強制すること。
        if sum(d["results"].values()) != len(d["inputs"]): raise AssertionError("results合計がinputs件数と一致しない")
    check("run-record counts match inputs", lambda: counts_match(example("run-record.json")))
    def mismatch_rejected():
        d = example("run-record.json"); d["results"]["unavailable"] += 1
        try: counts_match(d)
        except AssertionError: return
        raise AssertionError("件数不一致が通った")
    check("reject run-record count mismatch (deterministic check)", mismatch_rejected)

    # 実行状態決定表（design.md A6）: 状態・件数・failuresの主な関係をスキーマで強制する
    def run_record(status, results=None, failures=None, n_inputs=None):
        d = example("run-record.json")
        d["status"] = status
        d["results"] = {k: 0 for k in d["results"]}; d["results"].update(results or {})
        d["failures"] = [{"scope": x, "reason": "dummy", "retry_condition": "dummy"} for x in (failures or [])]
        n = sum(d["results"].values()) if n_inputs is None else n_inputs
        d["inputs"] = [{"issue_id": f"dummy-{i}", "content_hash": None, "fetch_state": "fetched",
                        "injection_suspicion": "not_checked"} for i in range(n)]
        return d
    def status_case(*a, **kw): return lambda: run_record(*a, **kw)
    check("accept succeeded with needs_confirmation/needs_review only",
          accepts("run-record.schema.json", status_case("succeeded", {"needs_confirmation": 1, "needs_review": 1})))
    check("accept succeeded with zero enumerated inputs",
          accepts("run-record.schema.json", status_case("succeeded")))
    for field in ("unavailable", "quarantined", "failed"):
        check(f"reject succeeded with {field}",
              rejects("run-record.schema.json", lambda d: None, status_case("succeeded", {"processed": 1, field: 1}, [field])))
    check("reject succeeded with failures",
          rejects("run-record.schema.json", lambda d: None, status_case("succeeded", {"processed": 1}, ["run"])))
    check("accept partially_failed with quarantine and unavailable",
          accepts("run-record.schema.json", status_case("partially_failed", {"processed": 1, "quarantined": 1, "unavailable": 1}, ["quarantined", "unavailable"])))
    check("reject partially_failed without abnormal inputs",
          rejects("run-record.schema.json", lambda d: None, status_case("partially_failed", {"processed": 1}, ["run"])))
    check("reject partially_failed without completed inputs",
          rejects("run-record.schema.json", lambda d: None, status_case("partially_failed", {"failed": 1}, ["failed"])))
    check("reject partially_failed without failures",
          rejects("run-record.schema.json", lambda d: None, status_case("partially_failed", {"processed": 1, "failed": 1})))
    check("accept failed before enumeration",
          accepts("run-record.schema.json", status_case("failed", failures=["run"])))
    check("accept failed with only abnormal inputs",
          accepts("run-record.schema.json", status_case("failed", {"unavailable": 1, "failed": 1}, ["unavailable", "failed"])))
    check("reject failed with completed inputs",
          rejects("run-record.schema.json", lambda d: None, status_case("failed", {"needs_review": 1, "failed": 1}, ["failed"])))
    check("reject failed without failures",
          rejects("run-record.schema.json", lambda d: None, status_case("failed")))
    check("accept stopped before enumeration",
          accepts("run-record.schema.json", status_case("stopped", failures=["run"])))
    check("reject stopped after enumeration",
          rejects("run-record.schema.json", lambda d: None, status_case("stopped", {"failed": 1}, ["run"])))
    check("reject run-record without failures", rejects("run-record.schema.json", lambda d: d.pop("failures")))

def links():
    missing = []
    for p in kit_files("*.md"):
        text = re.sub(r"```.*?```", "", p.read_text(encoding="utf-8"), flags=re.S)
        for target in re.findall(r"\]\(([^)]+)\)", text):
            if target.startswith(("http://","https://","#","mailto:")): continue
            t = target.split("#")[0]
            if t and not (p.parent/t).resolve().exists(): missing.append(f"{p.relative_to(ROOT)} -> {target}")
    if missing: raise AssertionError("; ".join(missing))
check("markdown relative links", links)

def cases_match_acceptance():
    # cases.jsonとacceptance.mdの表のIDが、順序も含めて一致すること
    ids = [c["id"] for c in json.loads((ROOT/"tests/cases.json").read_text(encoding="utf-8"))["cases"]]
    table = re.findall(r"^\| (P1-[NF]\d+) \|", (ROOT/"tests/acceptance.md").read_text(encoding="utf-8"), flags=re.M)
    if ids != table: raise AssertionError(f"cases.json {ids} != acceptance.md {table}")
check("cases.json IDs match acceptance.md", cases_match_acceptance)

def config_template_classification():
    # design.md A2: 決定必須は初期null（[]は人の決定）、既定値・固定方針はテンプレート値のまま
    p = yaml.safe_load((ROOT/"config/phase0.yaml").read_text(encoding="utf-8"))
    t = yaml.safe_load((ROOT/"config/poc-thresholds.yaml").read_text(encoding="utf-8"))
    assert p["sample"]["exclusion_reasons"] is None
    assert t["mapping"]["conditional_rows"] is None
    assert p["dummy_fixtures"]["approved_additional_locations"] == []
    assert p["checks"]["research_only"] == []
    assert p["checks"]["human_confirmations"] == []
    assert p["jira"]["include_attachments"] is False and p["jira"]["include_comments"] is False
    assert p["data_classification"]["derived_inherits_source"] is True
    assert p["data_classification"]["downgrade_requires_human_approval"] is True
    assert t["required"]["severe_leaks_max"] == 0
    assert t["mapping"]["conflict_priority"] == ["no_go", "re_poc", "conditional_go", "go"]
check("config template field classification defaults", config_template_classification)

def config_gate_definitions_present():
    # design.md A2の2定義が、受け入れ条件とテンプレートから消えていないこと（意味の検証ではない）
    design = (ROOT/"docs/design.md").read_text(encoding="utf-8")
    acceptance = (ROOT/"tests/acceptance.md").read_text(encoding="utf-8")
    for text in (design, acceptance):
        assert "human_check" in text and "checks.human_confirmations" in text
        assert "phase1_required: [{}]" in text and "jira_projects" in text and "TODO" in text
    assert "{item, confirmed_by, confirmed_at, conclusion, evidence}" in design
    assert "{item, owner, contact, deadline, result, evidence, constraints}" in design
check("config gate human_check and list-element definitions", config_gate_definitions_present)

def reader_and_unknown_key_definitions_present():
    # design.md A2/A7の3定義が受け入れ条件から消えていないこと（意味の検証ではない）
    design = (ROOT/"docs/design.md").read_text(encoding="utf-8")
    acceptance = (ROOT/"tests/acceptance.md").read_text(encoding="utf-8")
    for text in (design, acceptance):
        assert "_read_yaml(path)" in text and "ファイル読み取り補助すべて" in text
        assert "approver: 123" in text and "approver: false" in text
        assert "phase0.yaml:jira.mystery_nested" in text
    assert "checks.research_only" in design and "未知キーの下は辿らず" in design
check("file-reader, structured-type and nested unknown-key definitions", reader_and_unknown_key_definitions_present)

print(f"\n{checks-len(errors)}/{checks} checks passed")
sys.exit(1 if errors else 0)
