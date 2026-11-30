"""Manage individual document fields and owned links without replacing user state."""

import json
from dataclasses import dataclass
from pathlib import Path
from agentnix.config.rendering import parse, serialize, leaves, lookup, assign
from agentnix.errors import StackError
from agentnix.state.generations import capture, change, text_change
from agentnix.state.paths import check_project_parent


@dataclass
class Document:
    path: Path
    fields: dict
    format: str = "json"


@dataclass
class Link:
    path: Path
    target: Path


def plan(
    state: Path,
    documents: list[Document],
    links: list[Link],
    *,
    adopt: bool = False,
    partial: bool = False,
    project: Path | None = None,
):
    manifest = state / "ownership.json"
    old = json.loads(manifest.read_text()) if manifest.exists() else {"documents": {}, "links": {}}
    new = {"documents": {}, "links": {}}
    changes, summary = [], []
    combined = {}

    for doc in documents:
        name = str(doc.path.absolute())
        if name not in combined:
            combined[name] = Document(doc.path, {}, doc.format)
        from agentnix.config.merge import merge

        existing_fields = leaves(combined[name].fields)
        for field, value in leaves(doc.fields).items():
            for other, prior in existing_fields.items():
                if (field == other and value != prior) or (
                    field != other
                    and (field[: len(other)] == other or other[: len(field)] == field)
                ):
                    raise StackError(
                        f"Conflicting generated settings for {name}: {'.'.join(field)}"
                    )
        combined[name].fields = merge(combined[name].fields, doc.fields)
    for name in sorted(set(combined) | set(old["documents"])):
        previous = old["documents"].get(name, {})
        doc = combined.get(name)
        path = Path(name)
        check_project_parent(path, project)
        existing = capture(path)
        if existing["kind"] == "link":
            raise StackError(f"Refusing to replace a symlinked configuration: {path}")
        if existing["kind"] == "file" and not previous and not adopt:
            raise StackError(
                f"Existing configuration requires explicit adoption: {path}; use --adopt"
            )
        format = doc.format if doc else previous["format"]
        current = parse(existing["value"], format) if existing["kind"] == "file" else {}
        desired = leaves(doc.fields) if doc else {}
        records = {}
        prior_fields = previous.get("fields", {})
        field_keys = {json.dumps(list(k)): k for k in desired}
        field_keys.update({key: tuple(json.loads(key)) for key in prior_fields})
        edited = []
        for key, field in field_keys.items():
            actual = lookup(current, field)
            owned = prior_fields.get(key)
            if owned and actual != owned["value"]:
                raise StackError(f"Managed field changed externally: {path} ({'.'.join(field)})")
            if field in desired:
                wanted = {"present": True, "value": desired[field]}
                records[key] = {"original": owned["original"] if owned else actual, "value": wanted}
            elif partial:
                wanted = owned["value"]
                records[key] = owned
            else:
                wanted = owned["original"]
            if actual != wanted:
                assign(current, field, wanted)
                edited.append(".".join(field))
        if records:
            new["documents"][name] = {"format": format, "fields": records}
        if edited:
            changes.append(
                text_change(path, serialize(current, format), existing.get("mode", 0o600) & 0o600)
            )
            summary.append({"path": name, "fields": edited})
    wanted_links = {}
    for link in links:
        name, target = str(link.path.absolute()), str(link.target.absolute())
        if name in wanted_links and wanted_links[name] != target:
            raise StackError(f"Multiple integrations target the same content path: {name}")
        if name in combined:
            raise StackError(f"Configuration and content target the same path: {name}")
        wanted_links[name] = target
    for name in sorted(set(wanted_links) | set(old["links"])):
        path = Path(name)
        check_project_parent(path, project)
        existing = capture(path)
        previous = old["links"].get(name)
        if previous and existing != previous["value"]:
            raise StackError(f"Managed link changed externally: {name}")
        if name in wanted_links:
            wanted = {"kind": "link", "value": wanted_links[name]}
            if not previous and existing["kind"] != "absent":
                raise StackError(
                    f"Content already exists at {name}; move it before enabling this integration"
                )
            new["links"][name] = {
                "original": previous["original"] if previous else existing,
                "value": wanted,
            }
        elif partial:
            wanted = previous["value"]
            new["links"][name] = previous
        else:
            wanted = previous["original"]
        if existing != wanted:
            changes.append(change(Path(name), wanted))
            summary.append(
                {"path": name, "operation": "link" if wanted["kind"] == "link" else "remove"}
            )
    changes.append(text_change(manifest, json.dumps(new, indent=2) + "\n"))
    return changes, summary
