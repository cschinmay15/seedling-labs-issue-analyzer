import json
import streamlit as st
from streamlit.components.v1 import html


def format_json(data: dict) -> str:
    """
    Format a dictionary as pretty-printed JSON string.
    
    Args:
        data: Dictionary to format
        
    Returns:
        Formatted JSON string with 2-space indentation
    """
    return json.dumps(data, indent=2, ensure_ascii=False)


def render_copy_button(text: str) -> None:
    """
    Render a copy-to-clipboard button for the given text.
    
    This is a thoughtful extra feature that makes it easy for users
    to copy the JSON output for use elsewhere.
    
    Args:
        text: Text content to copy when button is clicked
    """
    # Escape special characters for JavaScript
    safe_text = text.replace("\\", "\\\\").replace("`", "\\`").replace("$", "\\$")
    component = f"""
        <button onclick="navigator.clipboard.writeText(`{safe_text}`)"
                style="padding:6px 12px;border:1px solid #ccc;border-radius:4px;background:#f5f5f5;cursor:pointer;margin-top:10px;">
            📋 Copy JSON
        </button>
        <script>
            const btn = document.currentScript.previousElementSibling;
            btn.addEventListener('click', () => {{
                btn.innerText = '✓ Copied!';
                btn.style.background = '#d4edda';
                setTimeout(() => {{
                    btn.innerText = '📋 Copy JSON';
                    btn.style.background = '#f5f5f5';
                }}, 1500);
            }});
        </script>
    """
    html(component, height=60)

