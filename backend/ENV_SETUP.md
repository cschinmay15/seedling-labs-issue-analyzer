# Backend Environment Setup

Create a `.env` file in this directory (`backend/.env`) with the following content:

```env
# LLM Provider Configuration
# Choose one: "openai" or "gemini"
LLM_PROVIDER=openai

# OpenAI Configuration (if using OpenAI)
OPENAI_API_KEY=sk-your-openai-api-key-here
OPENAI_MODEL=gpt-4o-mini

# Gemini Configuration (if using Gemini)
# GEMINI_API_KEY=your-gemini-api-key-here
# GEMINI_MODEL=gemini-1.5-flash

# GitHub API Token (optional but recommended to avoid rate limits)
# Get one at: https://github.com/settings/tokens
# No special permissions needed for public repos
GITHUB_TOKEN=ghp_your_github_token_here
```

## Getting API Keys

### OpenAI API Key
1. Go to https://platform.openai.com/api-keys
2. Sign up or log in
3. Create a new API key
4. Copy the key (starts with `sk-`)

### Gemini API Key
1. Go to https://makersuite.google.com/app/apikey
2. Sign in with your Google account
3. Create a new API key
4. Copy the key

### GitHub Token (Optional)
1. Go to https://github.com/settings/tokens
2. Click "Generate new token" → "Generate new token (classic)"
3. Give it a name (e.g., "Issue Analyzer")
4. No permissions needed for public repos
5. Generate and copy the token (starts with `ghp_`)

