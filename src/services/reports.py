"""JSON, HTML and PDF reports for a test run."""

from __future__ import annotations

import html
import json
import time
from collections.abc import Sequence
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ..core.config import APP_NAME, APP_VERSION
from ..core.models import CoverageSummary, LintIssue, TestRun

AMBER = colors.HexColor("#B45309")
INK = colors.HexColor("#18181B")
MUTED = colors.HexColor("#52525B")
RULE = colors.HexColor("#D4D4D8")
GREEN = colors.HexColor("#047857")
RED = colors.HexColor("#B91C1C")


class ReportError(RuntimeError):
    """Raised when a report cannot be produced."""


def _timestamp() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def report_payload(run: TestRun, coverage: CoverageSummary | None = None, lint: Sequence[LintIssue] = ()) -> dict:
    payload = run.to_dict()
    payload["generated_at"] = _timestamp()
    payload["application"] = f"{APP_NAME} {APP_VERSION}"
    payload["coverage"] = (
        {
            "percent": round(coverage.percent, 2),
            "statements": coverage.total_statements,
            "covered": coverage.covered_statements,
            "files": [
                {
                    "path": item.path,
                    "percent": round(item.percent, 2),
                    "statements": item.statements,
                    "missing": item.missing,
                }
                for item in coverage.files
            ],
        }
        if coverage
        else None
    )
    payload["lint"] = [
        {"code": issue.code, "file": issue.file, "line": issue.line, "message": issue.message} for issue in lint
    ]
    return payload


def export_json(
    run: TestRun,
    path: Path | str,
    coverage: CoverageSummary | None = None,
    lint: Sequence[LintIssue] = (),
) -> Path:
    if not run.results:
        raise ReportError("There are no test results to report yet.")
    target = Path(path).with_suffix(".json") if not Path(path).suffix else Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report_payload(run, coverage, lint), indent=2, default=str), encoding="utf-8")
    return target


def export_html(
    run: TestRun,
    path: Path | str,
    coverage: CoverageSummary | None = None,
    lint: Sequence[LintIssue] = (),
) -> Path:
    if not run.results:
        raise ReportError("There are no test results to report yet.")
    target = Path(path).with_suffix(".html") if not Path(path).suffix else Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    rows = []
    for result in run.results[:600]:
        rows.append(
            "<tr class='{status}'><td class='status'>{status}</td><td class='mono'>{name}</td>"
            "<td class='mono'>{file}</td><td class='num'>{duration:.1f} ms</td><td>{message}</td></tr>".format(
                status=html.escape(result.status),
                name=html.escape(result.nodeid.split("::", 1)[-1] if "::" in result.nodeid else result.name),
                file=html.escape(result.file),
                duration=result.duration_ms,
                message=html.escape(result.message[:300]),
            )
        )
    failures = []
    for result in run.failures():
        failures.append(
            "<section class='failure'><h3>{name}</h3><p class='mono muted'>{nodeid}</p>"
            "<pre>{details}</pre></section>".format(
                name=html.escape(result.name),
                nodeid=html.escape(result.nodeid),
                details=html.escape(result.details or result.message or "(no traceback captured)")[:12000],
            )
        )
    coverage_rows = ""
    if coverage:
        coverage_rows = "".join(
            f"<tr><td class='mono'>{html.escape(item.path)}</td><td class='num'>{item.percent:.1f}%</td>"
            f"<td class='num'>{item.statements}</td><td class='num'>{item.missing}</td></tr>"
            for item in coverage.files[:300]
        )
    lint_rows = "".join(
        f"<tr><td class='mono'>{html.escape(issue.code)}</td>"
        f"<td class='mono'>{html.escape(issue.location)}</td><td>{html.escape(issue.message)}</td></tr>"
        for issue in lint[:300]
    )

    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>{APP_NAME} report — {html.escape(run.project_name)}</title>
<style>
:root {{ color-scheme: dark; }}
body {{ margin: 0; padding: 40px; background: #18181B; color: #F4F4F5;
       font-family: ui-sans-serif, system-ui, 'Space Grotesk', sans-serif; }}
