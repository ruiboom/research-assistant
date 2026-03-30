"""
Problem export service.

Exports a problem's full data (description, refined analysis, problem space map,
radar items, and most recent solver output) as Markdown or PowerPoint.
"""

import io
import re
from flask_login import current_user
from models import SolverRun


# ---------------------------------------------------------------------------
# Data gathering
# ---------------------------------------------------------------------------

def gather_export_data(problem):
    """Collect all exportable data for a problem into a plain dict."""
    # Determine best description
    rd = problem.refined_description
    if rd and rd.get("refined_summary"):
        description = rd["refined_summary"]
    else:
        description = problem.description or ""

    # Most recent solver run for current user
    solver_run = (
        SolverRun.query
        .filter_by(problem_id=problem.id, user_id=current_user.id)
        .order_by(SolverRun.created_at.desc())
        .first()
    )

    run_data = None
    if solver_run:
        run_data = {
            "created_at": solver_run.created_at.strftime("%Y-%m-%d %H:%M"),
            "label": solver_run.label,
            "approaches": solver_run.approaches or [],
            "tasks": solver_run.tasks or {},
            "additional_info": solver_run.additional_info,
        }

    radar = []
    for item in problem.radar_items:
        radar.append({
            "name": item.name,
            "category": item.category,
            "status": item.status,
            "relevance": item.relevance,
            "summary": item.summary or "",
        })

    return {
        "title": problem.title,
        "description": description,
        "refined_description": problem.refined_description,
        "problem_space_map": problem.problem_space_map,
        "radar_items": radar,
        "solver_run": run_data,
        "meta": {
            "category": problem.category,
            "impact": problem.impact,
            "urgency": problem.urgency,
            "status": problem.status,
            "tags": problem.tags or [],
            "source_team": problem.source_team or "",
        },
    }


# ---------------------------------------------------------------------------
# Markdown export
# ---------------------------------------------------------------------------

def _md_branches(branches, indent=0):
    """Recursively format problem space map branches as indented Markdown list."""
    lines = []
    for branch in branches:
        lines.append("  " * indent + "- " + (branch.get("label") or ""))
        if branch.get("children"):
            lines.extend(_md_branches(branch["children"], indent + 1))
    return lines


