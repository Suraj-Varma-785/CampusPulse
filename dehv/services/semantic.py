"""
Refined Semantic Verification Engine for DEHV.
Implements genuine Premise-Hypothesis Natural Language Inference (NLI),
Domain-Calibrated Lexical Matching, and Disabled mode.
Lazy loads neural models; CPU-compatible, zero mandatory GPU requirement.
Explicitly identifies active engine and fallback status in verification reports.
"""

import os
import re
import hashlib
from typing import Dict, Tuple, Optional, Any, List
from dehv.models import BelnapState

# Category hypothesis templates for premise-hypothesis matching
CATEGORY_HYPOTHESIS_TEMPLATES = {
    'technical': 'The event objectives and planned activities consist of technical engineering, robotics, or hardware demonstrations.',
    'hackathon': 'The event objectives and planned activities consist of competitive software development, team coding, or prototyping challenges.',
    'cultural': 'The event objectives and planned activities consist of artistic, musical, theatrical, or dance performances.',
    'workshop': 'The event objectives and planned activities consist of guided practical training, technical tutorials, or hands-on programming exercises.',
    'seminar': 'The event objectives and planned activities consist of academic research talks, lectures, or scholarly discussions.',
    'sports': 'The event objectives and planned activities consist of competitive athletic games, badminton matches, or physical sports tournaments.'
}

# Domain-calibrated category keywords and counter-indicators
CATEGORY_LEXICAL_RULES = {
    'technical': {
        'positive': ['technical', 'robotics', 'engineering', 'hardware', 'embedded', 'iot', 'electronics', 'autonomous', 'drone', 'ai', 'machine learning', 'cybersecurity', 'algorithm'],
        'counter': ['dance', 'music', 'badminton', 'singing', 'theatre', 'cricket', 'drama']
    },
    'hackathon': {
        'positive': ['hackathon', 'coding sprint', 'prototype', 'software development', 'buildathon', 'developer challenge', 'programming marathon', 'full stack'],
        'counter': ['badminton', 'football', 'cricket', 'dance performance', 'theatre']
    },
    'cultural': {
        'positive': ['cultural', 'dance', 'music', 'theatre', 'singing', 'art', 'drama', 'band', 'folk', 'classical', 'literary', 'poetry', 'fashion show'],
        'counter': ['coding sprint', 'robotics challenge', 'badminton tournament', 'cricket match']
    },
    'workshop': {
        'positive': ['workshop', 'hands-on', 'tutorial', 'practical training', 'bootcamp', 'skill development', 'lab session', 'interactive session'],
        'counter': ['badminton', 'tournament', 'concert', 'cricket']
    },
    'seminar': {
        'positive': ['seminar', 'symposium', 'keynote', 'lecture', 'talk', 'colloquium', 'panel discussion', 'scholarly', 'paper presentation', 'research'],
        'counter': ['tournament', 'cricket', 'dance competition', 'hackathon']
    },
    'sports': {
        'positive': ['sports', 'badminton', 'cricket', 'football', 'tournament', 'athletic', 'championship', 'league', 'match', 'gymnasium', 'fitness'],
        'counter': ['coding', 'robotics symposium', 'lecture series', 'paper presentation']
    }
}


