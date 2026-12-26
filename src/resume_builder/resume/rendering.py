"""LaTeX rendering, PDF compilation, and output naming."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from resume_builder.resume.content import sanitize_slug
from resume_builder.resume.matching import normalize
from resume_builder.resume.models import BuildRequest

LATEX_ESCAPE_MAP = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}
LATEX_ESCAPE_RE = re.compile("|".join(re.escape(key) for key in LATEX_ESCAPE_MAP))


class PdfBuildError(RuntimeError):
    """LuaLaTeX could not produce the requested PDF."""


def tex_escape(text: str | None) -> str:
    """Escape LaTeX-special characters in document text."""
    if not text:
        return ""
    return LATEX_ESCAPE_RE.sub(lambda match: LATEX_ESCAPE_MAP[match.group(0)], str(text))


def default_output_name(profile: dict[str, Any]) -> str:
    """Derive the default artifact name from the profile contact."""
    contact = profile.get("contact")
    name = normalize(str(contact.get("name") or "")).strip() if isinstance(contact, dict) else ""
    parts = name.split()
    if not parts:
        return "resume"
    stem = f"{parts[0]}_resume" if len(parts) == 1 else f"{parts[0][0]}{parts[-1]}_resume"
    return sanitize_slug(stem, "resume")


def ordered_sections(
    sections: list[dict[str, Any]], requested_ids: list[str]
) -> list[dict[str, Any]]:
    """Return requested sections in request order, preserving defaults."""
    by_id = {section["id"]: section for section in sections}
    if not requested_ids:
        return list(sections)
    seen: set[str] = set()
    ordered = []
    for section_id in requested_ids:
        if section_id in by_id and section_id not in seen:
            ordered.append(by_id[section_id])
            seen.add(section_id)
    return ordered


def ordered_bullets(
    bullets: list[dict[str, Any]],
    selected_ids: set[str],
    requested_ids: list[str],
) -> list[dict[str, Any]]:
    """Filter and order entry bullets."""
    filtered = [bullet for bullet in bullets if not selected_ids or bullet["id"] in selected_ids]
    if not requested_ids:
        return filtered
    rank = {bullet_id: index for index, bullet_id in enumerate(requested_ids)}
    fallback = len(requested_ids)
    return [
        bullet
        for _, bullet in sorted(
            enumerate(filtered),
            key=lambda pair: (rank.get(pair[1]["id"], fallback), pair[0]),
        )
    ]


def ordered_entries(
    entries: list[dict[str, Any]],
    selected_ids: set[str],
    requested_ids: list[str],
) -> list[dict[str, Any]]:
    """Filter and order section entries."""
    filtered = [entry for entry in entries if not selected_ids or entry["id"] in selected_ids]
    if not requested_ids:
        return filtered
    rank = {entry_id: index for index, entry_id in enumerate(requested_ids)}
    fallback = len(requested_ids)
    return [
        entry
        for _, entry in sorted(
            enumerate(filtered),
            key=lambda pair: (rank.get(pair[1]["id"], fallback), pair[0]),
        )
    ]


def render_latex(profile: dict[str, Any], bucket: dict[str, Any], request: BuildRequest) -> str:
    """Render a resume selection as a complete LaTeX document."""
    fonts = profile.get("fonts", {})
    main_font = tex_escape(os.getenv("RESUME_MAIN_FONT") or fonts.get("main") or "Avenir Next")
    display_font = tex_escape(os.getenv("RESUME_DISPLAY_FONT") or fonts.get("display") or "Georgia")
    contact = profile.get("contact", {})
    name = tex_escape(contact.get("name", "Resume Candidate"))
    wordmark_prefix = tex_escape(contact.get("wordmark_prefix", "RC"))
    wordmark_accent = tex_escape(contact.get("wordmark_accent", "."))
    tagline = tex_escape(contact.get("tagline", "SOFTWARE / AI / SYSTEMS"))
    location = tex_escape(contact.get("location", ""))
    phone = tex_escape(contact.get("phone", ""))
    email = contact.get("email", "")
    links = contact.get("links", [])

    top_right_parts = [part for part in [location, phone] if part]
    if email:
        top_right_parts.append(rf"\href{{mailto:{email}}}{{\color{{jkTeal}}{tex_escape(email)}}}")
    top_right_line = r" \ \textbar\ ".join(top_right_parts)
    link_parts = [
        rf"\href{{{link['url']}}}{{{tex_escape(link['label'])}}}"
        for link in links
        if link.get("url") and link.get("label")
    ]
    bottom_right_line = r" \ \textbar\ ".join(link_parts)

    summaries = {summary["id"]: summary for summary in bucket.get("summaries", [])}
    summary = summaries.get(request.summary_id or "")
    if not summary and bucket.get("summaries"):
        summary = bucket["summaries"][0]
    summary_tex = ""
    if summary:
        summary_tex = (
            "\\vspace{7pt}\n"
            "{\\fontsize{9.6pt}{13.5pt}\\selectfont\\color{jkMuted}%\n"
            f"{tex_escape(summary.get('text', ''))}%\n"
            "}\n"
        )

    selected_entries = set(request.entry_ids)
    selected_bullets = set(request.bullet_ids)
    entries_by_section: dict[str, list[dict[str, Any]]] = {}
    for entry in bucket.get("entries", []):
        entries_by_section.setdefault(entry["section_id"], []).append(entry)

    body_blocks: list[str] = []
    for section in ordered_sections(bucket.get("sections", []), request.section_ids):
        entries = ordered_entries(
            entries_by_section.get(section["id"], []),
            selected_entries,
            request.entry_ids,
        )
        if not entries:
            continue
        body_blocks.append(f"\\section{{{tex_escape(section['title'])}}}\n")
        for entry in entries:
            body_blocks.append(
                f"\\entry{{{tex_escape(entry.get('title', ''))}}}"
                f"{{{tex_escape(entry.get('subtitle', ''))}}}"
                f"{{{tex_escape(entry.get('meta', ''))}}}\n"
            )
            bullets = ordered_bullets(
                entry.get("bullets", []), selected_bullets, request.bullet_ids
            )
            tech_map: dict[str, str] = entry.get("tech") or {}
            if bullets:
                used_keys: set[str] = set()
                body_blocks.append("\\begin{itemize}\n")
                for bullet in bullets:
                    body_blocks.append(f"  \\item {tex_escape(bullet.get('text', ''))}\n")
                    used_keys.update(bullet.get("tech") or [])
                body_blocks.append("\\end{itemize}\n")
                ordered_keys = [
                    key
                    for key in list(tech_map) + [key for key in used_keys if key not in tech_map]
                    if key in used_keys
                ]
                labels = [tech_map.get(key, key) for key in ordered_keys]
                if labels:
                    pills = " ".join(f"\\tech{{{tex_escape(label)}}}" for label in labels)
                    body_blocks.append(f"{{\\vspace{{2pt}}\\hspace{{1.15em}}{pills}\\par}}\n")

    page_color = r"\pagecolor{jkPaper}" if request.paper_tint else r"% \pagecolor{jkPaper}"
    return rf"""\documentclass[10pt,letterpaper]{{article}}

