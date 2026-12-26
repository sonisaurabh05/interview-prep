"""Rule-based answer evaluation.

It measures what can be counted: concepts mentioned, length, structure, filler and hedging
words. It cannot tell whether a statement is true, so technical accuracy is always reported
as "not assessed" rather than given an invented score.
"""
import re
from dataclasses import asdict, dataclass, field

from app.services.text_match import count_any


@dataclass(frozen=True)
class AnswerContext:
    question: str
    category: str
    answer: str
    concepts: list[str] = field(default_factory=list)


@dataclass
class Dimension:
    key: str
    label: str
    score: int | None  # None means "not assessed", never zero
    summary: str


@dataclass
class Evaluation:
    method: str
    score: int
    dimensions: list[Dimension]
    strengths: list[str]
    improvements: list[str]
    concepts_covered: list[str] = field(default_factory=list)
    concepts_missed: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


FILLERS = ["um", "uh", "basically", "literally", "you know", "kind of", "sort of", "stuff", "and so on"]
HEDGES = ["maybe", "i guess", "i think", "probably", "not sure", "i don't know", "perhaps", "possibly", "hopefully"]
CONNECTIVES = [
    "first", "second", "then", "next", "finally", "because", "therefore", "however", "for example",
    "as a result", "in contrast", "while", "so that", "which means", "on the other hand", "after that",
]
EXAMPLES = ["for example", "for instance", "such as", "e.g.", "in my last", "in my previous", "at my"]
STAR = {
    "Situation": ["when i", "while", "at my", "at the time", "in my", "our team", "we were", "there was", "last year", "during"],
    "Task": ["my role", "my job", "responsible", "needed to", "had to", "goal", "my task", "asked to", "deadline"],
    "Action": ["i decided", "i built", "i spoke", "i asked", "i wrote", "i set up", "i proposed", "i led", "i created",
               "i organised", "i organized", "i explained", "i started", "i made", "i suggested", "i worked", "so i", "i then"],
    "Result": ["as a result", "in the end", "eventually", "which led", "reduced", "increased", "improved", "saved",
               "learned", "learnt", "outcome", "result", "finished", "delivered", "shipped"],
}
WEIGHTS = {"concepts": 45, "content": 20, "structure": 15, "clarity": 12, "confidence": 8}
WEIGHTS_WITHOUT_CONCEPTS = {"content": 35, "structure": 35, "clarity": 18, "confidence": 12}
FULL_LENGTH = 90  # words, roughly 40 seconds of speech


def _clamp(value: float) -> int:
    return round(max(0, min(100, value)))


