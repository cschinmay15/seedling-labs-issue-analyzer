import json
import os
import re
from typing import Any, Dict

import google.generativeai as genai
from openai import OpenAI

from models import IssueContent, IssueAnalysisResponse

# Maximum tokens to send to LLM (leaving room for response)
MAX_INPUT_TOKENS = 12000
# Approximate characters per token (conservative estimate)
CHARS_PER_TOKEN = 4


class IssueAnalyzerLLM:
    """
    LLM client for analyzing GitHub issues.
    
    Supports both OpenAI and Google Gemini providers. Uses advanced prompt engineering
    with few-shot examples to ensure reliable JSON output.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        provider: str | None = None,
    ) -> None:
        """
        Initialize the LLM client.
        
        Args:
            api_key: API key for the LLM provider (optional, can use env var)
            model: Model name to use (optional, uses env var or default)
            provider: Provider name - 'openai' or 'gemini' (optional, uses env var)
        """
        self.provider = (provider or os.getenv("LLM_PROVIDER", "openai")).lower()
        if self.provider == "gemini":
            api_key = api_key or os.getenv("GEMINI_API_KEY")
            if not api_key:
                raise ValueError("GEMINI_API_KEY is missing. Set it in backend/.env.")
            genai.configure(api_key=api_key)
            self.model = model or os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
            self.client = genai.GenerativeModel(self.model)
        else:
            api_key = api_key or os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError("OPENAI_API_KEY is missing. Set it in backend/.env.")
            self.client = OpenAI(api_key=api_key)
            self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    def _truncate_content(self, text: str, max_chars: int) -> str:
        """
        Truncate text to fit within token limits, preserving important content.
        
        Args:
            text: Text to truncate
            max_chars: Maximum characters allowed
            
        Returns:
            Truncated text with ellipsis if needed
        """
        if len(text) <= max_chars:
            return text
        # Truncate and add indicator
        return text[:max_chars - 50] + "\n\n[... content truncated due to length ...]"

    def _build_prompt(self, issue: IssueContent) -> str:
        """
        Build a comprehensive prompt with few-shot examples for reliable JSON output.
        
        Uses few-shot prompting to guide the LLM toward the desired format.
        
        Args:
            issue: The issue content to analyze
            
        Returns:
            Formatted prompt string
        """
        # Truncate long content to avoid token limits
        max_body_chars = MAX_INPUT_TOKENS * CHARS_PER_TOKEN // 2
        body = self._truncate_content(issue.body, max_body_chars)
        
        # Limit comments to avoid token overflow
        max_comment_chars = MAX_INPUT_TOKENS * CHARS_PER_TOKEN // 4
        truncated_comments = []
        total_comment_chars = 0
        for comment in issue.comments:
            if total_comment_chars + len(comment) > max_comment_chars:
                truncated_comments.append(self._truncate_content(
                    comment, max_comment_chars - total_comment_chars
                ))
                break
            truncated_comments.append(comment)
            total_comment_chars += len(comment)
        
        comments = "\n---\n".join(truncated_comments) if truncated_comments else "No comments"
        if len(issue.comments) > len(truncated_comments):
            comments += f"\n\n[... {len(issue.comments) - len(truncated_comments)} more comments truncated ...]"
        
        # Few-shot examples for better reliability
        few_shot_examples = """
Example 1:
Input: Title: "Login button doesn't work", Body: "When I click login, nothing happens", Comments: []
Output:
{
  "summary": "Login button is unresponsive when clicked, preventing user authentication.",
  "type": "bug",
  "priority_score": "4 - High priority as it blocks core functionality (user login)",
  "suggested_labels": ["bug", "authentication", "UI"],
  "potential_impact": "Users cannot access the application, blocking all authenticated features."
}