\usepackage[margin=0.62in,top=0.55in,bottom=0.55in]{{geometry}}
\usepackage{{fontspec}}
\usepackage{{xcolor}}
\usepackage{{titlesec}}
\usepackage{{enumitem}}
\usepackage{{hyperref}}
\usepackage{{tabularx}}

\definecolor{{jkInk}}{{HTML}}{{18211F}}
\definecolor{{jkMuted}}{{HTML}}{{60706B}}
\definecolor{{jkPaper}}{{HTML}}{{F4F1E9}}
\definecolor{{jkSurface}}{{HTML}}{{FBFAF6}}
\definecolor{{jkLine}}{{HTML}}{{D7DDD5}}
\definecolor{{jkAccent}}{{HTML}}{{AD381F}}
\definecolor{{jkTeal}}{{HTML}}{{1B3E3A}}

{page_color}
\color{{jkInk}}

\setmainfont{{{main_font}}}[
  AutoFakeBold = 2.0,
  AutoFakeSlant = 0.2
]
\newfontfamily\displayfont{{{display_font}}}

\setlength{{\parindent}}{{0pt}}
\setlength{{\parskip}}{{0pt}}
\pagestyle{{empty}}

\hypersetup{{
  colorlinks=true,
  urlcolor=jkTeal,
  linkcolor=jkTeal,
  pdfauthor={{{name}}},
  pdftitle={{{name} — Resume}}
}}

