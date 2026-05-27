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
    "face":          ["ComputerVision", "FaceRecognition", "FacialDetection"],
    "vision":        ["ComputerVision", "ImageProcessing"],
    "emotion":       ["EmotionAI", "AffectiveComputing"],
    "track":         ["ObjectTracking"],
    "image":         ["ComputerVision", "ImageProcessing"],
    "opencv":        ["OpenCV"],
    "mediapipe":     ["MediaPipe", "GoogleAI"],
    "insightface":   ["DeepLearning", "FaceRecognition"],
    "onnx":          ["ONNX"],
    "color":         ["ComputerVision", "ImageProcessing"],
    "background":    ["ComputerVision", "Segmentation"],
    "object":        ["ObjectDetection", "ComputerVision"],
    "ocr":           ["OCR", "DocumentAI"],
    "pose":          ["PoseEstimation", "MediaPipe"],
    "gesture":       ["GestureRecognition", "ComputerVision"],

    # Speech / audio
    "voice":         ["VoiceAI", "SpeechRecognition"],
    "speech":        ["SpeechRecognition", "NLP"],
    "audio":         ["AudioProcessing"],
    "whisper":       ["Whisper", "SpeechRecognition"],
    "bpm":           ["MusicAI", "AudioProcessing"],
    "music":         ["MusicAI", "AudioProcessing"],

    # NLP / LLM / generative
    "llm":           ["LLM", "GenerativeAI"],
    "gpt":           ["GPT", "GenerativeAI"],
    "claude":        ["GenerativeAI", "Anthropic"],
    "agent":         ["AIAgents", "AgenticAI"],
    "rag":           ["RAG", "VectorDB"],
    "embedding":     ["VectorEmbeddings"],
    "chatbot":       ["Chatbots", "ConversationalAI"],
    "nlp":           ["NLP", "TextAnalysis"],
    "sentiment":     ["SentimentAnalysis", "NLP"],
    "summariz":      ["TextSummarization", "NLP"],
    "keyword":       ["KeywordExtraction", "NLP"],
    "grammar":       ["NLP", "WritingTools"],
    "readability":   ["NLP", "Education"],
    "quiz":          ["Education", "NLP"],
    "flashcard":     ["Education", "NLP"],
    "resume":        ["HRAI", "NLP"],
    "phishing":      ["Cybersecurity", "MLSecurity"],
    "password":      ["Cybersecurity", "Security"],
    "spam":          ["EmailAI", "Classification"],
    "fake":          ["FakeNewsDetection", "NLP"],
    "clickbait":     ["MediaAnalysis", "NLP"],
    "plagiarism":    ["NLP", "Education"],
    "translate":     ["NLP", "Translation"],

    # ML general
    "ml":            ["MachineLearning"],
    "neural":        ["NeuralNetworks", "DeepLearning"],
    "pytorch":       ["PyTorch", "DeepLearning"],
    "tensorflow":    ["TensorFlow", "DeepLearning"],
    "sklearn":       ["MachineLearning", "ScikitLearn"],
    "scikit":        ["MachineLearning", "ScikitLearn"],
    "model":         ["MachineLearning"],
    "train":         ["MLOps", "MachineLearning"],
    "cluster":       ["UnsupervisedML", "Clustering"],
    "anomaly":       ["AnomalyDetection", "MachineLearning"],
    "forecast":      ["Forecasting", "TimeSeries"],
    "recommend":     ["RecommenderSystems", "MachineLearning"],

    # Data science
    "data":          ["DataScience"],
    "pandas":        ["DataScience", "Pandas"],
    "csv":           ["DataAnalysis", "DataScience"],
    "correlation":   ["DataScience", "Statistics"],
    "pipeline":      ["DataEngineering"],
    "visualiz":      ["DataVisualization"],

    # Developer tools
    "github":        ["GitHub", "DeveloperTools"],
    "git":           ["Git", "DeveloperTools"],
    "code":          ["DeveloperTools", "SoftwareEngineering"],
    "sql":           ["SQL", "DatabaseAI"],
    "api":           ["APIs", "DeveloperTools"],
    "test":          ["Testing", "DeveloperTools"],
    "log":           ["DevOps", "Monitoring"],

    # UI / app / web
    "react":         ["React", "WebDevelopment"],
    "next":          ["NextJS", "WebDevelopment"],
    "web":           ["WebDevelopment"],
    "game":          ["GameDev", "Python"],
    "cli":           ["CLI"],
    "scraper":       ["WebScraping"],
    "automation":    ["Automation", "Productivity"],

    # Science / health
    "plant":         ["AgriTech", "ComputerVision"],
    "math":          ["MathAI", "Education"],
    "chess":         ["GameAI", "Strategy"],
    "stock":         ["FinTech", "SentimentAnalysis"],
    "arxiv":         ["ResearchAI", "AcademicAI"],
}


