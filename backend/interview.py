"""Local writing cues, not semantic grading. Never persist answer text."""
import re

RUBRICS = {
    "hr": [
        ("Conflict", r"disagree\w*|conflict|debate\w*|dispute\w*|different views",
         "What did the two sides each want, and why?"),
        ("Personal action", r"i (?:asked|proposed|ran|led|suggested|listened|organized|compared|met|scheduled|facilitated|built|tested)",
         "Describe one specific step you took to resolve the disagreement."),
        ("Resolution", r"agreed|resolved|consensus|settled|compromise\w*|decided",
         "Explain the decision and how the team reached it."),
        ("Impact", r"saved|improved|reduced|delivered|shipped|increased|learned|met the deadline",
         "What changed after the decision? Include an observable outcome or lesson.")
    ],
    "technical": [
        ("Reproduction", r"reproduc\w*|trigger\w*|failing (?:input|case|test)",
         "Give the smallest input or sequence that reproduced the failure."),
        ("Cause", r"because|caused by|root cause|due to|traced .{1,40} to",
         "Explain the underlying cause and the evidence that confirmed it."),
        ("Fix", r"fixed|changed|replaced|patched|corrected|updated|removed",
         "Name the change you made and explain why it works."),
        ("Verification", r"regression|verified|retested|tests? passed|added a test",
         "Describe a regression test that failed before the fix and passed afterward.")
    ]
}


def review(item, answer):
    normalized = " ".join(answer.lower().split())
    detected, suggestions = [], []
    for label, pattern, tip in RUBRICS[item]:
        if re.search(r"\b(?:" + pattern + r")\b", normalized):
            detected.append(label)
        else:
            suggestions.append(tip)
    if not suggestions:
        suggestions.append("All cues appeared. Try a shorter version and explain one trade-off.")
    return {"words": len(normalized.split()), "detected": detected, "suggestions": suggestions}