h1 {{ font-size: 26px; margin: 0 0 4px; letter-spacing: -.4px; }}
h2 {{ font-size: 17px; margin: 34px 0 10px; color: #FBBF24; font-weight: 600; }}
h3 {{ font-size: 14px; margin: 18px 0 4px; }}
.muted {{ color: #A1A1AA; }}
.mono {{ font-family: ui-monospace, 'JetBrains Mono', monospace; font-size: 12px; }}
.cards {{ display: flex; gap: 12px; flex-wrap: wrap; margin: 18px 0 8px; }}
.card {{ background: #212124; border: 1px solid #3F3F46; border-radius: 8px; padding: 14px 18px; min-width: 130px; }}
.card .value {{ font-size: 24px; font-weight: 600; font-family: ui-monospace, monospace; }}
.card .label {{ color: #A1A1AA; text-transform: uppercase; font-size: 10px; letter-spacing: .12em; margin-top: 2px; }}
table {{ width: 100%; border-collapse: collapse; margin-top: 8px; }}
th {{ text-align: left; font-size: 10px; text-transform: uppercase; letter-spacing: .1em;
      color: #A1A1AA; border-bottom: 1px solid #3F3F46; padding: 8px 6px; }}
td {{ padding: 7px 6px; border-bottom: 1px solid #27272A; font-size: 12px; vertical-align: top; }}
td.num {{ text-align: right; font-family: ui-monospace, monospace; }}
tr.failed .status, tr.error .status {{ color: #F87171; }}
tr.passed .status {{ color: #34D399; }}
tr.skipped .status {{ color: #A1A1AA; }}
.failure {{ background: #212124; border: 1px solid #7F1D1D; border-left: 3px solid #F87171;
            border-radius: 6px; padding: 12px 16px; margin: 12px 0; }}
.failure pre {{ overflow-x: auto; background: #18181B; padding: 12px; border-radius: 4px;
                font-size: 11px; line-height: 1.45; color: #E4E4E7; }}
footer {{ margin-top: 36px; color: #71717A; font-size: 11px; }}
</style></head><body>
<h1>{APP_NAME} test report</h1>
<p class="muted">{html.escape(run.project_name)} · {html.escape(run.project)}<br>
Generated {_timestamp()} · {APP_NAME} {APP_VERSION} · {run.duration_ms / 1000:.2f} s · exit code {run.exit_code}</p>
<div class="cards">
  <div class="card"><div class="value">{run.total}</div><div class="label">Tests</div></div>
  <div class="card"><div class="value" style="color:#34D399">{run.passed}</div><div class="label">Passed</div></div>
  <div class="card"><div class="value" style="color:#F87171">{run.failed + run.errors}</div><div class="label">Failed</div></div>
  <div class="card"><div class="value">{run.skipped}</div><div class="label">Skipped</div></div>
  <div class="card"><div class="value">{run.pass_rate:.1f}%</div><div class="label">Pass rate</div></div>
  <div class="card"><div class="value">{f"{coverage.percent:.1f}%" if coverage else "—"}</div><div class="label">Coverage</div></div>
</div>
<h2>Failures</h2>
{''.join(failures) or "<p class='muted'>No failures recorded.</p>"}
<h2>All tests</h2>
<table><thead><tr><th>Status</th><th>Test</th><th>File</th><th>Duration</th><th>Message</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
{f"<h2>Coverage</h2><table><thead><tr><th>File</th><th>Covered</th><th>Statements</th><th>Missing</th></tr></thead><tbody>{coverage_rows}</tbody></table>" if coverage else ""}
{f"<h2>Lint ({len(lint)} issue(s))</h2><table><thead><tr><th>Code</th><th>Location</th><th>Message</th></tr></thead><tbody>{lint_rows}</tbody></table>" if lint else ""}
<footer>Produced by {APP_NAME} {APP_VERSION} — local test automation and quality intelligence.</footer>
</body></html>
"""
    target.write_text(document, encoding="utf-8")
    return target


def export_pdf(
    run: TestRun,
    path: Path | str,
    coverage: CoverageSummary | None = None,
    lint: Sequence[LintIssue] = (),
) -> Path:
    if not run.results:
        raise ReportError("There are no test results to report yet.")
    target = Path(path)
    if target.suffix.lower() != ".pdf":
        target = target.with_suffix(".pdf")
    target.parent.mkdir(parents=True, exist_ok=True)

    styles = getSampleStyleSheet()
    title = ParagraphStyle("forge-title", parent=styles["Title"], fontSize=20, textColor=INK, alignment=0)
    meta = ParagraphStyle("forge-meta", parent=styles["Normal"], fontSize=8.5, textColor=MUTED, leading=12)
    heading = ParagraphStyle("forge-h", parent=styles["Heading2"], fontSize=12, textColor=INK, spaceBefore=10)
    code_style = ParagraphStyle(
        "forge-code",
        parent=styles["Code"],
        fontSize=7.2,
        leading=9.4,
        textColor=INK,
        backColor=colors.HexColor("#F4F4F5"),
        borderPadding=6,
    )

    doc = SimpleDocTemplate(
        str(target),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"{APP_NAME} test report — {run.project_name}",
        author=APP_NAME,
    )
    story: list = [
        Paragraph(f"{APP_NAME} — Test execution report", title),
        Paragraph(
            f"{html.escape(run.project_name)} &nbsp;|&nbsp; {html.escape(run.project)}<br/>"
            f"Generated {_timestamp()} &nbsp;|&nbsp; {run.duration_ms / 1000:.2f} s &nbsp;|&nbsp; "
            f"exit code {run.exit_code} &nbsp;|&nbsp; {APP_NAME} {APP_VERSION}",
            meta,
        ),
        Spacer(1, 8),
    ]
    summary_rows = [
        ["Tests", str(run.total)],
        ["Passed", str(run.passed)],
        ["Failed / errors", str(run.failed + run.errors)],
        ["Skipped", str(run.skipped)],
        ["Pass rate", f"{run.pass_rate:.1f}%"],
        ["Coverage", f"{coverage.percent:.1f}%" if coverage else "not collected"],
        ["Lint issues", str(len(lint))],
    ]
    summary = Table(summary_rows, colWidths=[42 * mm, 42 * mm])
    summary.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (0, -1), MUTED),
                ("LINEBELOW", (0, 0), (-1, -1), 0.3, RULE),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(summary)

    story.append(Paragraph("Failures", heading))
    if run.failures():
        data = [["Test", "Message"]]
        for result in run.failures()[:15]:
            data.append([Paragraph(html.escape(result.nodeid[-70:]), meta), Paragraph(html.escape(result.message[:220]), meta)])
        table = Table(data, colWidths=[62 * mm, 106 * mm], repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), AMBER),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("GRID", (0, 0), (-1, -1), 0.3, RULE),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(table)
        first = run.failures()[0]
        story.append(Paragraph(f"Traceback — {html.escape(first.name)}", heading))
        text = html.escape((first.details or first.message or "no traceback captured")[:3500]).replace("\n", "<br/>")
        story.append(Paragraph(text, code_style))
    else:
        story.append(Paragraph("No failures recorded.", meta))

    story.append(Paragraph("Slowest tests", heading))
    slow_rows = [["Test", "Duration"]] + [
        [Paragraph(html.escape(result.nodeid[-80:]), meta), f"{result.duration_ms:.1f} ms"] for result in run.slowest[:10]
    ]
    slow = Table(slow_rows, colWidths=[140 * mm, 28 * mm], repeatRows=1)
    slow.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#27272A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("GRID", (0, 0), (-1, -1), 0.3, RULE),
            ]
        )
    )
    story.append(slow)
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return target


def _footer(canv, doc) -> None:
    canv.saveState()
    canv.setStrokeColor(RULE)
    canv.line(16 * mm, 10 * mm, doc.pagesize[0] - 16 * mm, 10 * mm)
    canv.setFont("Helvetica", 7)
    canv.setFillColor(MUTED)
    canv.drawString(16 * mm, 6.5 * mm, f"{APP_NAME} {APP_VERSION} — test automation & quality intelligence")
    canv.drawRightString(doc.pagesize[0] - 16 * mm, 6.5 * mm, f"page {doc.page}")
    canv.restoreState()