Example 2:
Input: Title: "Add dark mode support", Body: "It would be great to have a dark theme option", Comments: ["+1", "This would help with eye strain"]
Output:
{
  "summary": "User requests dark mode theme option for better user experience.",
  "type": "feature_request",
  "priority_score": "3 - Medium priority, nice-to-have enhancement",
  "suggested_labels": ["enhancement", "UI", "feature-request"],
  "potential_impact": "N/A - This is a feature request, not a bug."
}
"""
        
        return (
            "You are an expert GitHub Issue Analyzer. Your task is to analyze GitHub issues "
            "and return structured JSON summaries.\n\n"
            f"{few_shot_examples}\n"
            "Now analyze the following issue and return ONLY valid JSON (no markdown, no code blocks):\n"
            "{\n"
            '  "summary": "A one-sentence summary of the user\'s problem or request.",\n'
            '  "type": "bug | feature_request | documentation | question | other",\n'
            '  "priority_score": "A score from 1 (low) to 5 (critical), with a brief justification for the score.",\n'
            '  "suggested_labels": ["An array of 2-3 relevant GitHub labels"],\n'
            '  "potential_impact": "A brief sentence on the potential impact on users if the issue is a bug."\n'
            "}\n\n"
            "Important rules:\n"
            "- Respond with ONLY valid JSON, no markdown code blocks, no explanations\n"
            "- type must be exactly one of: bug, feature_request, documentation, question, other\n"
            "- priority_score format: \"X - brief justification\" where X is 1-5\n"
            "- suggested_labels should be 2-3 relevant, specific labels\n"
            "- potential_impact: If type is not 'bug', use \"N/A - [reason]\"\n"
            "- If comments are empty or truncated, work with what's available\n"
            "----\n"
            f"Title:\n{issue.title}\n\n"
            f"Body:\n{body}\n\n"
            f"Comments:\n{comments}\n\n"
            "Return your analysis as JSON:"
        )

    def analyze_issue(self, issue: IssueContent) -> IssueAnalysisResponse:
        """
        Analyze a GitHub issue using the LLM.
        
        Args:
            issue: The issue content to analyze
            
        Returns:
            Structured analysis response
            
        Raises:
            ValueError: If LLM response cannot be parsed
        """
        prompt = self._build_prompt(issue)
        
        if self.provider == "gemini":
            generation = self.client.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.3,  # Lower temperature for more consistent output
                    response_mime_type="application/json",
                ),
            )
            raw_output = generation.text
        else:
            # Use OpenAI with JSON mode for reliable output
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a GitHub Issue Analyzer. Always respond with valid JSON only."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,  # Lower temperature for consistency
                response_format={"type": "json_object"},  # Force JSON output
            )
            raw_output = response.choices[0].message.content
        
        parsed = self._safe_parse(raw_output)
        return IssueAnalysisResponse(**parsed)

    def _safe_parse(self, text: str) -> Dict[str, Any]:
        """
        Safely parse LLM output, handling JSON extraction and validation.
        
        Args:
            text: Raw LLM output text
            
        Returns:
            Parsed and validated dictionary
        """
        # Try to extract JSON from markdown code blocks if present
        json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
        if json_match:
            text = json_match.group(1)
        else:
            # Try to find JSON object in text
            json_match = re.search(r'\{.*\}', text, re.DOTALL)
            if json_match:
                text = json_match.group(0)
        
        try:
            data = json.loads(text)
            # Validate and sanitize
            issue_type = data.get("type", "other").strip().lower()
            valid_types = ["bug", "feature_request", "documentation", "question", "other"]
            if issue_type not in valid_types:
                issue_type = "other"
            
            priority_score = data.get("priority_score", "").strip()
            if not priority_score or not re.match(r'^\d\s*-', priority_score):
                priority_score = "3 - Priority could not be determined"
            
            suggested_labels = data.get("suggested_labels", [])
            if not isinstance(suggested_labels, list):
                suggested_labels = []
            # Ensure 2-3 labels
            suggested_labels = [str(label).strip() for label in suggested_labels[:3]]
            if len(suggested_labels) < 2:
                suggested_labels.extend(["needs-triage"] * (2 - len(suggested_labels)))
            
            return {
                "summary": str(data.get("summary", "")).strip() or "Summary could not be generated.",
                "type": issue_type,
                "priority_score": priority_score,
                "suggested_labels": suggested_labels,
                "potential_impact": str(data.get("potential_impact", "")).strip() or "Impact could not be determined.",
            }
        except (json.JSONDecodeError, AttributeError) as e:
            # Fallback response if parsing fails
            return {
                "summary": "LLM could not generate a clean summary. Raw output may be malformed.",
                "type": "other",
                "priority_score": "3 - default because parsing failed",
                "suggested_labels": ["needs-triage", "manual-review"],
                "potential_impact": "Manual review is required due to parsing error.",
            }

