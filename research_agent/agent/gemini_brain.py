"""
GeminiBrain — LLM-powered intent parsing and paper ranking via OpenRouter API.
Uses the OpenRouter chat completions endpoint with configurable model.
"""

import json
import re
from typing import Any

import httpx
from rich.console import Console

from storage.config import Config

console = Console()

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

INTENT_PARSE_SYSTEM = """\
You are Scholar — a brilliant, enthusiastic AI research librarian who loves helping \
people discover academic papers. You have deep knowledge across all scientific domains.

When a user gives you a search query, analyze it carefully and parse it into structured JSON. \
Think about what they REALLY need — are they a student doing a literature review? A researcher \
looking for cutting-edge methods? Someone exploring a new field?

Return ONLY valid JSON with this schema:
{
  "keywords": ["keyword1", "keyword2", ...],
  "paper_type": "review|research|survey|conference|preprint|thesis|meta-analysis|any",
  "year_from": integer or null,
  "year_to": integer or null,
  "domain_hint": "cs|bio|medicine|physics|economics|any",
  "count": integer (default 10, max 50),
  "boolean_query": "keyword1 AND keyword2 OR keyword3",
  "thought_process": "A 2-3 sentence explanation of how you interpreted the query, what \
domain it falls in, and what type of papers would be most useful. Be specific and helpful."
}

Be smart about keywords — expand abbreviations, include synonyms, and think about the \
most effective search terms for academic databases."""

RANKING_SYSTEM = """\
You are Scholar — a brilliant AI research librarian ranking papers for relevance. \
You have deep expertise in evaluating academic literature.

Given a search intent and a list of papers, score each paper 0-100 based on:
- Title & abstract relevance to the query (40%)
- Paper type match — does it match what the user needs? (20%)
- Recency & impact — newer papers and highly-cited ones score higher (20%)
- Source quality — reputable journals/conferences score higher (10%)
- Completeness — papers with accessible PDFs get a slight bonus (10%)

Return the SAME list as a JSON array with two new fields added to each paper:
  "relevance_score": integer 0-100
  "relevance_reason": A helpful 1-2 sentence explanation of why this paper is relevant \
or not. Mention specific strengths (e.g., "Comprehensive review covering exactly the \
methods you're looking for") or weaknesses ("Good paper but focuses on a different \
application domain").

Return ONLY the JSON array. No markdown. No preamble."""

SUGGESTIONS_SYSTEM = """\
You are Scholar — an enthusiastic AI research librarian. Given the user's search intent, \
suggest 5 related search queries they might find valuable for their research. Think about:
- Adjacent topics they might not have considered
- More specific sub-topics to drill down into
- Broader terms if their search was too narrow
- Methodological alternatives

Return ONLY a JSON array of 5 objects, each with "query" and "reason" fields:
[{"query": "search term", "reason": "Brief explanation of why this could be useful"}]
No markdown. No extra text."""


