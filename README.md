# Smart Mock Interviewer

## Run
    python -m venv venv
    venv\Scripts\activate        (Linux/Mac: source venv/bin/activate)
    pip install -r requirements.txt
    python app.py
Open http://127.0.0.1:5000 in Chrome or Edge.

## AI mode (optional)
Without a key the app uses offline rules: template questions, and scores based on answer
length, examples and filler words. It does NOT check correctness.
For real AI questions and scoring, set a key from an OpenAI-compatible provider before running:
    set LLM_API_KEY=your_key     (Linux/Mac: export LLM_API_KEY=your_key)
Optional: LLM_API_URL and LLM_MODEL to use another provider or model.
Resume text and answers are sent to that provider.

## Test
    python -m unittest

## Files
- app.py: server, login, interview API, database (SQLite)
- ai.py: questions, scoring, filler words and pace
- templates/, static/: web page, voice input (browser speech recognition)

Set SECRET_KEY to keep users logged in across restarts. This is a college demo, not production-ready.