class RuleBasedEvaluator:
    name = "rule_based"

    def evaluate_answer(self, context: AnswerContext) -> Evaluation:
        text = context.answer.strip()
        lower = text.lower().replace("’", "'")
        words = [w for w in re.findall(r"[a-z0-9'+#/.-]+", lower) if re.search(r"[a-z0-9]", w)]
        sentences = [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
        n = len(words)
        # A two-word answer has no fillers or long sentences, but that does not make it clear.
        substance = min(1.0, n / 40)

        dimensions: list[Dimension] = []
        covered: list[str] = []
        missed: list[str] = []

        if context.concepts:
            for concept in context.concepts:
                terms = concept.split("|")
                (covered if count_any(lower, terms) else missed).append(terms[0])
            # Three quarters of the concepts earns full marks: no answer needs every one.
            score = _clamp(100 * len(covered) / (0.75 * len(context.concepts)))
            dimensions.append(Dimension("concepts", "Concept coverage", score,
                                        f"Mentions {len(covered)} of {len(context.concepts)} key concepts."))

        dimensions += [
            self._content(lower, words, n),
            self._structure(context.category, text, lower, sentences, substance),
            self._clarity(lower, sentences, n, substance),
            self._confidence(lower, n, substance),
        ]

        weights = WEIGHTS if context.concepts else WEIGHTS_WITHOUT_CONCEPTS
        total = sum(weights[d.key] * d.score for d in dimensions) / 100
        if context.concepts:
            # Good style on the wrong subject is not a good answer, so style counts for
            # less when few of the key concepts come up.
            coverage = dimensions[0].score
            style = total - weights["concepts"] * coverage / 100
            total -= style * 0.7 * (1 - coverage / 100)
        overall = _clamp(total)

        if context.concepts:
            dimensions.insert(0, Dimension(
                "technical_accuracy", "Technical accuracy", None,
                "Not assessed. Checking whether an answer is correct needs an AI provider or a human reviewer.",
            ))
        strengths, improvements = self._feedback(dimensions, missed, n)
        return Evaluation(self.name, overall, dimensions, strengths, improvements, covered, missed)

    @staticmethod
    def _content(lower: str, words: list[str], n: int) -> Dimension:
        has_number = re.search(r"\d", lower) is not None
        has_example = count_any(lower, EXAMPLES) > 0
        score = 60 * min(1, n / FULL_LENGTH) + (20 * has_number + 20 * has_example) * min(1, n / 40)
        if n >= 30 and len(set(words)) / n < 0.35:
            score /= 2
        details = [f"{n} words", "includes an example" if has_example else "no example",
                   "includes a specific figure" if has_number else "no specific figures"]
        return Dimension("content", "Content depth", _clamp(score), ", ".join(details).capitalize() + ".")

    @staticmethod
    def _structure(category: str, text: str, lower: str, sentences: list[str], substance: float) -> Dimension:
        if category == "behavioral":
            present = [part for part, cues in STAR.items() if count_any(lower, cues)]
            absent = [part for part in STAR if part not in present]
            summary = "Covers all four STAR parts." if not absent else f"STAR parts not detected: {', '.join(absent)}."
            return Dimension("structure", "Answer structure", _clamp(25 * len(present) * substance), summary)
        links = count_any(lower, CONNECTIVES)
        listed = re.search(r"^[ \t]*(?:[-*•]|\d{1,3}[.)])\s", text, re.MULTILINE) is not None
        score = 40 * min(1, len(sentences) / 3) + 20 * min(3, links + listed)
        summary = f"{len(sentences)} sentence{'s' * (len(sentences) != 1)}, {links} linking phrase{'s' * (links != 1)}."
        return Dimension("structure", "Answer structure", _clamp(score * substance), summary)

    @staticmethod
    def _clarity(lower: str, sentences: list[str], n: int, substance: float) -> Dimension:
        average = n / max(1, len(sentences))
        fillers = count_any(lower, FILLERS)
        penalty = max(0, average - 25) * 2.5 + 800 * fillers / max(n, 50)
        summary = f"{average:.0f} words per sentence, {fillers} filler word{'s' * (fillers != 1)}."
        return Dimension("clarity", "Clarity", _clamp((100 - penalty) * substance), summary)

    @staticmethod
    def _confidence(lower: str, n: int, substance: float) -> Dimension:
        hedges = count_any(lower, HEDGES)
        summary = "No hedging phrases." if not hedges else f"{hedges} hedging phrase{'s' * (hedges != 1)}, such as “I think” or “maybe”."
        return Dimension("confidence", "Confident wording",
                         _clamp((100 - 1000 * hedges / max(n, 50)) * substance), summary)

    @staticmethod
    def _feedback(dimensions: list[Dimension], missed: list[str], n: int) -> tuple[list[str], list[str]]:
        score = {d.key: d.score for d in dimensions}
        strengths = [f"{d.label}: {d.summary}" for d in dimensions if d.score is not None and d.score >= 75]
        improvements = []
        if n < 40:
            improvements.append("Your answer is very short. Aim for at least 60 to 90 seconds of speech, about 150 words.")
        if missed and score["concepts"] < 100:
            improvements.append(f"Consider covering: {', '.join(missed[:4])}.")
        if score["structure"] < 60:
            improvements.append("Give the answer a clear shape: state your main point, explain it, then conclude."
                                if "concepts" in score else
                                "Structure it as a story: the situation, your task, what you did and what came of it.")
        if score["content"] < 60 and n >= 40:
            improvements.append("Add a concrete example with a specific figure or outcome.")
        if score["clarity"] < 60 and n >= 40:
            improvements.append("Use shorter sentences and drop filler words.")
        if score["confidence"] < 60 and n >= 40:
            improvements.append("Replace hedging such as “I think” with direct statements.")
        return strengths, improvements