# ── Post templates ────────────────────────────────────────────────────────────
UPDATE_OPENINGS = [
    "Day {day} of building in public with AI.",
    "Day {day} on the AI grind — shipped some real improvements today.",
    "Another day, another meaningful update to my AI project.",
    "Build-in-public update — Day {day}.",
    "Pushing consistent updates. Day {day} in the books.",
    "Day {day}: small but satisfying progress on my open-source AI project.",
]

NEW_PROJECT_OPENINGS = [
    "🚀 Shipped a brand-new open-source AI project today.",
    "Just pushed a new AI project to GitHub — built this from scratch.",
    "New day, new AI project. Here's what I built today:",
    "Open-sourcing another AI experiment — this one's a good one.",
    "Day {day} of building AI in public. New project just dropped.",
    "Building AI tools daily. Here's today's release:",
]

CLOSERS = [
    "Star the repo if it's useful — building daily, sharing publicly. 🛠️",
    "More AI projects dropping daily. Follow along if you're curious.",
    "Fork it, break it, build something cooler on top. Open source ✨",
    "New project dropping every day. Stay tuned.",
    "Feedback welcome — what would you add to this?",
    "Part of my daily build-in-public challenge. More tomorrow. 💪",
]


# ── Helpers ──────────────────────────────────────────────────────────────────
def _pick_hashtags(blob: str, count: int = 10) -> list:
    """Return a deduped, shuffled hashtag list relevant to the blob."""
    tags = set(CORE_HASHTAGS)
    low  = blob.lower()
    for keyword, ts in TOPIC_HASHTAGS.items():
        if keyword in low:
            tags.update(ts)
    # Always cap extras randomly so posts don't all look the same
    extras = [t for t in tags if t not in CORE_HASHTAGS]
    random.shuffle(extras)
    final = CORE_HASHTAGS + extras
    return final[:count]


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


def _clean_name(name: str) -> str:
    """Convert kebab-case repo name to Title Case."""
    return " ".join(w.capitalize() for w in name.replace("-", " ").replace("_", " ").split())


# ── Generators ───────────────────────────────────────────────────────────────
def generate_update_post(meta: dict, day_number: int) -> str:
    name    = _clean_name(meta["name"])
    commits = (meta.get("commits") or [])[:5]
    url     = _github_url(meta.get("remote_url"))
    desc    = meta.get("description", "")

    opening = random.choice(UPDATE_OPENINGS).format(day=day_number)
    parts   = [opening, ""]

    if desc:
        parts.append(f"Working on: {name}")
        parts.append(f"{desc[:180]}")
    else:
        parts.append(f"Today's updates to {name}:")

    parts.append("")
    parts.append("What changed:")
    for c in commits:
        parts.append(f"▸ {_format_commit(c['subject'])}")
    parts.append("")

    if url:
        parts.append(f"👉 {url}")
        parts.append("")
    parts.append(random.choice(CLOSERS))
    parts.append("")

    blob = " ".join([meta["name"], desc] + [c["subject"] for c in commits])
    parts.append(" ".join(f"#{t}" for t in _pick_hashtags(blob, count=10)))
    return "\n".join(parts)


def generate_new_project_post(meta: dict, day_number: int = 0) -> str:
    raw_name = meta["name"]
    name     = _clean_name(raw_name)
    desc     = meta.get("description", "")
    langs    = meta.get("languages", [])
    url      = _github_url(meta.get("remote_url"))

    opening = random.choice(NEW_PROJECT_OPENINGS).format(day=day_number or "?")
    parts   = [opening, ""]
    parts.append(f"📦 {name}")

    if desc:
        parts.append("")
        # Wrap long descriptions to keep post readable
        if len(desc) > 220:
            desc = desc[:217].rstrip() + "..."
        parts.append(desc)

    if langs:
        parts.append("")
        parts.append(f"🛠 Built with: {' · '.join(langs)}")

    parts.append("")
    if url:
        parts.append(f"🔗 {url}")
        parts.append("")

    parts.append(random.choice(CLOSERS))
    parts.append("")

    blob = f"{raw_name} {desc} {' '.join(langs)}"
    parts.append(" ".join(f"#{t}" for t in _pick_hashtags(blob, count=10)))
    return "\n".join(parts)
