#!/usr/bin/env python3
"""キット自体の検証: JSON/YAML、JSON Schema、fixture/サンプル、相対リンク。
秘密値や実データは読まない。依存が無い場合は失敗として報告する。"""
import json, re, sys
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

check("dependency PyYAML", lambda: (_ for _ in ()).throw(RuntimeError("PyYAML がありません")) if yaml is None else None)
check("dependency jsonschema", lambda: (_ for _ in ()).throw(RuntimeError("jsonschema がありません")) if Draft202012Validator is None else None)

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
