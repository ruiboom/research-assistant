"""
AI Problem Solver service.

Uses the Anthropic SDK to analyze R&D problems and generate
potential approaches, task breakdowns, and exportable prompts.
"""

import json
import anthropic
from flask import current_app


SYSTEM_PROMPT = (
    "You are a senior research strategist. You help teams solve complex "
    "problems by proposing concrete, actionable approaches that leverage "
    "tracked items, ongoing investigations, and prototype work where "
    "relevant.\n\n"
    "You always respond in valid JSON matching the requested schema. "
    "Do not include any text outside the JSON object."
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


def build_context(problem, radar_items, investigations, prototypes, scout_context="", additional_info="", refined_description=None, problem_space_map=None):
    """Build the context string from all entities."""
    lines = []

    # Problem
    lines.append("## Problem to Solve\n")
    lines.append(f"Title: {problem.title}")
    lines.append(f"Description: {problem.description}")
    lines.append(f"Category: {problem.category}")
    lines.append(f"Impact: {problem.impact}")
    lines.append(f"Urgency: {problem.urgency}")
    if problem.source_team:
        lines.append(f"Source Team: {problem.source_team}")
    if problem.tags:
        lines.append(f"Tags: {', '.join(problem.tags)}")
    lines.append("")

    # Radar
    lines.append("## Tracked Items (things the team is monitoring)\n")
    if radar_items:
        for item in radar_items:
            lines.append(
                f"- {item.name} [{item.category}, {item.maturity}, "
                f"relevance: {item.relevance}, status: {item.status}]: "
                f"{item.summary}"
            )
    else:
        lines.append("(No tracked items yet)")
    lines.append("")

    # Investigations
    lines.append("## Ongoing Investigations\n")
    if investigations:
        for inv in investigations:
            findings = inv.findings or "None yet"
            lines.append(
                f"- {inv.title} [status: {inv.status}, owner: {inv.owner}]: "
                f"Hypothesis: {inv.hypothesis}. Approach: {inv.approach}. "
                f"Findings: {findings}."
            )
    else:
        lines.append("(No investigations yet)")
    lines.append("")

    # Prototypes
    lines.append("## Existing Prototypes\n")
    if prototypes:
        for proto in prototypes:
            tech = ", ".join(proto.tech_stack) if proto.tech_stack else "N/A"
            lines.append(
                f"- {proto.name} [stage: {proto.stage}, team: {proto.target_team}]: "
                f"{proto.description}. Tech: {tech}."
            )
    else:
        lines.append("(No prototypes yet)")

    # Append refined problem analysis if available
    if refined_description:
        lines.append("")
        lines.append("## Refined Problem Analysis\n")
        if refined_description.get("refined_summary"):
            lines.append(f"Refined Summary: {refined_description['refined_summary']}")
            lines.append("")
        if refined_description.get("sub_challenges"):
            lines.append("Sub-challenges:")
            for sc in refined_description["sub_challenges"]:
                lines.append(f"- [{sc.get('priority', 'medium')}] {sc['title']}: {sc['description']}")
            lines.append("")
        if refined_description.get("key_questions"):
            lines.append("Key Questions:")
            for q in refined_description["key_questions"]:
                lines.append(f"- {q}")
            lines.append("")
        if refined_description.get("scope_boundaries"):
            sb = refined_description["scope_boundaries"]
            if sb.get("in_scope"):
                lines.append("In Scope: " + "; ".join(sb["in_scope"]))
            if sb.get("out_of_scope"):
                lines.append("Out of Scope: " + "; ".join(sb["out_of_scope"]))

    # Append problem space map if available
    if problem_space_map:
        lines.append("")
        lines.append("## Problem Space Map\n")
        if problem_space_map.get("central_topic"):
            lines.append(f"Central Topic: {problem_space_map['central_topic']}")
            lines.append("")

        def _format_branch(branch, indent=0):
            prefix = "  " * indent + "- "
            result = [prefix + branch.get("label", "")]
            for child in branch.get("children", []):
                result.extend(_format_branch(child, indent + 1))
            return result

        if problem_space_map.get("branches"):
            for branch in problem_space_map["branches"]:
                lines.extend(_format_branch(branch))
            lines.append("")
        if problem_space_map.get("connections"):
            lines.append("Cross-connections:")
            for conn in problem_space_map["connections"]:
                lines.append(f"- {conn.get('from', '')} → {conn.get('to', '')}: {conn.get('relationship', '')}")

    # Append scout intelligence if available
    if scout_context:
        lines.append("")
        lines.append(scout_context)

    # Append additional guidance if provided
    if additional_info:
        lines.append("")
        lines.append("## Additional Guidance\n")
        lines.append(additional_info)

    return "\n".join(lines)


def generate_approaches(problem, radar_items, investigations, prototypes, scout_context="", additional_info="", refined_description=None, problem_space_map=None):
    """Call the Anthropic API to generate 3-4 approaches for a problem."""
    client = _get_client()
    context = build_context(problem, radar_items, investigations, prototypes, scout_context, additional_info, refined_description, problem_space_map)

    user_prompt = f"""{context}

## Task

Analyze this problem and propose 3-4 distinct approaches to solving it.
For each approach, consider whether any radar items, investigations, or
prototypes are relevant and could be leveraged.

Respond in JSON:
{{
  "approaches": [
    {{
      "title": "short title",
      "summary": "2-3 sentence summary of the approach",
      "rationale": "why this approach fits this problem",
      "relevant_items": ["names of relevant radar/investigation/prototype items"],
      "estimated_effort": "hours|days|weeks",
      "risk_level": "low|medium|high"
    }}
  ]
}}"""

    response = client.messages.create(
        model=_get_model(),
        max_tokens=2048,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )

    return _parse_json_response(response.content[0].text)


def generate_tasks(problem, approach):
    """Call the Anthropic API to break an approach into tasks."""
    client = _get_client()

    user_prompt = f"""## Original Problem

Title: {problem.title}
Description: {problem.description}
Category: {problem.category}

## Chosen Approach

Title: {approach['title']}
Summary: {approach['summary']}
Rationale: {approach['rationale']}

## Task

Break this approach into 5-8 concrete implementation tasks, ordered
sequentially. For each task, write a detailed prompt that could be given
to a developer (human or AI) to execute that task independently.

Respond in JSON:
{{
  "tasks": [
    {{
      "title": "short task title",
      "description": "what needs to be done and why",
      "prompt": "A complete, self-contained prompt that a developer could follow to implement this task. Include context, expected inputs/outputs, and acceptance criteria."
    }}
  ]
}}"""

    response = client.messages.create(
        model=_get_model(),
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )

    return _parse_json_response(response.content[0].text)


def generate_subtasks(problem, approach, task):
    """Call the Anthropic API to break a single task into detailed sub-tasks."""
    client = _get_client()

    user_prompt = f"""## Original Problem

Title: {problem.title}
Description: {problem.description}
Category: {problem.category}

## Chosen Approach

Title: {approach['title']}
Summary: {approach['summary']}

## Task to Break Down

Title: {task['title']}
Description: {task['description']}
Prompt: {task.get('prompt', '')}

## Instructions

Break this single implementation task into 3-6 detailed, step-by-step
sub-tasks. Each sub-task should be small enough to complete in one
focused session. Write a clear prompt for each sub-task.

Respond in JSON:
{{
  "subtasks": [
    {{
      "title": "short sub-task title",
      "description": "what needs to be done and why",
      "prompt": "A complete, self-contained prompt for implementing this sub-task."
    }}
  ]
}}"""

    response = client.messages.create(
        model=_get_model(),
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )

    return _parse_json_response(response.content[0].text)


def format_export(problem, approach, tasks):
    """Format tasks as a plain-text series of numbered prompts."""
    lines = []
    lines.append(f"Problem: {problem.title}")
    lines.append(f"Approach: {approach['title']}")
    lines.append(f"Generated by AI Problem Solver")
    lines.append("=" * 60)
    lines.append("")

    for i, task in enumerate(tasks, 1):
        lines.append(f"--- Task {i}: {task['title']} ---")
        lines.append("")
        lines.append(task["prompt"])
        lines.append("")
        lines.append("")

    return "\n".join(lines)


def _parse_json_response(text):
    """Parse JSON from the model response, handling markdown code fences."""
    text = text.strip()
    if text.startswith("```"):
        # Remove markdown code fences
        first_newline = text.index("\n")
        text = text[first_newline + 1:]
        if text.endswith("```"):
            text = text[:-3].strip()
    return json.loads(text)