def export_markdown(problem):
    """Export a problem as a Markdown document string."""
    data = gather_export_data(problem)
    meta = data["meta"]
    lines = []

    # Title
    lines.append(f"# {data['title']}")
    lines.append("")
    lines.append(
        f"**Status:** {meta['status']} | "
        f"**Impact:** {meta['impact']} | "
        f"**Urgency:** {meta['urgency']} | "
        f"**Category:** {meta['category']}"
    )
    if meta["tags"]:
        lines.append(f"**Tags:** {', '.join(meta['tags'])}")
    if meta["source_team"]:
        lines.append(f"**Source Team:** {meta['source_team']}")
    lines.append("")

    # Description
    lines.append("## Description")
    lines.append("")
    lines.append(data["description"])
    lines.append("")

    # Refined Analysis
    rd = data["refined_description"]
    if rd:
        lines.append("## Refined Analysis")
        lines.append("")

        if rd.get("sub_challenges"):
            lines.append("### Sub-Challenges")
            lines.append("")
            for sc in rd["sub_challenges"]:
                lines.append(f"- **[{sc.get('priority', 'medium')}] {sc['title']}:** {sc['description']}")
            lines.append("")

        if rd.get("key_questions"):
            lines.append("### Key Questions")
            lines.append("")
            for q in rd["key_questions"]:
                lines.append(f"- {q}")
            lines.append("")

        if rd.get("scope_boundaries"):
            sb = rd["scope_boundaries"]
            lines.append("### Scope")
            lines.append("")
            if sb.get("in_scope"):
                lines.append("**In scope:** " + "; ".join(sb["in_scope"]))
            if sb.get("out_of_scope"):
                lines.append("**Out of scope:** " + "; ".join(sb["out_of_scope"]))
            lines.append("")

    # Problem Space Map
    psm = data["problem_space_map"]
    if psm:
        lines.append("## Problem Space Map")
        lines.append("")
        if psm.get("central_topic"):
            lines.append(f"**Central Topic:** {psm['central_topic']}")
            lines.append("")
        if psm.get("branches"):
            lines.extend(_md_branches(psm["branches"]))
            lines.append("")
        if psm.get("connections"):
            lines.append("**Cross-connections:**")
            lines.append("")
            for conn in psm["connections"]:
                lines.append(f"- {conn.get('from', '')} → {conn.get('to', '')}: {conn.get('relationship', '')}")
            lines.append("")

    # Radar Items
    if data["radar_items"]:
        lines.append("## Radar Items")
        lines.append("")
        lines.append("| Name | Category | Status | Relevance | Summary |")
        lines.append("|------|----------|--------|-----------|---------|")
        for item in data["radar_items"]:
            # Escape pipe characters in cell content
            summary = (item["summary"] or "")[:100].replace("|", "\\|")
            lines.append(
                f"| {item['name']} | {item['category']} | {item['status']} "
                f"| {item['relevance']} | {summary} |"
            )
        lines.append("")

    # Solver Output
    run = data["solver_run"]
    if run and run["approaches"]:
        lines.append("## AI Solver Output")
        lines.append("")
        lines.append(f"*Generated: {run['created_at']}*")
        if run.get("label"):
            lines.append(f"*Label: {run['label']}*")
        if run.get("additional_info"):
            lines.append(f"*Guidance: {run['additional_info']}*")
        lines.append("")

        for i, approach in enumerate(run["approaches"], 1):
            lines.append(f"### Approach {i}: {approach.get('title', '')}")
            lines.append("")
            lines.append(approach.get("summary", ""))
            lines.append("")
            lines.append(f"**Rationale:** {approach.get('rationale', '')}")
            lines.append(
                f"**Effort:** {approach.get('estimated_effort', '')} | "
                f"**Risk:** {approach.get('risk_level', '')}"
            )
            if approach.get("relevant_items"):
                lines.append(f"**Relevant items:** {', '.join(approach['relevant_items'])}")
            lines.append("")

            # Tasks for this approach
            tasks = run["tasks"].get(str(i - 1), [])
            if tasks:
                lines.append("#### Tasks")
                lines.append("")
                for j, task in enumerate(tasks, 1):
                    lines.append(f"{j}. **{task.get('title', '')}** — {task.get('description', '')}")
                    # Subtasks
                    if task.get("subtasks"):
                        for st in task["subtasks"]:
                            lines.append(f"   - **{st.get('title', '')}** — {st.get('description', '')}")
                lines.append("")

    lines.append("---")
    lines.append("*Exported from R&D Manager*")
    lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# PowerPoint export
# ---------------------------------------------------------------------------