\titleformat{{\section}}
  {{\displayfont\bfseries\fontsize{{8.5pt}}{{10pt}}\selectfont\color{{jkAccent}}}}
  {{}}
  {{0em}}
  {{\MakeUppercase}}
  [\vspace{{3pt}}{{\color{{jkLine}}\hrule height 0.6pt}}\vspace{{2pt}}]

\titlespacing*{{\section}}{{0pt}}{{11pt}}{{6pt}}

\setlist[itemize]{{
  leftmargin=1.15em,
  itemsep=2.5pt,
  topsep=2pt,
  parsep=0pt,
  partopsep=0pt
}}
\renewcommand{{\labelitemi}}{{\textcolor{{jkAccent}}{{\rule[0.32ex]{{0.38em}}{{0.38em}}}}}}

\newcommand{{\entry}}[3]{{%
  \vspace{{5pt}}%
  {{\displayfont\fontsize{{11.5pt}}{{13pt}}\selectfont\color{{jkInk}}#1}}%
  \ifx\relax#2\relax\else\ \ \textcolor{{jkTeal}}{{\fontsize{{8pt}}{{9.5pt}}\selectfont\bfseries #2}}\fi%
  \hfill{{\fontsize{{8.5pt}}{{10pt}}\selectfont\color{{jkMuted}}#3}}\par%
  \vspace{{1.5pt}}%
}}

\newcommand{{\tech}}[1]{{%
  \fboxsep=1.6pt\fboxrule=0.5pt%
  {{\color{{jkTeal}}\fcolorbox{{jkLine}}{{jkSurface}}{{\fontsize{{7.2pt}}{{8pt}}\selectfont #1}}}}%
}}

\begin{{document}}

\begin{{tabularx}}{{\textwidth}}{{@{{}}X r@{{}}}}
  {{\displayfont\bfseries\fontsize{{22pt}}{{24pt}}\selectfont\color{{jkInk}}{wordmark_prefix}\textcolor{{jkAccent}}{{{wordmark_accent}}}}}\ \
  {{\displayfont\fontsize{{18pt}}{{22pt}}\selectfont\color{{jkInk}}{name}}} &
  \fontsize{{8.5pt}}{{11.5pt}}\selectfont\color{{jkMuted}}{top_right_line} \\
  \fontsize{{8pt}}{{10pt}}\selectfont\color{{jkAccent}}\bfseries {tagline} &
  \fontsize{{8.5pt}}{{11.5pt}}\selectfont\color{{jkTeal}}{bottom_right_line}
\end{{tabularx}}
\vspace{{4pt}}
{{\color{{jkLine}}\hrule height 0.8pt}}

{summary_tex}
{"".join(body_blocks)}
\end{{document}}
"""


def resolve_lualatex() -> str:
    """Locate LuaLaTeX in the current environment or standard macOS TeX location."""
    configured = os.getenv("RESUME_LUALATEX")
    if configured:
        executable = shutil.which(configured)
        if executable:
            return executable
        raise PdfBuildError(
            f"RESUME_LUALATEX is set to {configured!r}, but that executable was not found"
        )

    executable = shutil.which("lualatex")
    if executable:
        return executable

    if sys.platform == "darwin":
        executable = shutil.which("/Library/TeX/texbin/lualatex")
        if executable:
            return executable

    raise PdfBuildError(
        "LuaLaTeX is not installed or could not be found. Install a TeX distribution "
        "or set RESUME_LUALATEX to the lualatex executable."
    )


def compile_pdf(tex_path: Path, build_dir: Path, timeout: float = 30) -> tuple[Path, int]:
    """Compile one TeX source with LuaLaTeX and return its PDF and page count."""
    executable = resolve_lualatex()
    try:
        process = subprocess.run(
            [
                executable,
                "-interaction=nonstopmode",
                "-halt-on-error",
                f"-output-directory={build_dir}",
                str(tex_path),
            ],
            capture_output=True,
            check=False,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise PdfBuildError("LuaLaTeX is not installed or is not on PATH") from exc
    except subprocess.TimeoutExpired as exc:
        raise PdfBuildError(f"LuaLaTeX timed out after {timeout:g} seconds") from exc

    pdf_path = build_dir / f"{tex_path.stem}.pdf"
    if process.returncode != 0 or not pdf_path.exists():
        tail = "\n".join(process.stdout.splitlines()[-35:])
        raise PdfBuildError(f"LuaLaTeX failed:\n{tail}")
    return pdf_path, len(PdfReader(str(pdf_path)).pages)