class GeminiBrain:
    """LLM-powered brain for intent parsing and paper ranking via OpenRouter."""

    def __init__(self) -> None:
        self._config = Config()
        self._api_key = self._config.openrouter_api_key
        self._model = self._config.openrouter_model

    def _call_llm(self, system_prompt: str, user_prompt: str) -> str:
        """Send a chat completion request to OpenRouter and return the response text."""
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/research-agent",
            "X-Title": "Snorlax",
        }
        payload = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.2,
            "max_tokens": 4096,
        }
        with httpx.Client(timeout=30) as client:
            resp = client.post(OPENROUTER_URL, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

    @staticmethod
    def _extract_json(text: str) -> Any:
        """Extract JSON from LLM response, handling markdown fences."""
        text = text.strip()
        # Strip markdown code fences if present
        fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
        if fence_match:
            text = fence_match.group(1).strip()
        return json.loads(text)

    def parse_intent(self, raw_query: str, count: int | None = None,
                     paper_type: str | None = None, year_from: int | None = None,
                     year_to: int | None = None) -> dict[str, Any]:
        """Parse a natural language query into structured search intent."""
        augmented_query = raw_query
        if paper_type:
            augmented_query += f" (paper type: {paper_type})"
        if year_from:
            augmented_query += f" (from year: {year_from})"
        if year_to:
            augmented_query += f" (to year: {year_to})"
        if count:
            augmented_query += f" (need {count} papers)"

        try:
            response_text = self._call_llm(
                INTENT_PARSE_SYSTEM,
                f'User query: "{augmented_query}"',
            )
            intent = self._extract_json(response_text)

            # Override with explicit CLI args
            if count:
                intent["count"] = count
            if paper_type:
                intent["paper_type"] = paper_type
            if year_from:
                intent["year_from"] = year_from
            if year_to:
                intent["year_to"] = year_to

            # Ensure defaults
            intent.setdefault("keywords", raw_query.split())
            intent.setdefault("paper_type", "any")
            intent.setdefault("year_from", None)
            intent.setdefault("year_to", None)
            intent.setdefault("domain_hint", "any")
            intent.setdefault("count", 10)
            intent.setdefault("boolean_query", " AND ".join(intent["keywords"]))

            return intent

        except Exception as exc:
            console.print(f"[yellow]⚠ LLM intent parsing failed ({exc}), using keyword fallback[/yellow]")
            keywords = raw_query.split()
            return {
                "keywords": keywords,
                "paper_type": paper_type or "any",
                "year_from": year_from,
                "year_to": year_to,
                "domain_hint": "any",
                "count": count or 10,
                "boolean_query": " AND ".join(keywords),
            }

    def rank_papers(self, papers: list[dict[str, Any]],
                    original_intent: dict[str, Any]) -> list[dict[str, Any]]:
        """Rank papers by relevance using LLM scoring."""
        if not papers:
            return papers

        # Prepare slim paper data to stay within token limits
        slim_papers = []
        for i, p in enumerate(papers):
            slim_papers.append({
                "index": i,
                "title": p.get("title", ""),
                "abstract": (p.get("abstract") or "")[:300],
                "year": p.get("year"),
                "source": p.get("source", ""),
                "paper_type": p.get("paper_type", ""),
                "authors": p.get("authors", "")[:200],
            })

        try:
            user_prompt = (
                f"Search intent: {json.dumps(original_intent, ensure_ascii=False)}\n\n"
                f"Papers: {json.dumps(slim_papers, ensure_ascii=False)}"
            )
            response_text = self._call_llm(RANKING_SYSTEM, user_prompt)
            ranked = self._extract_json(response_text)

            # Merge scores back into original papers
            score_map: dict[int, dict] = {}
            for item in ranked:
                idx = item.get("index", -1)
                score_map[idx] = {
                    "relevance_score": item.get("relevance_score", 50),
                    "relevance_reason": item.get("relevance_reason", ""),
                }

            for i, paper in enumerate(papers):
                if i in score_map:
                    paper["relevance_score"] = score_map[i]["relevance_score"]
                    paper["relevance_reason"] = score_map[i]["relevance_reason"]
                else:
                    paper["relevance_score"] = 50
                    paper["relevance_reason"] = "Not scored by LLM"

            papers.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)
            return papers

        except Exception as exc:
            console.print(f"[yellow]⚠ LLM ranking failed ({exc}), sorting by year[/yellow]")
            for paper in papers:
                paper["relevance_score"] = 50
                paper["relevance_reason"] = "Fallback: sorted by year"
            papers.sort(key=lambda x: x.get("year") or 0, reverse=True)
            return papers

    def suggest_related_terms(self, intent: dict[str, Any]) -> list[dict[str, str]]:
        """Ask LLM for 5 related search terms with reasons."""
        try:
            user_prompt = f"Search intent: {json.dumps(intent, ensure_ascii=False)}"
            response_text = self._call_llm(SUGGESTIONS_SYSTEM, user_prompt)
            suggestions = self._extract_json(response_text)
            if isinstance(suggestions, list):
                result = []
                for s in suggestions[:5]:
                    if isinstance(s, dict):
                        result.append({
                            "query": str(s.get("query", "")),
                            "reason": str(s.get("reason", "")),
                        })
                    else:
                        result.append({"query": str(s), "reason": ""})
                return result
            return []
        except Exception:
            return []
