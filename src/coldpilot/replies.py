"""Cold email reply intent classifier with automatic opt-out suppression triggers."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Dict, List, Tuple


INTENT_RULES: Dict[str, Tuple[List[str], bool, str]] = {
    "unsubscribe": (
        [r"\bunsubscribe\b", r"\bremove me\b", r"\bstop emailing\b", r"\bopt out\b", r"\btake me off\b", r"\bdo not contact\b"],
        True,
        "Suppress immediately and send no further follow-ups.",
    ),
    "bounce": (
        [r"\baddress not found\b", r"\bdelivery (?:has )?failed\b", r"\bundeliverable\b", r"\buser unknown\b", r"\b550\b", r"\bmailbox full\b"],
        True,
        "Add to suppression list to protect sender domain reputation.",
    ),
    "out_of_office": (
        [r"\bout of (?:the )?office\b", r"\bon vacation\b", r"\bauto[- ]?reply\b", r"\baway from my desk\b", r"\breturn(?:ing)? on\b"],
        False,
        "Pause sequence and resume after the stated return date.",
    ),
    "referral": (
        [r"\bwrong person\b", r"\breach out to\b", r"\bcc[' ]?ing\b", r"\bbetter person\b", r"\btalk to\b.{0,30}@", r"\bforward(?:ed|ing) this to\b"],
        False,
        "Thank the sender and personalize a warm note mentioning the referral.",
    ),
    "interested": (
        [r"\blooks interesting\b", r"\blet'?s chat\b", r"\bhappy to connect\b", r"\bsend (?:over |me )?(?:your|the)\b", r"\bnext week\b", r"\bworks for me\b", r"\bopen to\b", r"\bsounds good\b", r"\bbook a\b", r"\bschedule\b"],
        False,
        "Stop automated sequence immediately and reply manually within 2 hours.",
    ),
    "not_now": (
        [r"\bnot right now\b", r"\bnext quarter\b", r"\bcircle back\b", r"\bmaybe later\b", r"\bbusy right now\b", r"\bcheck back in\b", r"\bfull for this\b"],
        False,
        "Thank them politely and schedule a reminder for the requested timeframe.",
    ),
    "objection": (
        [r"\balready have\b", r"\bno budget\b", r"\bnot a priority\b", r"\bnot hiring\b", r"\bnot interested\b", r"\bno thanks\b"],
        False,
        "Acknowledge respectfully; stop sequence (suppress if 'not interested' or 'no thanks').",
    ),
}


@dataclass
class ReplyClassification:
    intent: str
    confidence: float
    matched_signals: List[str]
    auto_suppress: bool
    stop_sequence: bool
    recommended_action: str

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def classify_reply(text: str) -> ReplyClassification:
    """Classify a reply email into an actionable outreach intent."""
    lower = text.strip().lower()
    if not lower:
        return ReplyClassification("neutral", 0.0, [], False, False, "Review manually.")

    best_intent = "neutral"
    best_hits: List[str] = []
    # Precedence order ensures unsubscribe/bounce are never shadowed by polite words
    for intent in ("unsubscribe", "bounce", "out_of_office", "referral", "interested", "not_now", "objection"):
        patterns, _suppress, _action = INTENT_RULES[intent]
        hits = [pat for pat in patterns if re.search(pat, lower)]
        if hits:
            best_intent = intent
            best_hits = hits
            break

    if best_intent == "neutral":
        return ReplyClassification(
            intent="neutral",
            confidence=0.45,
            matched_signals=[],
            auto_suppress=False,
            stop_sequence=True,
            recommended_action="Pause automation and read manually before responding.",
        )

    _patterns, auto_suppress, action = INTENT_RULES[best_intent]
    # Hard "not interested" also triggers opt-out hygiene conservatively
    if best_intent == "objection" and re.search(r"\bnot interested\b", lower):
        auto_suppress = True
    confidence = min(0.98, 0.72 + 0.09 * len(best_hits))
    return ReplyClassification(
        intent=best_intent,
        confidence=round(confidence, 2),
        matched_signals=best_hits,
        auto_suppress=auto_suppress,
        stop_sequence=(best_intent != "out_of_office"),
        recommended_action=action,
    )
