"""Job-posting matching and resume coverage reporting."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from resume_builder.resume.models import GapRequest, MatchRequest

TOKEN_RE = re.compile(r"[a-z0-9+#]+(?:[./-][a-z0-9+#]+)*")
TERM_ALIASES: dict[str, str] = {
    "csharp": "c#",
    "cpp": "c++",
    "golang": "go",
    "javascript": "js",
    "typescript": "ts",
    "postgresql": "postgres",
    "k8s": "kubernetes",
}
GAP_GLOSSARY: dict[str, list[str]] = {
    "C#": ["c#", "csharp", "c sharp"],
    "C++": ["c++", "c++23", "cpp"],
    ".NET": [".net", "dotnet"],
    "Python": ["python"],
    "JavaScript": ["javascript", "js"],
    "Blazor": ["blazor"],
    "CSS": ["css"],
    "Visual Studio": ["visual studio"],
    "SQL": ["sql"],
    "SQL Server": ["sql server", "mssql", "microsoft sql server"],
    "SQLite": ["sqlite"],
    "PostgreSQL": ["postgresql", "postgres"],
    "Entity Framework": ["entity framework", "ef core"],
    "SignalR": ["signalr"],
    "WPF": ["wpf", "windows presentation foundation"],
    "MAUI": ["maui"],
    "Telerik": ["telerik"],
    "Excel": ["excel"],
    "COM / Office add-ins": [
        "com+",
        "com object",
        "com-object",
        "office add-in",
        "office add-ins",
    ],
    "OpenGL": ["opengl"],
    "FPGA": ["fpga"],
    "PyTorch": ["pytorch"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "Git": ["git"],
    "REST APIs": ["rest api", "rest apis", "restful"],
    "CI/CD": ["ci/cd"],
    "AI / ML": ["ai", "machine learning", "ml"],
}


def normalize(text: str) -> str:
    """Normalize curly apostrophes and remove non-ASCII characters."""
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")


def _canon(term: Any) -> str:
    canonical = str(term).strip().lower()
    return TERM_ALIASES.get(canonical, canonical)


def posting_index(posting_text: str) -> tuple[set[str], str]:
    """Prepare posting tokens and normalized text for matching."""
    posting_text = normalize(posting_text)
    lowered = posting_text.lower()
    tokens: set[str] = set()
    for token in TOKEN_RE.findall(lowered):
        tokens.add(_canon(token))
        for part in token.split("/") if "/" in token else [token]:
            if not part:
                continue
            tokens.add(_canon(part))
            if not part.startswith(".") and re.search(
                rf"(?<=\.){re.escape(part)}(?![a-z0-9+#])", lowered
            ):
                tokens.add(_canon(f".{part}"))
    return tokens, lowered


def tag_hits(tags: list[Any] | None, tokens: set[str], text: str) -> int:
    """Count canonical tags represented in a posting."""
    hits = 0
    for raw in tags or []:
        tag = _canon(raw)
        if not tag:
            continue
        if " " in tag:
            pattern = r"(?<![a-z0-9+#])" + re.escape(tag) + r"(?![a-z0-9+#])"
            if re.search(pattern, text):
                hits += 1
        elif tag in tokens:
            hits += 1
    return hits


def match_posting(
    bucket: dict[str, Any], request: MatchRequest, *, debug: bool = False
) -> dict[str, Any]:
    """Select resume content relevant to a posting."""
    tokens, text = posting_index(request.posting_text)
    summary_scores: dict[str, int] = {}
    best_summary: str | None = None
    best_summary_score = -1
    for summary in bucket.get("summaries", []):
        score = tag_hits(summary.get("tags"), tokens, text)
        summary_scores[summary["id"]] = score
        if score > best_summary_score:
            best_summary_score = score
            best_summary = summary["id"]

    entries_by_section: dict[str, list[dict[str, Any]]] = {}
    for entry in bucket.get("entries", []):
        entries_by_section.setdefault(entry["section_id"], []).append(entry)

    entry_scores: dict[str, int] = {}
    bullet_scores: dict[str, int] = {}
    section_scores: dict[str, int] = {}
    ranked_sections: list[tuple[int, int, str, list[str], list[str]]] = []

    for section_index, section in enumerate(bucket.get("sections", [])):
        section_id = section["id"]
        section_tag_hits = tag_hits(section.get("tags"), tokens, text)
        scored_entries: list[
            tuple[int, int, dict[str, Any], list[tuple[int, int, str]]]
        ] = []
        for entry_index, entry in enumerate(entries_by_section.get(section_id, [])):
            entry_hits = tag_hits(entry.get("tags"), tokens, text)
            bullet_results: list[tuple[int, int, str]] = []
            for bullet_index, bullet in enumerate(entry.get("bullets") or []):
                bullet_hits = tag_hits(bullet.get("tags"), tokens, text)
                bullet_scores[bullet["id"]] = bullet_hits
                if bullet_hits:
                    bullet_results.append((bullet_hits, bullet_index, bullet["id"]))
            total = entry_hits + max(
                (score for score, _, _ in bullet_results), default=0
            )
            entry_scores[entry["id"]] = total
            if total:
                scored_entries.append((total, entry_index, entry, bullet_results))

        scored_entries.sort(key=lambda item: (-item[0], item[1]))
        picked = scored_entries[: request.max_entries_per_section]
        if not picked:
            section_scores[section_id] = 0
            continue

        selected_entries: list[str] = []
        selected_bullets: list[str] = []
        best_entry_score = 0
        for entry_total, _, entry, bullets in picked:
            best_entry_score = max(best_entry_score, entry_total)
            selected_entries.append(entry["id"])
            bullet_results = sorted(bullets, key=lambda item: (-item[0], item[1]))
            selected_bullets.extend(
                bullet_id
                for _, _, bullet_id in bullet_results[: request.max_bullets_per_entry]
            )

        section_score = section_tag_hits + best_entry_score
        section_scores[section_id] = section_score
        ranked_sections.append(
            (
                section_score,
                section_index,
                section_id,
                selected_entries,
                selected_bullets,
            )
        )

    ranked_sections.sort(key=lambda item: (-item[0], item[1]))
    result: dict[str, Any] = {
        "summary_id": best_summary,
        "section_ids": [],
        "entry_ids": [],
        "bullet_ids": [],
    }
    for _, _, section_id, entry_ids, bullet_ids in ranked_sections:
        result["section_ids"].append(section_id)
        result["entry_ids"].extend(entry_ids)
        result["bullet_ids"].extend(bullet_ids)

    if debug:
        result["debug"] = {
            "posting_tokens": sorted(tokens),
            "summary_scores": summary_scores,
            "section_scores": section_scores,
            "entry_scores": entry_scores,
            "bullet_scores": bullet_scores,
        }
    return result


def gap_report(bucket: dict[str, Any], request: GapRequest) -> dict[str, Any]:
    """Classify posting terms as supported, tag-only, or missing."""
    posting = _fold(request.posting_text)
    tag_strings, text_strings = collect_bucket_strings(bucket)
    terms: list[tuple[str, list[str]]] = list(GAP_GLOSSARY.items())
    for raw in request.extra_terms:
        term = _fold(raw).strip()
        if term:
            terms.append((raw.strip(), [term]))

    found: list[tuple[int, str]] = []
    supported: set[str] = set()
    tag_only: set[str] = set()
    missing: set[str] = set()
    for label, forms in terms:
        patterns = [_term_pattern(form) for form in forms]
        matches = [match for pattern in patterns if (match := pattern.search(posting))]
        if not matches:
            continue
        found.append((min(match.start() for match in matches), label))
        in_text = any(
            pattern.search(value) for pattern in patterns for value in text_strings
        )
        in_tags = any(
            pattern.search(value) for pattern in patterns for value in tag_strings
        )
        if in_text:
            supported.add(label)
        elif in_tags:
            tag_only.add(label)
        else:
            missing.add(label)

    ordered = [label for _, label in sorted(found)]
    return {
        "posting_terms": ordered,
        "supported": [term for term in ordered if term in supported],
        "tag_only": [term for term in ordered if term in tag_only],
        "missing": [term for term in ordered if term in missing],
    }


def _fold(text: str) -> str:
    return normalize(text).lower()


def _term_pattern(form: str) -> re.Pattern[str]:
    escaped = re.escape(form)
    prefix = r"(?<![a-z0-9+#])|(?<=[a-z0-9])" if form.startswith(".") else r"(?<![a-z0-9+#.])"
    return re.compile(rf"(?:{prefix}){escaped}(?![a-z0-9+#])")


def collect_bucket_strings(
    bucket: dict[str, Any],
) -> tuple[list[str], list[str]]:
    """Split bucket claims from prose that appears in the resume."""
    tag_strings: list[str] = []
    text_strings: list[str] = []
    for summary in bucket.get("summaries") or []:
        tag_strings.extend(str(tag) for tag in summary.get("tags") or [])
        text_strings.append(str(summary.get("text", "")))
    for section in bucket.get("sections") or []:
        tag_strings.extend(str(tag) for tag in section.get("tags") or [])
        text_strings.append(str(section.get("title", "")))
    for entry in bucket.get("entries") or []:
        tag_strings.extend(str(tag) for tag in entry.get("tags") or [])
        tag_strings.extend(str(key) for key in (entry.get("tech") or {}))
        text_strings.extend(str(entry.get(field, "")) for field in ("title", "subtitle", "meta"))
        for bullet in entry.get("bullets") or []:
            tag_strings.extend(str(tag) for tag in bullet.get("tags") or [])
            text_strings.append(str(bullet.get("text", "")))
    return [_fold(value) for value in tag_strings], [_fold(value) for value in text_strings]
