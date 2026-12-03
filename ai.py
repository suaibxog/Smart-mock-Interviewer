"""Question generation and answer scoring.
Uses an OpenAI-compatible chat API if LLM_API_KEY is set, otherwise offline rules."""
import json, os, random, re
import requests

API_KEY = os.getenv("LLM_API_KEY")
API_URL = os.getenv("LLM_API_URL", "https://api.openai.com/v1/chat/completions")
MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")

SKILLS = ["python", "java", "javascript", "react", "sql", "html", "css", "machine learning",
          "deep learning", "flask", "django", "mongodb", "git", "c++", "node", "aws", "nlp"]
HR = ["Tell me about yourself.",
      "Describe a challenge you faced in a project and how you solved it.",
      "What are your strengths and weaknesses?",
      "Why should we hire you?",
      "Tell me about a time you worked in a team."]
FILLERS = ["um", "uh", "like", "you know", "basically", "actually"]


def find_skills(text):
    t = text.lower()
    return [s for s in SKILLS if re.search(r"(?<![a-z])" + re.escape(s) + r"(?![a-z+])", t)]


def ask_llm(prompt):
    r = requests.post(API_URL, timeout=40, headers={"Authorization": f"Bearer {API_KEY}"},
                      json={"model": MODEL, "messages": [{"role": "user", "content": prompt}]})
    r.raise_for_status()
    text = r.json()["choices"][0]["message"]["content"]
    return json.loads(re.search(r"[\[{].*[\]}]", text, re.S).group())


def make_questions(resume, role, level, n=5):
    if API_KEY:
        try:
            qs = ask_llm(f"Write {n} {level} interview questions (technical and HR) for a {role}. "
                         f"Base them on this resume:\n{resume[:4000]}\n"
                         "Reply with only a JSON array of strings.")
            if isinstance(qs, list) and qs:
                return [str(q) for q in qs][:n]
        except Exception as e:
            print("LLM failed, using offline questions:", e)
    skills = find_skills(resume) or [role]
    random.shuffle(skills)
    tech = [f"Explain your experience with {s}. Give an example from a project." for s in skills[:3]]
    return ([HR[0]] + tech + random.sample(HR[1:], 4))[:n]


def delivery(answer, seconds):
    words = re.findall(r"[A-Za-z0-9+']+", answer)
    low = answer.lower()
    fillers = sum(len(re.findall(r"\b" + f + r"\b", low)) for f in FILLERS)
    wpm = round(len(words) / seconds * 60) if seconds else 0
    return {"words": len(words), "fillers": fillers, "wpm": wpm}


def evaluate(question, answer, role, seconds=0):
    stats = delivery(answer, seconds)
    if not answer.strip():
        return {"score": 0, "feedback": "No answer was given.", "mode": "rules", **stats}
    if API_KEY:
        try:
            r = ask_llm(f"You are interviewing a {role}.\nQuestion: {question}\nAnswer: {answer[:3000]}\n"
                        "Rate relevance, correctness and clarity. Reply with only JSON: "
                        '{"score": 0-10, "feedback": "two short sentences"}')
            score = max(0, min(10, float(r["score"])))
            return {"score": score, "feedback": str(r["feedback"]), "mode": "ai", **stats}
        except Exception as e:
            print("LLM failed, using offline scoring:", e)
    # Offline estimate: judges length and delivery only, NOT correctness.
    score, tips = min(stats["words"] / 10, 7), []
    if stats["words"] < 40:
        tips.append("Add more detail.")
    if re.search(r"\b(for example|project|built|developed|result)\b", answer.lower()):
        score += 3
    else:
        tips.append("Include a concrete example and its result.")
    if stats["fillers"] > 3:
        score -= 1
        tips.append("Reduce filler words.")
    return {"score": round(max(0, min(10, score)), 1),
            "feedback": " ".join(tips) or "Well structured answer.", "mode": "rules", **stats}
