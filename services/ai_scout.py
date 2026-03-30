"""
AI Scout service.

Uses the Anthropic SDK with web search to discover recent developments
in AI models, libraries, techniques, patterns, and approaches.
Results are stored as ScoutReport + ScoutFinding records.
"""

import json
import anthropic
from datetime import datetime, date
from flask import current_app
from models import db, ScoutReport, ScoutFinding, RadarItem


SCOUT_SYSTEM_PROMPT = (
    "You are an expert research scout. Your job is to search the web "
    "for the most important recent developments related to a given topic "
    "— new approaches, tools, techniques, research, products, trends, "
    "and noteworthy publications — and present your findings as structured "
    "data.\n\n"
    "Focus on developments that are practical and actionable. Prioritise "
    "announcements, releases, papers, and articles from reputable sources.\n\n"
    "After researching, respond with ONLY a valid JSON object (no markdown "
    "fences, no extra text) matching the requested schema."
)


def _get_client():
    """Create an Anthropic client using the configured API key."""
    api_key = current_app.config.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise ValueError(
            "ANTHROPIC_API_KEY is not configured. "
            "Set the ANTHROPIC_API_KEY environment variable."
        )
    return anthropic.Anthropic(api_key=api_key)


def _get_model():
    return current_app.config.get("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")


def get_last_scout_date():
    """Return the created_at of the most recent successful scout report, or None."""
    report = (
        ScoutReport.query
        .filter_by(status="complete")
        .order_by(ScoutReport.created_at.desc())
        .first()
    )
    return report.created_at if report else None


RANGE_LABELS = {
    "week": "in the past week",
    "fortnight": "in the past two weeks",
    "month": "in the past month",
    "quarter": "in the past three months",
    "year": "in the past year",
}


def build_scout_prompt(search_topic=None, time_range="month", existing_radar_names=None):
    """Build the user prompt for the scout run."""
    topic = search_topic or "recent noteworthy developments relevant to the research topic"

    time_window = RANGE_LABELS.get(time_range, "in the past month")

    existing = ""
    if existing_radar_names:
        names = ", ".join(existing_radar_names[:30])
        existing = (
            f"\n\nThe team is already tracking these items — "
            f"focus on NEW developments not in this list: {names}"
        )

    return f"""Search the web for {topic} {time_window}.{existing}

Find 6-10 noteworthy developments. For each one, determine an appropriate
category, its relevance, and estimated maturity level.

Respond with this exact JSON structure:
{{
  "title": "A short descriptive title for this scout report",
  "summary": "2-3 sentence executive summary of the key themes and findings",
  "findings": [
    {{
      "title": "Name of the item, development, or finding",
      "category": "A short category label appropriate to the domain",
      "description": "2-3 sentences: what it is, why it matters, and how it could be useful",
      "source_url": "URL of the primary source (announcement, paper, article, etc.)",
      "source_title": "Title of the source page",
      "relevance": "high|medium|low",
      "maturity_estimate": "emerging|maturing|established",
      "tags": ["tag1", "tag2", "tag3"]
    }}
  ]
}}"""


def run_scout(search_topic=None, time_range="month"):
    """
    Run an AI scout: search the web for recent AI developments and
    store results as a ScoutReport with ScoutFinding children.

    Returns the completed ScoutReport instance.
    """
    client = _get_client()
    existing_names = [item.name for item in RadarItem.query.all()]

    prompt = build_scout_prompt(search_topic, time_range, existing_names)

    # Create a placeholder report
    report = ScoutReport(
        title="Scouting…",
        summary="",
        search_query=search_topic or "general AI developments",
        status="running",
    )
    db.session.add(report)
    db.session.commit()

    try:
        response = client.messages.create(
            model=_get_model(),
            max_tokens=4096,
            system=SCOUT_SYSTEM_PROMPT,
            tools=[{"type": "web_search_20250305", "name": "web_search"}],
            messages=[{"role": "user", "content": prompt}],
        )

        # Extract the final text block from the response.
        # When web search is used the response contains multiple content blocks.
        raw_text = ""
        for block in response.content:
            if block.type == "text":
                raw_text = block.text

        if not raw_text:
            raise ValueError("No text response received from the model.")

        report.raw_response = raw_text
        parsed = _parse_json_response(raw_text)

        # Populate the report
        report.title = parsed.get("title", "Scout Report")
        report.summary = parsed.get("summary", "No summary provided.")
        report.status = "complete"

        for f in parsed.get("findings", []):
            finding = ScoutFinding(
                report_id=report.id,
                title=f.get("title", "Untitled"),
                category=f.get("category", "tool"),
                description=f.get("description", ""),
                source_url=f.get("source_url"),
                source_title=f.get("source_title"),
                relevance=f.get("relevance", "medium"),
                maturity_estimate=f.get("maturity_estimate", "emerging"),
                tags=f.get("tags", []),
            )
            db.session.add(finding)

        db.session.commit()
        return report

    except Exception:
        report.status = "failed"
        db.session.commit()
        raise


def format_scout_context(limit=3):
    """
    Format recent scout reports as markdown context for inclusion
    in the Problem Solver prompt.

    Returns a string section, or empty string if no reports exist.
    """
    reports = (
        ScoutReport.query
        .filter_by(status="complete")
        .order_by(ScoutReport.created_at.desc())
        .limit(limit)
        .all()
    )

    if not reports:
        return ""

    lines = ["\n## Recent Scout Intelligence\n"]
    for report in reports:
        date_str = report.created_at.strftime("%Y-%m-%d")
        lines.append(f"### {report.title} ({date_str})")
        for f in report.findings:
            desc = f.description[:200] if len(f.description) > 200 else f.description
            lines.append(
                f"- {f.title} [{f.category}, relevance: {f.relevance}]: {desc}"
            )
        lines.append("")

    return "\n".join(lines)


def format_scout_context_for_reports(report_ids):
    """
    Format specific scout reports (by ID list) as markdown context
    for the Problem Solver prompt.
    """
    if not report_ids:
        return ""

    reports = (
        ScoutReport.query
        .filter(ScoutReport.id.in_(report_ids), ScoutReport.status == "complete")
        .order_by(ScoutReport.created_at.desc())
        .all()
    )

    if not reports:
        return ""

    lines = ["\n## Selected Scout Intelligence\n"]
    for report in reports:
        date_str = report.created_at.strftime("%Y-%m-%d")
        lines.append(f"### {report.title} ({date_str})")
        for f in report.findings:
            desc = f.description[:200] if len(f.description) > 200 else f.description
            lines.append(
                f"- {f.title} [{f.category}, relevance: {f.relevance}]: {desc}"
            )
        lines.append("")

    return "\n".join(lines)


def _parse_json_response(text):
    """Parse JSON from the model response, handling markdown code fences."""
    text = text.strip()
    if text.startswith("```"):
        first_newline = text.index("\n")
        text = text[first_newline + 1:]
        if text.endswith("```"):
            text = text[:-3].strip()
    return json.loads(text)
