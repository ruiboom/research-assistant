"""
AI Refiner & Problem Space Mapper service.

Two analysis stages that create artefacts to inform the AI solver:
  1. Refiner — expands a problem into sub-challenges, key questions, and scope
  2. Mapper  — creates a hierarchical mindmap of the problem space
"""

import json
import anthropic
from flask import current_app


REFINER_SYSTEM_PROMPT = (
    "You are an expert research analyst. Given a problem description, "
    "expand it into a structured analysis that breaks the problem into "
    "specific sub-challenges, identifies key questions that need answering, "
    "and clarifies the scope boundaries.\n\n"
    "Respond with ONLY a valid JSON object (no markdown fences, no extra text) "
    "matching the requested schema."
)

MAPPER_SYSTEM_PROMPT = (
    "You are an expert at mapping problem spaces. Given a problem, "
    "create a hierarchical mindmap that captures all relevant dimensions, "
    "factors, stakeholders, constraints, and opportunity areas.\n\n"
    "Respond with ONLY a valid JSON object (no markdown fences, no extra text) "
    "matching the requested schema."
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


def _parse_json_response(text):
    """Parse JSON from the model response, handling markdown code fences."""
    text = text.strip()
    if text.startswith("```"):
        first_newline = text.index("\n")
        text = text[first_newline + 1:]
        if text.endswith("```"):
            text = text[:-3].strip()
    return json.loads(text)


def refine_problem(problem):
    """
    Expand and refine a problem description into structured sub-challenges.

    Returns a dict:
    {
        "refined_summary": str,
        "sub_challenges": [{"title": str, "description": str, "priority": str}],
        "key_questions": [str],
        "scope_boundaries": {"in_scope": [str], "out_of_scope": [str]}
    }
    """
    client = _get_client()

    user_prompt = f"""## Problem to Analyze

Title: {problem.title}
Description: {problem.description}
Category: {problem.category}
Impact: {problem.impact}
Urgency: {problem.urgency}

## Task

Analyze this problem and produce a refined, structured breakdown. Identify
specific sub-challenges, key questions that need answering, and clarify
what is in scope vs out of scope.

Respond in JSON:
{{
  "refined_summary": "A refined, more precise summary of the core problem (2-3 sentences)",
  "sub_challenges": [
    {{
      "title": "short title of the sub-challenge",
      "description": "detailed description of what this sub-challenge involves",
      "priority": "high|medium|low"
    }}
  ],
  "key_questions": [
    "A critical question that needs to be answered to make progress"
  ],
  "scope_boundaries": {{
    "in_scope": ["what is included in this problem"],
    "out_of_scope": ["what is explicitly excluded"]
  }}
}}

Aim for 4-8 sub-challenges, 3-6 key questions, and 3-5 items each for in/out of scope."""

    response = client.messages.create(
        model=_get_model(),
        max_tokens=2048,
        system=REFINER_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )

    return _parse_json_response(response.content[0].text)


def map_problem_space(problem):
    """
    Create a hierarchical mindmap of the problem space.

    Returns a dict:
    {
        "central_topic": str,
        "branches": [{"label": str, "children": [...]}],
        "connections": [{"from": str, "to": str, "relationship": str}]
    }
    """
    client = _get_client()

    # Include refined description if available for richer mapping
    context_parts = [
        f"Title: {problem.title}",
        f"Description: {problem.description}",
        f"Category: {problem.category}",
    ]

    if problem.refined_description:
        rd = problem.refined_description
        if rd.get("refined_summary"):
            context_parts.append(f"Refined Summary: {rd['refined_summary']}")
        if rd.get("sub_challenges"):
            challenges = ", ".join(c["title"] for c in rd["sub_challenges"])
            context_parts.append(f"Sub-challenges: {challenges}")

    problem_context = "\n".join(context_parts)

    user_prompt = f"""## Problem to Map

{problem_context}

## Task

Create a comprehensive hierarchical mindmap of this problem space.
Include all relevant dimensions: technical factors, stakeholders,
constraints, opportunity areas, risks, and dependencies.

Respond in JSON:
{{
  "central_topic": "The core problem or theme at the centre of the map",
  "branches": [
    {{
      "label": "Major dimension or category",
      "children": [
        {{
          "label": "Sub-topic",
          "children": [
            {{"label": "Detail item", "children": []}}
          ]
        }}
      ]
    }}
  ],
  "connections": [
    {{
      "from": "label of one node",
      "to": "label of another node",
      "relationship": "how they relate"
    }}
  ]
}}

Aim for 4-7 top-level branches, each with 2-5 children. Include 3-6 cross-connections.
Keep labels concise (2-6 words each)."""

    response = client.messages.create(
        model=_get_model(),
        max_tokens=2048,
        system=MAPPER_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )

    return _parse_json_response(response.content[0].text)
