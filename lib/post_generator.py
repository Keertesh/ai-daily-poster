"""
Generate LinkedIn-ready post text from repo metadata.

Posts come in two flavours:
  - generate_new_project_post  — first time we've seen this repo
  - generate_update_post       — repo we've posted about before, with new commits

Hashtags are picked from a pool: always-include core tags + topic-specific
tags triggered by keywords in the repo name / description / commit subjects.
"""

import random


# ── Hashtag pool ─────────────────────────────────────────────────────────────
CORE_HASHTAGS = [
    "AI", "Python", "OpenSource", "BuildInPublic", "100DaysOfCode",
]

TOPIC_HASHTAGS = {
    # Computer vision / face
    "face":        ["ComputerVision", "FaceRecognition", "FacialDetection"],
    "vision":      ["ComputerVision", "ImageProcessing"],
    "emotion":     ["EmotionAI", "AffectiveComputing"],
    "track":       ["ObjectTracking"],
    "image":       ["ComputerVision", "ImageProcessing"],
    "opencv":      ["OpenCV"],
    "mediapipe":   ["MediaPipe", "GoogleAI"],
    "insightface": ["DeepLearning", "FaceRecognition"],
    "onnx":        ["ONNX"],

    # Speech / audio
    "voice":       ["VoiceAI", "SpeechRecognition"],
    "speech":      ["SpeechRecognition", "NLP"],
    "audio":       ["AudioProcessing"],
    "whisper":     ["Whisper", "SpeechRecognition"],

    # NLP / LLM / generative
    "llm":         ["LLM", "GenerativeAI"],
    "gpt":         ["GPT", "GenerativeAI"],
    "claude":      ["GenerativeAI", "Anthropic"],
    "agent":       ["AIAgents", "AgenticAI"],
    "rag":         ["RAG", "VectorDB"],
    "embedding":   ["VectorEmbeddings"],
    "chatbot":     ["Chatbots", "ConversationalAI"],
    "nlp":         ["NLP"],

    # ML general
    "ml":          ["MachineLearning"],
    "neural":      ["NeuralNetworks", "DeepLearning"],
    "pytorch":     ["PyTorch", "DeepLearning"],
    "tensorflow":  ["TensorFlow", "DeepLearning"],
    "model":       ["MachineLearning"],
    "train":       ["MLOps", "MachineLearning"],

    # Data / infra
    "data":        ["DataScience"],
    "pipeline":    ["DataEngineering"],
    "automation":  ["Automation"],
    "api":         ["APIs"],

    # UI / app / web
    "react":       ["React", "WebDevelopment"],
    "next":        ["NextJS", "WebDevelopment"],
    "web":         ["WebDevelopment"],
    "game":        ["GameDev", "Python"],
    "cli":         ["CLI"],
    "scraper":     ["WebScraping"],
}


# ── Templates ────────────────────────────────────────────────────────────────
UPDATE_OPENINGS = [
    "Day {day} of getting my hands dirty with AI.",
    "Another day, another AI experiment.",
    "Shipping more updates to my open-source AI project today.",
    "Quick build-in-public update.",
    "Day {day} on the AI grind — small but satisfying progress.",
    "Pushed a fresh batch of improvements today.",
]

NEW_PROJECT_OPENINGS = [
    "Launching a brand-new AI project today.",
    "Just open-sourced my newest AI experiment.",
    "Hot off the press — a new public repo from me.",
    "Today I'm open-sourcing something I've been hacking on.",
]

CLOSERS = [
    "Stay tuned for more daily AI experiments.",
    "More to come tomorrow.",
    "Building daily, sharing publicly. Stay tuned.",
    "If you fork it or build something on top, let me know.",
    "Following up with more tomorrow. Feel free to tinker.",
    "Plenty more in the pipeline — follow along if you're into this kind of thing.",
]


# ── Helpers ──────────────────────────────────────────────────────────────────
def _pick_hashtags(blob: str, count: int = 8) -> list:
    """Return a deduped, shuffled hashtag list relevant to the blob."""
    tags = set(CORE_HASHTAGS)
    low  = blob.lower()
    for keyword, ts in TOPIC_HASHTAGS.items():
        if keyword in low:
            tags.update(ts)
    out = list(tags)
    random.shuffle(out)
    return out[:count]


def _github_url(remote: str | None) -> str | None:
    if not remote:
        return None
    s = remote.strip()
    if s.startswith("git@github.com:"):
        s = "https://github.com/" + s[len("git@github.com:"):]
    if s.endswith(".git"):
        s = s[:-4]
    return s if s.startswith("https://github.com/") else None


def _format_commit(subject: str) -> str:
    """Trim trailing period, cap length, return a clean bullet."""
    s = subject.strip().rstrip(".")
    if len(s) > 110:
        s = s[:107].rstrip() + "..."
    return s


# ── Generators ───────────────────────────────────────────────────────────────
def generate_update_post(meta: dict, day_number: int) -> str:
    name    = meta["name"]
    commits = (meta.get("commits") or [])[:5]
    url     = _github_url(meta.get("remote_url"))

    parts = [random.choice(UPDATE_OPENINGS).format(day=day_number), ""]
    parts.append(f"Today's improvements to {name}:")
    parts.append("")
    for c in commits:
        parts.append(f"- {_format_commit(c['subject'])}")
    parts.append("")
    if url:
        parts.append(f"Repo: {url}")
        parts.append("")
    parts.append(random.choice(CLOSERS))
    parts.append("")

    blob = " ".join([name, meta.get("description", "")]
                    + [c["subject"] for c in commits])
    parts.append(" ".join(f"#{t}" for t in _pick_hashtags(blob, count=8)))
    return "\n".join(parts)


def generate_new_project_post(meta: dict) -> str:
    name  = meta["name"]
    desc  = meta.get("description", "")
    langs = meta.get("languages", [])
    url   = _github_url(meta.get("remote_url"))

    parts = [random.choice(NEW_PROJECT_OPENINGS), ""]
    parts.append(f"-> {name}")
    if desc:
        parts.append("")
        parts.append(desc)
    if langs:
        parts.append("")
        parts.append(f"Built with: {', '.join(langs)}")
    parts.append("")
    if url:
        parts.append(f"Try it: {url}")
        parts.append("")
    parts.append(random.choice(CLOSERS))
    parts.append("")

    blob = f"{name} {desc} {' '.join(langs)}"
    parts.append(" ".join(f"#{t}" for t in _pick_hashtags(blob, count=10)))
    return "\n".join(parts)
