"""Check the first-run links, prompt structure, and reporting paths locally with PyYAML."""
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlparse, parse_qs
import yaml

repo = sys.argv[1]
tree = Path(sys.argv[2])
version, form_name, intake, help_form = {
    "execsurface": ("1.0.1", "independent-evaluation.yml", "118", "adoption-integration.yml"),
    "reprocert": ("1.1.0", "first-run.yml", "17", "adoption.yml")
}[repo]
p = tree / ".github/ISSUE_TEMPLATE"
doc = (tree / "README.md").read_text()
template = (p / form_name).read_text()
form = yaml.safe_load(template)
assert form["name"] and form["description"] and len(form["name"]) < 64
assert form["title"] and form["body"] and form["body"][0]["type"] == "markdown"
fields = [f for f in form["body"] if f["type"] != "markdown"]
items = {f["id"]: f for f in fields}
assert len(fields) == len(items) == len({f["attributes"]["label"] for f in fields})
for ident, f in items.items():
    assert re.fullmatch("[a-zA-Z0-9_-]+", ident)
    assert f["type"] in ("input", "textarea", "dropdown", "checkboxes")
    if f["type"] == "dropdown":
        opts = f["attributes"]["options"]
        assert len(set(opts)) == len(opts) and all(isinstance(o, str) for o in opts)
    if f["type"] == "checkboxes":
        assert all(o["required"] is True for o in f["attributes"]["options"])
    else:
        assert type(f["validations"]["required"]) is bool
assert items["first_attempt"]["validations"]["required"]
assert items["consent"]["attributes"]["options"][0]["required"]
for ident in (["doctor"] if repo == "execsurface" else ["verdict","verification"]):
    field = items[ident]
    assert field["type"] == "input", "A blank form must not preselect an outcome"
    assert field["validations"]["required"] is True
    assert all(k not in field["attributes"] for k in ["value", "default", "options", "placeholder"])
assert version in template and "0.1.0-alpha.3" not in template
prefix = f"https://github.com/AETHERXGLOBAL/{repo}"
assert prefix + "/issues/new?template=" + form_name in doc
assert prefix + "/issues/" + intake in doc
assert prefix + "/issues/new?template=" + help_form in template
assert prefix + "/blob/main/SECURITY.md" in template
for link in re.findall(r"\]\((https://[^)]+)\)", template):
    assert link.startswith(prefix + "/")
    if "?template=" in link:
        name = parse_qs(urlparse(link).query)["template"][0]
        assert (p / name).is_file()
assert "redact" in (doc + template).lower()
if repo == "execsurface":
    assert "Did not reach doctor" in items["doctor"]["attributes"]["description"]
    assert items["independence"]["attributes"]["options"][0]["required"]
    assert all(items[i]["validations"]["required"] for i in ("command","baseline","unchanged","drift","reproduce"))
    assert "#engineering-participation" in doc and "#selected-external-engineering-contributions" not in doc
    assert "target status" in template and "If skipped" in template
else:
    assert "No verdict produced" in items["verdict"]["attributes"]["description"]
    assert "Did not run" in items["verification"]["attributes"]["description"]
    assert "FAIL" in items["verdict"]["attributes"]["description"] and "Verified" in items["verification"]["attributes"]["description"]
    assert prefix + "/issues/7" in doc
print(json.dumps(dict(repository=repo, version=version, form=form_name, fields=len(fields), no_initial_verdict="PASS", local_schema="PASS", routing="PASS", early_stop_option="PASS", scope="Local YAML and link assertions. Live form submission excluded.")))
