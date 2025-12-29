import json
from pathlib import Path
from datetime import datetime

from llm.gemini_client import GeminiClient

DATA_FILE = Path("progress.json")
llm_client = GeminiClient()

def process_feedback_unified(text: str) -> dict:
    """
    Duygu, Ciddiyet ve Koordinatör kararını TEK BİR LLM çağrısında birleştirir.
    Quota tasarrufu sağlar.
    """
    prompt = f"""
Analyze feedback: "{text}"
Roles: AI Coach & Coordinator.
IMPORTANT: All 'reason' fields MUST be in TURKISH (TÜRKÇE).
Output ONLY JSON:
{{
  "emotion": {{ "emotion": "pos|neg|neu", "polarity": float }},
  "severity": {{ "severity": "low|med|high", "reason": "str" }},
  "decision": {{ "decision": "inc|dec|keep", "multiplier": float, "reason": "str" }}
}}
"""
    try:
        raw = llm_client.generate(prompt)
        cleaned = raw.replace("```json", "").replace("```", "").strip()
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        return json.loads(cleaned[start:end + 1])
    except Exception as e:
        print(f"Unified Feedback Error: {e}")
        return {
            "emotion": {"emotion": "neutral", "polarity": 0.0},
            "severity": {"severity": "low", "reason": "Analiz hatası oluştu."},
            "decision": {"decision": "keep", "multiplier": 1.0, "reason": "Hata nedeniyle plan korundu."}
        }

def collect_feedback(text: str) -> dict:
    """
    Geri bildirim alır, birleşik analiz yapar ve kaydeder.
    """
    if not text or not text.strip():
        return {
            "emotion": {"emotion": "neutral", "polarity": 0.0},
            "severity": {"severity": "low", "reason": "Boş girdi"},
            "decision": {"decision": "keep", "multiplier": 1.0, "reason": "Boş girdi"}
        }

    # TEK ÇAĞRI
    result = process_feedback_unified(text)

    record = {
        "type": "feedback",
        "text": text,
        "emotion": result["emotion"],
        "severity": result["severity"],
        "decision": result["decision"],
        "timestamp": datetime.now().isoformat()
    }

    if not DATA_FILE.exists():
        DATA_FILE.write_text("[]", encoding="utf-8")

    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        data.append(record)
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

    return result