class RefinedSemanticVerifier:
    """
    Modular Semantic Verification Engine for DEHV.
    Supports:
      1. 'calibrated_lexical' (Default): Domain-calibrated lexical rule engine with negation & contradiction detection.
      2. 'genuine_nli': AutoTokenizer + AutoModelForSequenceClassification with paired (P, H) (lazy loaded).
      3. 'disabled': Semantic verification disabled.
    """

    def __init__(
        self,
        engine_type: str = "calibrated_lexical",
        model_name: Optional[str] = "typeform/distilbert-base-uncased-mnli",
        device: str = "cpu"
    ):
        self.engine_type = engine_type
        self.model_name = model_name
        self.device = device
        self._cache: Dict[str, Dict[str, Any]] = {}
        self.is_available = True
        self.failure_reason = None
        self.method_id = "CalibratedLexical"

        self.tokenizer = None
        self.model = None

        if self.engine_type == "genuine_nli":
            self._attempt_init_nli()
        elif self.engine_type == "disabled":
            self.method_id = "Disabled"

    def _attempt_init_nli(self):
        """Lazy initialization of pretrained neural NLI pipeline."""
        try:
            from transformers import AutoTokenizer, AutoModelForSequenceClassification
            import torch
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            self.model = AutoModelForSequenceClassification.from_pretrained(self.model_name)
            self.model.to(self.device)
            self.model.eval()
            self.is_available = True
            self.method_id = f"GenuineNLI-{self.model_name.split('/')[-1]}"
        except Exception as e:
            self.is_available = False
            self.failure_reason = str(e)
            self.method_id = "GenuineNLI-Unavailable"

    def verify_premise_hypothesis(
        self,
        premise: str,
        category_slug: str,
        attached_records: Optional[List[str]] = None
    ) -> Tuple[BelnapState, float, Dict[str, Any]]:
        """
        Evaluates event proposal objectives & description against declared category.
        Returns: (BelnapState, confidence_score, metadata)
        """
        slug = (category_slug or '').lower().strip()
        cache_key = hashlib.sha256(
            f"{self.method_id}|{premise.strip()}|{slug}|{attached_records or ''}".encode()
        ).hexdigest()

        if cache_key in self._cache:
            entry = self._cache[cache_key]
            return entry["state"], entry["confidence"], entry["metadata"]

        metadata: Dict[str, Any] = {
            "engine": self.method_id,
            "category_slug": slug,
            "is_neural": (self.engine_type == "genuine_nli" and self.is_available)
        }

        if self.engine_type == "disabled":
            return BelnapState.UNKNOWN, 0.0, {**metadata, "reason": "Semantic verification is disabled."}

        if self.engine_type == "genuine_nli":
            if not self.is_available:
                # Graceful transparent notification when neural model cannot be loaded
                metadata["neural_error"] = self.failure_reason
                metadata["fallback_active"] = True
                metadata["engine"] = f"Fallback-Lexical ({self.failure_reason[:60]})"
                state, conf = self._lexical_evaluation(premise, slug)
                return state, conf, metadata
            else:
                state, conf, scores = self._evaluate_genuine_nli(premise, slug)
                metadata["nli_scores"] = scores
                # Check attached records for external conflict
                if attached_records and state == BelnapState.TRUE:
                    for rec in attached_records:
                        r_low = rec.lower()
                        if "agenda specifies" in r_low or "scheduled for" in r_low:
                            rule = CATEGORY_LEXICAL_RULES.get(slug, {})
                            if any(c in r_low for c in rule.get('counter', [])):
                                state = BelnapState.CONFLICTING
                                metadata["external_conflict"] = rec
                return state, conf, metadata

        # Default: Domain-calibrated lexical evaluation
        state, conf = self._lexical_evaluation(premise, slug)

        # Check attached records for conflict
        if attached_records:
            rule = CATEGORY_LEXICAL_RULES.get(slug, {})
            for rec in attached_records:
                r_low = rec.lower()
                if any(c in r_low for c in rule.get('counter', [])):
                    if state == BelnapState.TRUE:
                        state = BelnapState.CONFLICTING
                        metadata["external_conflict"] = rec

        result = (state, conf, metadata)
        self._cache[cache_key] = {"state": state, "confidence": conf, "metadata": metadata}
        return result

    def _lexical_evaluation(self, premise: str, category_slug: str) -> Tuple[BelnapState, float]:
        text = premise.lower()
        rule = CATEGORY_LEXICAL_RULES.get(category_slug)
        if not rule:
            # Unknown category slug
            return BelnapState.UNKNOWN, 0.50

        pos_matches = [w for w in rule['positive'] if re.search(r'\b' + re.escape(w) + r'\b', text)]
        neg_matches = [w for w in rule['counter'] if re.search(r'\b' + re.escape(w) + r'\b', text)]

        has_pos = len(pos_matches) > 0
        has_neg = len(neg_matches) > 0

        # Check for explicit negation in text: e.g. "not a technical event", "no coding"
        negation_detected = bool(re.search(r'\b(?:not|no|neither|never)\s+(?:a\s+)?' + re.escape(category_slug), text))

        if has_pos and has_neg:
            return BelnapState.CONFLICTING, 0.75
        if negation_detected:
            return BelnapState.FALSE, 0.85
        if has_pos and not has_neg:
            confidence = min(0.95, 0.65 + 0.10 * len(pos_matches))
            return BelnapState.TRUE, confidence
        if has_neg and not has_pos:
            return BelnapState.FALSE, 0.80

        # Neither positive nor counter words found
        return BelnapState.UNKNOWN, 0.50

    def _evaluate_genuine_nli(self, premise: str, category_slug: str) -> Tuple[BelnapState, float, Dict[str, float]]:
        import torch
        hypothesis = CATEGORY_HYPOTHESIS_TEMPLATES.get(
            category_slug, f"The event objectives and activities belong to the {category_slug} category."
        )
        inputs = self.tokenizer(premise, hypothesis, truncation=True, max_length=256, return_tensors="pt")
        inputs = {k: v.to(self.device) for k, v in inputs.items()}

        with torch.no_grad():
            outputs = self.model(**inputs)
            probs = torch.softmax(outputs.logits, dim=-1)[0].cpu().tolist()

        # Map labels
        id2label = {i: str(lbl).upper() for i, lbl in self.model.config.id2label.items()}
        scores = {id2label.get(i, f"LABEL_{i}"): float(probs[i]) for i in range(len(probs))}

        p_entail = scores.get("ENTAILMENT", 0.0)
        p_contra = scores.get("CONTRADICTION", 0.0)
        p_neutral = scores.get("NEUTRAL", 0.0)

        if p_entail > 0.50:
            return BelnapState.TRUE, p_entail, scores
        if p_contra > 0.50:
            return BelnapState.FALSE, p_contra, scores
        if abs(p_entail - p_contra) < 0.20 and (p_entail > 0.30 or p_contra > 0.30):
            return BelnapState.CONFLICTING, max(p_entail, p_contra), scores

        return BelnapState.UNKNOWN, p_neutral, scores
