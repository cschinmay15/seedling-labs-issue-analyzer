import os
from typing import Any

import requests
import streamlit as st

from utils import format_json, render_copy_button

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")


def fetch_issue_analysis(repo_url: str, issue_number: int) -> tuple[bool, Any]:
    """
    Fetch issue analysis from the backend API.
    
    Args:
        repo_url: GitHub repository URL
        issue_number: Issue number to analyze
        
    Returns:
        Tuple of (success: bool, result: dict or error message: str)
    """
    try:
        response = requests.get(
            f"{BACKEND_URL}/analyze-issue",
            params={"repo_url": repo_url, "issue_number": issue_number},
            timeout=30,
        )
        if response.status_code == 200:
            return True, response.json()
        # Try to extract error message
        try:
            error_detail = response.json().get("detail", "Something went wrong.")
        except ValueError:
            error_detail = f"HTTP {response.status_code}: {response.text[:100]}"
        return False, error_detail
    except requests.Timeout:
        return False, "Request timed out. The backend may be slow or unavailable."
    except requests.ConnectionError:
        return False, f"Could not connect to backend at {BACKEND_URL}. Is it running?"
    except requests.RequestException as exc:
        return False, f"Network error: {exc}"


def main() -> None:
    st.set_page_config(page_title="GitHub Issue Analyzer", page_icon="📘", layout="centered")
    st.title("📘 Seedling Labs — Issue Analyzer")
    st.write("Enter a GitHub repository and issue number to get a quick AI summary.")

    repo_url = st.text_input("GitHub Repository URL", placeholder="https://github.com/user/repo")
    issue_number = st.number_input("Issue Number", min_value=1, step=1)

    if st.button("Analyze Issue", type="primary"):
        if not repo_url.strip():
            st.error("Please enter a repository URL.")
            return

        with st.spinner("Crunching the issue with a friendly LLM..."):
            ok, result = fetch_issue_analysis(repo_url, issue_number)
            if ok:
                st.success("Done! Here is the structured summary:")
                pretty = format_json(result)
                st.code(pretty, language="json")
                render_copy_button(pretty)
            else:
                st.error(result)


if __name__ == "__main__":
    main()