def export_pptx(problem):
    """Export a problem as a PowerPoint presentation. Returns BytesIO."""
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.enum.text import PP_ALIGN

    data = gather_export_data(problem)
    meta = data["meta"]
    prs = Presentation()

    # --- Slide 1: Title ---
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.shapes.title.text = data["title"]
    subtitle = slide.placeholders[1]
    subtitle.text = (
        f"Status: {meta['status']}  |  Impact: {meta['impact']}  |  "
        f"Urgency: {meta['urgency']}  |  Category: {meta['category']}"
    )

    # --- Slide 2: Description ---
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Description"
    body = slide.placeholders[1]
    tf = body.text_frame
    tf.text = data["description"]
    for para in tf.paragraphs:
        para.font.size = Pt(14)

    # --- Slide 3: Refined Analysis (if exists) ---
    rd = data["refined_description"]
    if rd and rd.get("sub_challenges"):
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = "Refined Analysis — Sub-Challenges"
        body = slide.placeholders[1]
        tf = body.text_frame
        tf.clear()
        for sc in rd["sub_challenges"]:
            p = tf.add_paragraph()
            p.text = f"[{sc.get('priority', 'medium')}] {sc['title']}"
            p.font.size = Pt(16)
            p.font.bold = True
            p = tf.add_paragraph()
            p.text = sc.get("description", "")
            p.font.size = Pt(12)
            p.level = 1

        # Key questions on a separate slide if they exist
        if rd.get("key_questions"):
            slide = prs.slides.add_slide(prs.slide_layouts[1])
            slide.shapes.title.text = "Key Questions"
            body = slide.placeholders[1]
            tf = body.text_frame
            tf.clear()
            for q in rd["key_questions"]:
                p = tf.add_paragraph()
                p.text = q
                p.font.size = Pt(14)

    # --- Problem Space Map (if exists) ---
    psm = data["problem_space_map"]
    if psm and psm.get("branches"):
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = "Problem Space Map"
        body = slide.placeholders[1]
        tf = body.text_frame
        tf.clear()

        if psm.get("central_topic"):
            p = tf.add_paragraph()
            p.text = f"Central Topic: {psm['central_topic']}"
            p.font.size = Pt(16)
            p.font.bold = True

        def _add_branches(text_frame, branches, level=0):
            for branch in branches:
                p = text_frame.add_paragraph()
                p.text = branch.get("label", "")
                p.font.size = Pt(14 - min(level, 2) * 2)
                p.level = min(level, 4)
                if branch.get("children"):
                    _add_branches(text_frame, branch["children"], level + 1)

        _add_branches(tf, psm["branches"])

    # --- Radar Items (if any) ---
    if data["radar_items"]:
        slide = prs.slides.add_slide(prs.slide_layouts[5])  # Blank layout
        # Title
        from pptx.util import Emu
        txBox = slide.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(9), Inches(0.6))
        tf = txBox.text_frame
        p = tf.paragraphs[0]
        p.text = "Radar Items"
        p.font.size = Pt(28)
        p.font.bold = True

        items = data["radar_items"]
        rows = len(items) + 1
        cols = 4
        table_shape = slide.shapes.add_table(rows, cols, Inches(0.5), Inches(1.2), Inches(9), Inches(0.4 * rows))
        table = table_shape.table

        # Header row
        headers = ["Name", "Category", "Status", "Relevance"]
        for c, header in enumerate(headers):
            cell = table.cell(0, c)
            cell.text = header
            for para in cell.text_frame.paragraphs:
                para.font.size = Pt(12)
                para.font.bold = True

        # Data rows
        for r, item in enumerate(items, 1):
            vals = [item["name"], item["category"], item["status"], item["relevance"]]
            for c, val in enumerate(vals):
                cell = table.cell(r, c)
                cell.text = val
                for para in cell.text_frame.paragraphs:
                    para.font.size = Pt(11)

    # --- Solver Output (if exists) ---
    run = data["solver_run"]
    if run and run["approaches"]:
        for i, approach in enumerate(run["approaches"]):
            slide = prs.slides.add_slide(prs.slide_layouts[1])
            slide.shapes.title.text = f"Approach {i + 1}: {approach.get('title', '')}"
            body = slide.placeholders[1]
            tf = body.text_frame
            tf.clear()

            p = tf.add_paragraph()
            p.text = approach.get("summary", "")
            p.font.size = Pt(14)

            p = tf.add_paragraph()
            p.text = f"Rationale: {approach.get('rationale', '')}"
            p.font.size = Pt(12)
            p.font.italic = True

            p = tf.add_paragraph()
            p.text = (
                f"Effort: {approach.get('estimated_effort', '')}  |  "
                f"Risk: {approach.get('risk_level', '')}"
            )
            p.font.size = Pt(12)

            # Tasks slide
            tasks = run["tasks"].get(str(i), [])
            if tasks:
                slide = prs.slides.add_slide(prs.slide_layouts[1])
                slide.shapes.title.text = f"Tasks — {approach.get('title', '')}"
                body = slide.placeholders[1]
                tf = body.text_frame
                tf.clear()

                for j, task in enumerate(tasks, 1):
                    p = tf.add_paragraph()
                    p.text = f"{j}. {task.get('title', '')}"
                    p.font.size = Pt(14)
                    p.font.bold = True

                    p = tf.add_paragraph()
                    p.text = task.get("description", "")
                    p.font.size = Pt(11)
                    p.level = 1

                    if task.get("subtasks"):
                        for st in task["subtasks"]:
                            p = tf.add_paragraph()
                            p.text = f"• {st.get('title', '')} — {st.get('description', '')}"
                            p.font.size = Pt(10)
                            p.level = 2

    # Write to BytesIO
    buf = io.BytesIO()
    prs.save(buf)
    buf.seek(0)
    return buf
