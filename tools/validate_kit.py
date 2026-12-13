#!/usr/bin/env python3
"""キット自体の検証: JSON/YAML、JSON Schema、fixture/サンプル、相対リンク。
秘密値や実データは読まない。依存が無い場合は失敗として報告する。"""
import copy, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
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

json_files = sorted(ROOT.rglob("*.json"))
for p in json_files:
    check(f"json {p.relative_to(ROOT)}", lambda p=p: json.loads(p.read_text(encoding="utf-8")))
if yaml:
    for p in sorted(list(ROOT.rglob("*.yaml")) + list(ROOT.rglob("*.yml"))):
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
    def rejects(schema, mutate):
        def run():
            d = copy.deepcopy(example("run-record.json" if "run" in schema else "pattern-proposal.json")); mutate(d)
            if Draft202012Validator(schemas[schema]).is_valid(d): raise AssertionError("不正な入力が通った")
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

def links():
    missing = []
    for p in ROOT.rglob("*.md"):
        text = re.sub(r"```.*?```", "", p.read_text(encoding="utf-8"), flags=re.S)
        for target in re.findall(r"\]\(([^)]+)\)", text):
            if target.startswith(("http://","https://","#","mailto:")): continue
            t = target.split("#")[0]
            if t and not (p.parent/t).resolve().exists(): missing.append(f"{p.relative_to(ROOT)} -> {target}")
    if missing: raise AssertionError("; ".join(missing))
check("markdown relative links", links)

print(f"\n{checks-len(errors)}/{checks} checks passed")
sys.exit(1 if errors else 0)
