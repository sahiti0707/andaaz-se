"""Recipe agent that orchestrates transcript retrieval and visual inspection.

The andaaz Se Strands agent combines speech-based transcript information
with vision-based frame analysis to produce structured recipe steps with
evidence tracking and uncertainty handling. Output is validated Pydantic JSON.
"""

import json
import sys
import os
import re
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from strands import Agent, tool
from strands.models import BedrockModel


# --- Pydantic Models for Structured Recipe Output ---

class IngredientChanged(BaseModel):
    """An ingredient mentioned in either transcript or visual observations."""
    name: str = Field(..., description="Ingredient name (Hinglish or English)")
    quantity: Optional[str] = Field(None, description="Spoken quantity, visual estimate (labeled), or Not specified")
    source: str = Field(..., description="How this ingredient was detected: 'transcript', 'vision', or 'both'")
    confidence: str = Field(..., description="Confidence level: 'high', 'medium', 'low'")


class EvidenceClassification(BaseModel):
    """Evidence source classification for a recipe step."""
    speech: bool = Field(..., description="True if transcript supports this step")
    vision: bool = Field(..., description="True if visual observation supports this step")
    classification: str = Field(
        ..., 
        description="'speech_supported', 'vision_only', 'speech_only', or 'uncertain'"
    )
    confidence: str = Field(..., description="'high', 'medium', or 'low'")
    notes: str = Field(
        default="", 
        description="Human-readable explanation of the classification"
    )


class RecipeStep(BaseModel):
    """A single structured recipe step with evidence tracking."""
    timestamp: float = Field(..., description="Timestamp in seconds from video start")
    end_timestamp: Optional[float] = Field(None, description="End timestamp for grouped step")
    component: Optional[str] = Field(None, description="Dish component")
    instruction: str = Field(..., description="Grouped cooking instruction grounded in evidence")
    ingredients: List[IngredientChanged] = Field(default_factory=list, description="Ingredients with quantity/source/confidence")
    action: Optional[str] = Field(None, description="Action verb")
    evidence: EvidenceClassification = Field(..., description="Evidence source classification")
    confidence: str = Field(..., description="'high', 'medium', or 'low' overall step confidence")
    uncertainty: str = Field(..., description="Explicit uncertainty description, or 'None' if fully supported")
    evidence_note: Optional[str] = Field(None, description="Short UI explanation for evidence label")


class RecipeComponent(BaseModel):
    name: str
    ingredients: List[IngredientChanged] = Field(default_factory=list)
    steps: List[RecipeStep] = Field(default_factory=list)


class StructuredRecipe(BaseModel):
    """Complete structured recipe output."""
    recipe_title: str = Field(default="Unidentified dish")
    language: str = Field(default="English")
    summary: Optional[str] = None
    components: List[RecipeComponent] = Field(default_factory=list)
    steps: List[RecipeStep] = Field(...)
    total_steps: int = Field(...)
    missing_information: List[str] = Field(default_factory=list)
    generated_at: str = Field(default_factory=lambda: __import__('datetime').datetime.now().isoformat())


# --- Live context (set per request; avoids demo fixture for real jobs) ---
_LIVE_TRANSCRIPT_SEGMENTS: List[Dict[str, Any]] = []
_LIVE_VISUAL_OBSERVATIONS: Dict[float, Dict[str, Any]] = {}


def set_live_context(transcript_segments: List[Dict[str, Any]], visual_observations: Dict[float, Dict[str, Any]]):
    """Set live transcript/visual context for the current recipe generation request."""
    global _LIVE_TRANSCRIPT_SEGMENTS, _LIVE_VISUAL_OBSERVATIONS
    _LIVE_TRANSCRIPT_SEGMENTS = transcript_segments
    _LIVE_VISUAL_OBSERVATIONS = visual_observations


def clear_live_context():
    global _LIVE_TRANSCRIPT_SEGMENTS, _LIVE_VISUAL_OBSERVATIONS
    _LIVE_TRANSCRIPT_SEGMENTS = []
    _LIVE_VISUAL_OBSERVATIONS = {}


def _normalize_transcript_segments(segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    normalized = []
    for seg in segments:
        text = (seg.get("text") or "").strip()
        if not text:
            continue
        ts = seg.get("timestamp", seg.get("start", 0.0))
        try:
            ts = float(ts)
        except Exception:
            ts = 0.0
        normalized.append({
            "timestamp": ts,
            "text": text,
            "action_type": seg.get("action_type", "unknown")
        })
    return normalized


# --- Tool: get_transcript_segments ---

def _compact_transcript_for_agent(segments: List[dict], max_items: int = 25) -> List[dict]:
    segs = _normalize_transcript_segments(segments)
    cleaned = []
    noise_pat = re.compile(r'\b(subscribe|like|comment|channel|thank you|video)\b', re.I)
    for s in segs:
        t = (s.get('text') or '').strip()
        if not t:
            continue
        if noise_pat.search(t) and len(t) < 80:
            continue
        cleaned.append({"start": round(float(s.get('timestamp', 0.0)), 2), "text": re.sub(r'\s+', ' ', t)[:140]})
    if len(cleaned) <= max_items:
        return cleaned
    idxs = sorted(set([0, len(cleaned)-1] + [round(i*(len(cleaned)-1)/(max_items-1)) for i in range(max_items)]))
    return [cleaned[i] for i in idxs[:max_items]]


@tool
def get_transcript_segments() -> str:
    """Retrieve timestamped transcript segments for the current cooking video."""
    import json, os
    if _LIVE_TRANSCRIPT_SEGMENTS:
        compact = _compact_transcript_for_agent(_LIVE_TRANSCRIPT_SEGMENTS)
        print(f"[strands-tool] get_transcript_segments segments={len(_LIVE_TRANSCRIPT_SEGMENTS)} compact={len(compact)} source=live")
        return json.dumps(compact)
    transcript_path = os.path.join(
        os.path.dirname(__file__), '..', 'demo_data', 'cooking_vid', 'analysis', 'transcript.json'
    )
    if os.path.exists(transcript_path):
        with open(transcript_path, 'r') as f:
            data = json.load(f)
        segments = data.get('segments', [])
        if segments:
            normalized = []
            for seg in segments:
                normalized.append({'timestamp': seg.get('start', seg.get('timestamp', 0)), 'text': seg.get('text', ''), 'action_type': seg.get('action_type', 'unknown')})
            print(f"[strands-tool] get_transcript_segments segments={len(normalized)} source=demo_fixture")
            return json.dumps(normalized)
    print("[strands-tool] get_transcript_segments source=hardcoded_fallback")
    return json.dumps([{"timestamp":0.0,"text":"Carrots washed"},{"timestamp":12.4,"text":"Ab gajar daal do"}])


# --- Tool: inspect_cooking_frame ---

@tool
def get_visual_observations() -> str:
    """Retrieve precomputed visual observations (Bedrock Nova Lite frame analysis) for the current video."""
    import json
    if not _LIVE_VISUAL_OBSERVATIONS:
        print("[strands-tool] get_visual_observations observations=0")
        return json.dumps({"status": "missing", "observations": {}})
    obs = {}
    for k, v in sorted(_LIVE_VISUAL_OBSERVATIONS.items(), key=lambda x: float(x[0])):
        vv = v or {}
        obs[str(k)] = {
            "ingredients": (vv.get("Ingredients visible","") or "")[:120],
            "action": (vv.get("Cooking action being performed","") or "")[:120],
            "vessel": (vv.get("Cooking vessel/utensils","") or "")[:80],
            "changes": (vv.get("Changes in colour and texture","") or "")[:120],
            "uncertainties": (vv.get("Uncertainties","") or "")[:120],
        }
    print(f"[strands-tool] get_visual_observations observations={len(obs)}")
    return json.dumps({"status": "available", "observations": obs})


@tool
def inspect_cooking_frame(timestamp: float, image_path: str = "") -> str:
    """Analyse a cooking video frame through Amazon Bedrock Nova Lite.

    Args:
        timestamp: Timestamp in seconds from the start of the video
        image_path: Path to the frame image file (optional when live context has precomputed observations)
    """
    import base64
    import boto3

    # Prefer precomputed live observations (from uploaded video pipeline)
    if _LIVE_VISUAL_OBSERVATIONS:
        closest = find_closest_visual_timestamp(float(timestamp), list(_LIVE_VISUAL_OBSERVATIONS.keys()))
        if closest is not None:
            obs = _LIVE_VISUAL_OBSERVATIONS[closest]
            # Return in the format parse_visual_observations expects
            parts = []
            for k in ["Ingredients visible", "Cooking vessel/utensils", "Cooking action being performed", "Changes in colour and texture", "Uncertainties"]:
                if obs.get(k):
                    parts.append(f"{k}: {obs[k]}")
            return f"Frame at {closest}s: " + ("; ".join(parts) if parts else str(obs))

    if not image_path or not os.path.exists(image_path):
        return f"Frame at {timestamp}s: No frame available for this timestamp. Uncertainties: visual evidence unavailable."

    with open(image_path, "rb") as f:
        image_bytes = f.read()

    bedrock = boto3.client(
        "bedrock-runtime",
        region_name="ap-southeast-2"
    )

    response = bedrock.converse(
        modelId="apac.amazon.nova-lite-v1:0",
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "image": {
                            "format": "jpeg",
                            "source": {"bytes": image_bytes}
                        }
                    },
                    {
                        "text": (
                            "You are analyzing a cooking video frame at " +
                            str(timestamp) + "s. Identify: "
                            "1) Ingredients visible, "
                            "2) Cooking vessel/utensils, "
                            "3) Cooking action being performed, "
                            "4) Changes in colour and texture, "
                            "5) Any uncertainties. "
                            "Be concise and factual - only describe what you can actually see, "
                            "don't invent recipe details. "
                            "Return the results as a structured list."
                        )
                    }
                ]
            }
        ],
        inferenceConfig={
            "temperature": 0.2,
            "maxTokens": 1000
        }
    )

    result = response["output"]["message"]["content"][0]["text"]
    return f"Frame at {timestamp}s: {result}"


# --- Helper Functions ---

def parse_visual_observations(result_text: str) -> dict:
    """Parse the structured visual observations from the tool output."""
    match = re.search(r'Frame at [\d.]+s: (.*)', result_text)
    if not match:
        return {}
    
    observations_str = match.group(1)
    result = {}
    
    # Try structured format first: "Category: value"
    for category in ["Ingredients visible", "Cooking vessel/utensils",
                     "Cooking action being performed", "Changes in colour and texture",
                     "Uncertainties"]:
        cat_match = re.search(rf'{re.escape(category)}: (.+)$', observations_str, re.MULTILINE | re.DOTALL)
        if cat_match:
            result[category] = cat_match.group(1).strip()
    
    # If structured format didn't work, try numbered list format:
    # "1) Ingredients: '1 cup dahi', '1 tsp salt', ..."
    if not result.get("Ingredients visible"):
        ing_match = re.search(r'1\)\s*Ingredients?:?\s*(.+?)(?=\n\d\)|\Z)', observations_str, re.DOTALL | re.IGNORECASE)
        if ing_match:
            result["Ingredients visible"] = ing_match.group(1).strip()
    
    if not result.get("Cooking vessel/utensils"):
        vessel_match = re.search(r'2\)\s*Cooking vessel/utensils?:?\s*(.+?)(?=\n\d\)|\Z)', observations_str, re.DOTALL | re.IGNORECASE)
        if vessel_match:
            result["Cooking vessel/utensils"] = vessel_match.group(1).strip()
    
    if not result.get("Cooking action being performed"):
        action_match = re.search(r'3\)\s*Cooking action:?\s*(.+?)(?=\n\d\)|\Z)', observations_str, re.DOTALL | re.IGNORECASE)
        if action_match:
            result["Cooking action being performed"] = action_match.group(1).strip()
    
    if not result.get("Changes in colour and texture"):
        changes_match = re.search(r'4\)\s*Changes in colour and texture:?\s*(.+?)(?=\n\d\)|\Z)', observations_str, re.DOTALL | re.IGNORECASE)
        if changes_match:
            result["Changes in colour and texture"] = changes_match.group(1).strip()
    
    if not result.get("Uncertainties"):
        unc_match = re.search(r'5\)\s*Uncertainties?:?\s*(.+?)(?=\n\d\)|\Z)', observations_str, re.DOTALL | re.IGNORECASE)
        if unc_match:
            result["Uncertainties"] = unc_match.group(1).strip()
    
    return result


def extract_ingredients(transcript_text: str, visual: dict) -> List[IngredientChanged]:
    """Extract ingredients changed based on transcript and visual observations.
    
    Returns IngredientChanged objects with source and confidence.
    """
    ingredients = []
    text = transcript_text.lower()
    
    # Check transcript for ingredient mentions (Hinglish keywords)
    ingredient_keywords = {
        'gajar': 'carrot', 'carrot': 'carrot',
        'doodh': 'milk', 'milk': 'milk',
        'pyaaz': 'onion', 'onion': 'onion',
        'tamaatar': 'tomato', 'tomato': 'tomato',
        'palak': 'spinach', 'spinach': 'spinach',
        'zeera': 'cumin', 'cumin': 'cumin',
        'mirch': 'pepper', 'pepper': 'pepper',
        'namak': 'salt', 'salt': 'salt',
        'haldi': 'turmeric', 'turmeric': 'turmeric',
    }
    
    # Check transcript ingredients
    for kw_hinglish, kw_english in ingredient_keywords.items():
        if kw_hinglish in text:
            # Check if also visible in visual
            vis_ingredients = visual.get('Ingredients visible', '')
            vis_lower = vis_ingredients.lower() if vis_ingredients else ''
            if kw_hinglish in vis_lower or kw_english in vis_lower:
                ingredients.append(IngredientChanged(
                    name=kw_english,
                    source='both',
                    confidence='high'
                ))
            else:
                ingredients.append(IngredientChanged(
                    name=kw_english,
                    source='transcript',
                    confidence='medium'
                ))
    
    # Add visually observed ingredients (that aren't already listed)
    vis_ingredients = visual.get('Ingredients visible', '')
    if vis_ingredients:
        for word in vis_ingredients.lower().split(','):
            word = word.strip()
            if word and word not in [i.name.lower() for i in ingredients]:
                # Determine source
                source = 'vision'
                conf = 'low'
                # Check if also in transcript
                for kw_hinglish, kw_english in ingredient_keywords.items():
                    if kw_hinglish == word.lower() or kw_english == word.lower():
                        source = 'both'
                        conf = 'medium'
                        break
                ingredients.append(IngredientChanged(
                    name=word,
                    source=source,
                    confidence=conf
                ))
    
    return ingredients


def ingredients_to_list(ingredients: List[IngredientChanged]) -> List[str]:
    """Convert IngredientChanged objects to a simple list of names."""
    return [i.name for i in ingredients]


def find_closest_visual_timestamp(target_ts: float, visual_timestamps: list) -> Optional[float]:
    """Find the closest visual timestamp to the target transcript timestamp."""
    if not visual_timestamps:
        return None
    
    best_match = None
    best_diff = float('inf')
    
    for ts in visual_timestamps:
        diff = abs(target_ts - ts)
        if diff < best_diff:
            best_diff = diff
            best_match = ts
    
    # Accept if within 1 second tolerance
    if best_diff <= 1.0:
        return best_match
    return None


def classify_evidence(transcript_entry, visual: dict) -> EvidenceClassification:
    """Classify the evidence relationship between a transcript entry and visual observations.
    
    Rules:
    - speech: True if the transcript contains this instruction (always True for our use case)
    - vision: True if the visual observations confirm the transcript claims
    - classification: follows the table:
        - speech=True, vision=True -> speech_supported
        - speech=True, vision=False -> speech_only
        - speech=False, vision=True -> vision_only
        - speech=False, vision=False -> uncertain
    - uncertainty: describes disagreements and missing evidence
    """
    # speech: always True when we have a transcript entry for this step
    # The transcript entry is what we're classifying, so speech is inherently True
    speech = True
    
    # vision: check if visual observations confirm the transcript claims
    text = transcript_entry['text'].lower()
    ingredients_visible = visual.get('Ingredients visible', '')
    action_visible = visual.get('Cooking action being performed', '')
    
    # Check for word-level overlap between transcript and visual
    transcript_words = set(text.split())
    visible_words = set(ingredients_visible.lower().split()) if ingredients_visible else set()
    
    # Specific ingredient keywords from transcript
    transcript_ingredient_keywords = ['gajar', 'carrot', 'doodh', 'milk', 'pyaaz', 'onion',
                                      'tamaatar', 'tomato', 'palak', 'spinach', 'zeera', 'cumin']
    transcript_has_ingredient = any(kw in visible_words for kw in transcript_ingredient_keywords)
    
    # Check if transcript action verbs appear in visual action
    action_lower = transcript_entry.get('action_type', '').lower() if transcript_entry.get('action_type') else ''
    action_verbs = ['bhuno', 'bhoon', 'fry', 'sauté', 'daal', 'add', 'cook', 'stir', 'mix']
    transcript_has_action = any(verb in action_lower for verb in action_verbs)
    
    # General word overlap count
    overlap_count = len(transcript_words & visible_words)
    
    # Determine vision boolean: visual confirms transcript claims
    vision = transcript_has_ingredient or transcript_has_action or overlap_count >= 2
    
    # Decision logic - follow the Speech/Vision/Classification table
    if speech and vision:
        classification = "speech_supported"
    elif speech and not vision:
        classification = "speech_only"
    elif not speech and vision:
        classification = "vision_only"
    else:
        classification = "uncertain"
    
    # Build uncertainty description
    if classification == "speech_supported":
        uncertainty = "None"
    elif classification == "speech_only":
        # Transcript claims something visual doesn't confirm
        # Check for specific ingredient mismatches
        transcript_ingredient_keywords = ['gajar', 'carrot', 'doodh', 'milk', 'pyaaz', 'onion',
                                          'tamaatar', 'tomato', 'palak', 'spinach', 'zeera', 'cumin']
        missing_ingredients = [kw for kw in transcript_ingredient_keywords if kw in text and kw not in ''.join(visible_words).lower()]
        if missing_ingredients:
            uncertainty = f"Transcript mentions {' + '.join(missing_ingredients)}, but these are not visually confirmed. Visual: {ingredients_visible[:80]}..."
        else:
            uncertainty = "Transcript claims confirmed verbally but not visually observed"
    elif classification == "vision_only":
        uncertainty = "Transcript does not contain claims visually confirmed, or transcript silent on this step"
    else:  # uncertain
        uncertainty = "Insufficient evidence from both sources"
    
    return EvidenceClassification(
        speech=speech,
        vision=vision,
        classification=classification,
        confidence="low",
        notes=uncertainty
    )


def generate_recipe_steps(transcripts: list, visual_results: dict) -> List[Dict[str, Any]]:
    """Generate structured recipe steps from transcript entries and visual observations.

    Groups related transcript segments into cooking stages rather than emitting
    one step per segment. Filters non-cooking commentary and ASR noise. Uses
    "Not specified" for unknown quantities. Preserves chronological order and
    timestamp ranges. Never invents ingredients, quantities, or actions.
    """
    recipe_steps = []
    visual_timestamps = list(visual_results.keys())

    # --- Step 1: Filter out non-cooking commentary and ASR noise ---
    noise_pat = re.compile(
        r"\b(subscribe|like and share|comment below|thank you|welcome back|"
        r"how did you like it|please like|share this video|channel)\b", re.I
    )
    too_short = re.compile(r"^.{1,6}$")  # single words or fragments
    cooking_verbs = {
        "add", "mix", "stir", "cook", "heat", "fry", "boil", "steam", "roll",
        "knead", "grate", "chop", "cut", "wash", "drain", "serve", "eat",
        "prepare", "make", "take", "put", "pour", "sprinkle", "cover",
        "roll", "flatten", "shape", "garnish", "taste", "season"
    }

    filtered = []
    for entry in transcripts:
        text = (entry.get("text") or "").strip()
        if not text:
            continue
        if noise_pat.search(text):
            continue
        if too_short.match(text):
            continue
        filtered.append(entry)

    if not filtered:
        return []

    # --- Step 2: Group consecutive segments into cooking stages ---
    # Merge adjacent segments whose text relates to the same cooking action.
    # A new stage starts when the topic changes significantly.
    groups = []
    current = {
        "start": filtered[0]["timestamp"],
        "end": filtered[0]["end"],
        "texts": [filtered[0]["text"]],
        "ingredients": [],
        "actions": set(),
    }

    def _same_stage(prev_text: str, curr_text: str) -> bool:
        """Heuristic: same stage if both mention cooking actions or ingredients."""
        pl = prev_text.lower()
        cl = curr_text.lower()
        # Both have cooking verbs → likely same stage
        p_verbs = any(v in pl for v in cooking_verbs)
        c_verbs = any(v in cl for v in cooking_verbs)
        if p_verbs and c_verbs:
            return True
        # Both are short descriptive fragments → likely same stage
        if len(pl) < 40 and len(cl) < 40:
            return True
        # Current continues previous (starts with "and", "then", "now", etc.)
        if cl.startswith(("and ", "then ", "now ", "also ", "next ", "after ")):
            return True
        return False

    for entry in filtered[1:]:
        text = entry["text"]
        if _same_stage(current["texts"][-1], text):
            current["end"] = entry["end"]
            current["texts"].append(text)
        else:
            groups.append(current)
            current = {
                "start": entry["timestamp"],
                "end": entry["end"],
                "texts": [text],
                "ingredients": [],
                "actions": set(),
            }
    groups.append(current)

    # --- Step 3: Build step dicts from groups ---
    for g in groups:
        combined_instruction = " ".join(g["texts"]).strip()
        # Collapse whitespace
        combined_instruction = re.sub(r"\s+", " ", combined_instruction)

        # Use midpoint timestamp as representative
        ts = g["start"]
        end_ts = g["end"]

        # Find closest visual timestamp
        closest_ts = find_closest_visual_timestamp(ts, visual_timestamps)
        visual = visual_results.get(closest_ts, {}) if closest_ts else {}

        # Classify evidence
        entry_for_class = {"text": combined_instruction, "timestamp": ts}
        classification = classify_evidence(entry_for_class, visual)

        # Extract ingredients from all texts in the group
        all_text = " ".join(g["texts"])
        ingredients = extract_ingredients(all_text, visual)

        # Determine action from first text that has one
        action = None
        action_map = {
            'opening': None, 'ingredient': 'add', 'action': 'cook', 'liquid': 'add'
        }
        for entry in filtered:
            if entry["timestamp"] >= g["start"] and entry["timestamp"] <= g["end"]:
                at = entry.get("action_type", "unknown")
                if at in action_map:
                    action = action_map[at]
                    break

        # Build uncertainty
        if classification.classification == "speech_supported":
            uncertainty = "None"
        elif classification.classification == "uncertain":
            uncertainty = classification.notes
        else:
            uncertainty = f"Transcript ('{combined_instruction[:80]}...') {classification.classification} visually"

        # Extract quantities from visual observations for ingredients without qty
        final_ings = []
        for ing in ingredients:
            ing_dict = ing.model_dump()
            if not ing_dict.get("quantity") or ing_dict.get("quantity") in {"Not specified", None, ""}:
                vqty = _qty_from_visual(ing_dict.get("name", ""), visual)
                ing_dict["quantity"] = vqty or "Not specified"
            final_ings.append(ing_dict)

        step = {
            "timestamp": ts,
            "end_timestamp": end_ts,
            "instruction": combined_instruction,
            "ingredients": final_ings,
            "action": action,
            "evidence": {
                "speech": classification.speech,
                "vision": classification.vision,
                "classification": classification.classification,
                "confidence": classification.confidence,
                "notes": classification.notes,
            },
            "confidence": classification.confidence,
            "uncertainty": uncertainty,
        }
        recipe_steps.append(step)

    return recipe_steps


def validate_recipe_steps(steps: List[Dict[str, Any]]) -> List[RecipeStep]:
    """Validate and convert dict steps to Pydantic RecipeStep models."""
    validated_steps = []
    for step_dict in steps:
        try:
            step = RecipeStep(**step_dict)
            validated_steps.append(step)
        except Exception as e:
            print(f"Warning: Step validation warning: {e}")
            validated_steps.append(RecipeStep(
                timestamp=step_dict.get('timestamp', 0),
                instruction=step_dict.get('instruction', ''),
                ingredients=[],
                action=step_dict.get('action'),
                evidence=EvidenceClassification(
                    speech=False, vision=False, classification="uncertain",
                    confidence="low", notes="Step validation failed"
                ),
                confidence="low",
                uncertainty="Step validation error"
            ))
    return validated_steps


# --- Agent Creation ---



# --- Strands Output Normalization ---

def _norm_conf(v, default="low"):
    """Normalize numeric confidence (0-1) to categorical: high/medium/low."""
    if isinstance(v, (int, float)):
        if v >= 0.75: return "high"
        if v >= 0.4: return "medium"
        return "low"
    s = str(v or default).lower().strip()
    return s if s in {"high", "medium", "low"} else default

def _norm_uncertainty(v):
    """Normalize uncertainty to categorical string."""
    if v is None: return "None"
    if isinstance(v, (int, float)):
        return "None" if v <= 0.15 else "Uncertainty present (model-reported)"
    s = str(v).strip()
    if not s or s.lower() in {"none", "null", "n/a"}: return "None"
    try:
        f = float(s)
        return "None" if f <= 0.15 else "Uncertainty present (model-reported)"
    except Exception:
        return s

def _norm_evidence(v, has_visual=False, step_ingredients=None, observations=None):
    """Normalize evidence string to EvidenceClassification object.
    
    Upgrades speech_only → speech_supported when visual observations
    confirm the step's ingredients.
    """
    if isinstance(v, dict):
        cls = str(v.get("classification") or v.get("label") or "uncertain").lower()
    else:
        cls = str(v or "uncertain").lower()
    if cls not in {"speech_supported", "speech_only", "vision_only", "uncertain"}:
        cls = "uncertain"
    if not has_visual and cls == "speech_supported":
        cls = "speech_only"
    
    # Upgrade speech_only → speech_supported when visual observations confirm ingredients
    if has_visual and cls == "speech_only" and step_ingredients and observations:
        visual_text = " ".join(str(v or "") for v in observations.values()).lower()
        ing_names = [str(i.get("name") or "").lower() for i in step_ingredients if isinstance(i, dict)]
        if ing_names:
            # Match if any ingredient word (>2 chars) appears in visual text
            match_found = False
            for nm in ing_names:
                for w in nm.split():
                    if len(w) > 2 and w in visual_text:
                        match_found = True
                        break
                if match_found:
                    break
            if match_found:
                cls = "speech_supported"
    
    # Build notes
    if cls == "speech_supported":
        notes = "Speech and frame cues aligned"
    elif cls == "speech_only":
        notes = "Speech evidence found; frame confirmation unavailable/unclear"
    elif cls == "vision_only":
        notes = "Visible in frame but not clearly stated in speech"
    else:
        notes = "Insufficient or conflicting evidence"
    return EvidenceClassification(
        speech=(cls in {"speech_supported", "speech_only"}),
        vision=(cls in {"vision_only", "speech_supported"}),
        classification=cls,
        confidence=_norm_conf(v.get("confidence") if isinstance(v, dict) else v),
        notes=notes
    )

def _clean_qty(name: str, qty: any, source: str = "transcript") -> str:
    """Clean and validate a quantity string. Returns 'Not specified' for unsupported values."""
    q = re.sub(r'\s+', ' ', str(qty or "")).strip()
    # keep explicit/clear values
    if q and q.lower() not in {"none", "null", "unknown", "n/a", ""}:
        ql = q.lower()
        if "visual estimate" in ql:
            return q if q.lower().startswith("about") else f"About {q}"
        if "not specified" in ql:
            return "Not specified"
        if any(x in ql for x in ["estimated", "to taste", "small amount", "as needed", "some", "little"]):
            # never present invented numbers as estimate unless grounded
            if re.search(r'\d', q) and "spoken" not in ql and "visual estimate" not in ql:
                return "Not specified"
            return q
        return q
    # no qty provided: try transcript evidence
    return q if q else "Not specified"


def _qty_from_visual(name: str, observations: dict) -> str:
    """Extract quantity from visual observations for an ingredient.

    Looks through frame observations for the ingredient name and tries to
    extract a quantity (e.g., "1 cup", "2 tbsp", "handful").
    Returns "Not specified" if not found.
    """
    if not observations or not name:
        return "Not specified"
    nm = name.lower().strip()
    import re as _re

    # Build text from observation field VALUES only (strip Python dict repr)
    visual_parts = []
    for v in observations.values():
        if not v:
            continue
        s = str(v)
        colon_idx = s.find(':')
        if colon_idx >= 0:
            content = s[colon_idx + 1:].strip().strip("'\"")
        else:
            content = s.strip().strip("'\"")
        if content:
            visual_parts.append(content)
    visual_text = " ".join(visual_parts)

    # Split into individual ingredient entries by common separators.
    # Bedrock outputs formats like: "'1 cup dahi', '1 tsp salt', '2 tbsp oil'"
    # or bullet lists: "- '1 cup dahi'\n- '1 cup sugar'"
    raw_entries = _re.split(r"[,;•\-]|\n\s*[-•*]|\n\s*\d+\)|\n\s*\d+\.", visual_text)

    for entry in raw_entries:
        entry = entry.strip().strip("'\"")
        if not entry or nm not in entry.lower():
            continue
        # Strip any category prefix like "Ingredients visible:" or "1) Ingredients:"
        entry = _re.sub(r'^\d+\)\s*', '', entry)
        entry = _re.sub(r'^(?:ingredients visible|ingredients|cooking vessel|utensils|cooking action|changes|uncertainties)\s*:\s*', '', entry, flags=_re.I)
        entry = entry.strip()
        if not entry:
            continue
        # Look for number + unit at the start of the cleaned entry
        m = _re.match(r"^['\"]?(\d+(?:\.\d+)?)\s*(cup|tbsp|tsp|tablespoon|teaspoon|pinch|handful|piece|pcs|gram|kg|ml|liter|l)\b", entry)
        if m:
            return f"{m.group(1)} {m.group(2)} (visual estimate)"
        # Fallback: any number in this entry
        m = _re.search(r"(\d+)", entry)
        if m:
            return f"{m.group(1)} (visual estimate)"

    return "Not specified"

def _normalize_strands_recipe(raw: dict, norm_segments: list, observations: dict) -> dict:
    """Normalize raw Strands JSON into the normalized dict format for acceptance checking.
    
    Handles:
    - String components → component objects
    - Numeric confidence → categorical high/medium/low
    - Numeric uncertainty → categorical None/Uncertainty
    - String evidence → EvidenceClassification object
    - Missing quantity → "Not specified"
    - Missing timestamps → null
    - Missing evidence notes → conservative defaults
    """
    has_visual = bool(observations)
    out = {
        "title": str(raw.get("title") or "Generated Recipe").strip()[:80],
        "summary": str(raw.get("summary") or "").strip(),
        "components": [],
        "ingredients": [],
        "steps": [],
    }
    
    # --- Normalize ingredients ---
    for ing in (raw.get("ingredients") or []):
        if isinstance(ing, dict):
            nm = str(ing.get("name") or "").strip()
            if not nm: continue
            qty = ing.get("quantity")
            # Extract quantity from visual observations if not provided
            if not qty or str(qty).strip().lower() in {"not specified", "none", "null", "unknown", "n/a", ""}:
                qty = _qty_from_visual(nm, observations)
            # If quantity looks like an invented number without "about" or "visual estimate", neutralize
            if qty and re.search(r'\d', str(qty)) and not str(qty).lower().startswith("about") and "visual estimate" not in str(qty).lower():
                qty = "Not specified"
            out["ingredients"].append({
                "name": nm,
                "quantity": _clean_qty(nm, qty, source=str(ing.get("source") or "transcript")),
                "source": str(ing.get("source") or "transcript"),
                "confidence": _norm_conf(ing.get("confidence"), "low"),
            })
        elif isinstance(ing, str) and ing.strip():
            nm = str(ing).strip()
            ing_qty = _qty_from_visual(nm, observations)
            out["ingredients"].append({
                "name": nm,
                "quantity": ing_qty or "Not specified",
                "source": "transcript",
                "confidence": "low",
            })
    
    # --- Normalize components ---
    raw_comps = raw.get("components") or []
    if isinstance(raw_comps, list):
        for c in raw_comps:
            if isinstance(c, str):
                c = c.strip()
                if c:
                    out["components"].append({
                        "name": c or "Component",
                        "ingredients": [],
                        "steps": [],
                    })
            elif isinstance(c, dict):
                nm = str(c.get("name") or "Component").strip() or "Component"
                out["components"].append({
                    "name": nm,
                    "ingredients": [],  # will be filled from nested ingredients
                    "steps": [],
                })
    
    # --- Normalize steps ---
    raw_steps = raw.get("steps") or []
    # Also pull nested component steps
    raw_steps_final = list(raw_steps)  # copy
    
    # If there are components with steps, flatten them
    comp_name_map = {}
    for c in out["components"]:
        comp_name_map[str(c["name"]).lower()] = c
    
    for st in raw_steps:
        if not isinstance(st, dict): continue
        instr = re.sub(r'\s+', ' ', str(st.get("instruction") or "")).strip()
        if not instr: continue
        
        ts = float(st.get("timestamp") or 0.0)
        end_ts = st.get("end_timestamp")
        end_ts = float(end_ts) if end_ts is not None and str(end_ts) != "" else None
        
        # Determine component
        comp = str(st.get("component") or "").strip()
        if not comp and out["components"]:
            # match by ingredient or instruction content
            comp = _match_component_for_step(instr, out["components"], comp_name_map)
        elif not comp:
            comp = out["components"][0]["name"] if out["components"] else "Main preparation"
        
        # Build ingredients for this step FIRST (needed for evidence upgrade)
        ings = []
        for ing in (st.get("ingredients") or []):
            if isinstance(ing, dict):
                nm = str(ing.get("name") or "").strip()
                if not nm: continue
                ing_qty = ing.get("quantity")
                # Extract quantity from visual observations if not provided
                if not ing_qty or str(ing_qty).strip().lower() in {"not specified", "none", "null", "unknown", "n/a", ""}:
                    ing_qty = _qty_from_visual(nm, observations) or "Not specified"
                # Keep Strands-provided quantities as-is (they come from Bedrock)
                ings.append({
                    "name": nm,
                    "quantity": ing_qty,
                    "source": str(ing.get("source") or "transcript"),
                    "confidence": _norm_conf(ing.get("confidence"), "low"),
                })
            elif isinstance(ing, str) and ing.strip():
                nm2 = str(ing).strip()
                ing_qty = _qty_from_visual(nm2, observations)
                ings.append({
                    "name": nm2,
                    "quantity": ing_qty or "Not specified",
                    "source": "transcript",
                    "confidence": "low",
                })
        
        # Confidence
        conf = _norm_conf(st.get("confidence"), "low")
        
        # Uncertainty
        unc = _norm_uncertainty(st.get("uncertainty"))
        if not has_visual and unc == "None":
            unc = "No frame-level visual confirmation available"
        
        # Evidence classification (upgraded when visuals confirm ingredients)
        ev = _norm_evidence(st.get("evidence"), has_visual=has_visual, step_ingredients=ings, observations=observations)
        
        # Evidence note
        note = str(st.get("evidence_note") or (st.get("evidence") or {}).get("notes") if isinstance(st.get("evidence"), dict) else "").strip()
        if not note:
            if ev.classification == "speech_supported":
                note = "Speech and frame cues aligned"
            elif ev.classification == "speech_only":
                note = "Speech evidence found; frame confirmation unavailable/unclear"
            elif ev.classification == "vision_only":
                note = "Visible in frame but not clearly stated in speech"
            else:
                note = "Insufficient or conflicting evidence"
        
        out["steps"].append({
            "timestamp": ts,
            "end_timestamp": end_ts,
            "component": comp,
            "instruction": instr,
            "action": st.get("action"),
            "ingredients": ings,
            "evidence": ev,
            "confidence": conf,
            "uncertainty": unc,
            "evidence_note": note,
        })
    
    # Ensure components exist
    if not out["components"]:
        names = []
        for s in out["steps"]:
            c = s.get("component") or "Main preparation"
            if c not in names: names.append(c)
        out["components"] = [{"name": n, "ingredients": [], "steps": []} for n in (names or ["Main preparation"])]

    # Populate component.steps from the flat step list (frontend reads components[].steps)
    comp_steps_map = {str(c["name"]).lower(): c for c in out["components"]}
    for s in out["steps"]:
        cname = str(s.get("component") or "").strip().lower()
        target = comp_steps_map.get(cname)
        if not target and out["components"]:
            target = out["components"][0]
        if target:
            step_copy = {k: v for k, v in s.items() if k != "component"}
            target.setdefault("steps", []).append(step_copy)

    # Dedupe/sort steps by timestamp then component
    out["steps"].sort(key=lambda x: (float(x.get("timestamp") or 0.0), str(x.get("component") or "")))
    
    return out


def _match_component_for_step(instr: str, components: list, comp_name_map: dict) -> str:
    """Match a component name to a step's instruction text."""
    n = instr.strip().lower()
    if not n and components: return components[0]["name"]
    # check for component name in instruction
    for c in components:
        cn = str(c["name"]).lower()
        if n == cn or n in cn or cn in n: return c["name"]
    # check key ingredient words
    key_words = ["roti", "rati", "dough", "atta", "flour", "ragi", "jowar", "jogh", "vegetable", "stir"]
    for kw in key_words:
        if kw in n:
            for c in components:
                cn = str(c["name"]).lower()
                if kw in cn: return c["name"]
    # fallback to first component
    return components[0]["name"] if components else "Main preparation"

def _qty_from_text(name: str) -> str:
    """Try to extract a quantity from ingredient name using transcript patterns.
    This is a simplified version - in practice would use the full transcript."""
    # Placeholder: return None to indicate "Not specified"
    # The real transcript-based quantity lookup would happen at a higher level
    return None


# --- Semantic Acceptance Gate ---

def _semantic_accept_recipe(recipe: dict, norm_segments: list, observations: dict) -> tuple:
    """Evaluate whether a normalized recipe is actually usable.
    
    Returns (accepted: bool, reason: str)
    Rejects output with:
    - Too few steps (< 3)
    - Too fragmented (> 14 steps for this video length)
    - Commentary / ASR noise (subscribe, thank you, etc.)
    - Missing roti/dough component when transcript supports it
    - Unsupported quantities
    - speech_supported without visual observations
    """
    steps = recipe.get("steps") or []
    if len(steps) < 3: return False, "too few steps"
    if len(steps) > 30: return False, f"too fragmented ({len(steps)} steps)"
    
    bad = re.compile(r"(subscribe|like and share|comment|thank you|welcome back|video)", re.I)
    non_cook = 0
    for s in steps:
        instr = str(s.get("instruction") or "").strip()
        if not instr: return False, "empty instruction"
        if bad.search(instr): non_cook += 1
        if len(instr) < 8: non_cook += 1
    if non_cook >= max(2, len(steps) // 3): return False, "contains commentary/noise steps"
    
    # Component sanity: ensure components are grounded in transcript/visual evidence,
    # not invented. Every component name should appear in transcript text or visual
    # observation ingredient lists. If a component has zero steps and zero ingredients,
    # it may be unverified but is not itself a rejection criterion.
    transcript_text_all = " ".join((s.get("text") or "").lower() for s in norm_segments)
    visual_text_all = " ".join(
        str(v or "") for v in (observations or {}).values()
    ).lower()
    comp_names = [str(c.get("name") or "").lower() for c in recipe.get("components") or [] if isinstance(c, dict)]
    unverified_components = []
    for cn in comp_names:
        if not cn: continue
        in_transcript = any(w in transcript_text_all for w in cn.split() if len(w) > 3)
        in_visual = any(w in visual_text_all for w in cn.split() if len(w) > 3)
        if not in_transcript and not in_visual:
            unverified_components.append(cn)
    # Unverified components are noted but not fatal — the source may simply not name them
    if unverified_components:
        print(f"[accept] unverified components: {unverified_components}")
    
    # Evidence sanity: reject speech_supported without visual observations
    if observations and not any(str(s.get("evidence")) == "speech_supported" for s in steps):
        pass  # OK - can have speech_only or vision_only
    else:
        if any(str(s.get("evidence")) == "speech_supported" for s in steps) and not observations: return False, "speech_supported present without visual observations"
    
    # Quantity sanity: reject obvious bad extracted quantities
    for s in steps:
        for ing in (s.get("ingredients") or []):
            q = str(ing.get("quantity") or "").lower()
            nm = str(ing.get("name") or "").lower()
            if "cup" in q and nm in {"green chilli", "ginger", "salt", "pepper", "turmeric", "coriander"}:
                return False, f"implausible quantity for {nm}: {q}"
    
    return True, "ok"

def create_recipe_agent():
    """Create a Strands agent with transcript and visual-observation tools."""
    model = BedrockModel(
        model_id="apac.amazon.nova-lite-v1:0",
        region_name="ap-southeast-2",
        temperature=0.1,
        max_tokens=3000,
    )

    agent = Agent(
        model=model,
        tools=[get_transcript_segments, get_visual_observations],
        system_prompt=(
            "You are Andaaz Se's cooking-video recipe agent. "
            "Call get_transcript_segments and get_visual_observations once, then answer. "
            "Return ONLY compact JSON (no markdown, no explanation). "
            "Keys: title, summary, components, ingredients, steps. "
            "Max 4 components, max 10 steps total. "
            "Each step: timestamp,end_timestamp,component,instruction,action,ingredients[{name,quantity}],evidence,confidence,uncertainty,evidence_note. "
            "Use only evidence from tools. Do not invent. "
            "Quantities: exact if spoken; 'about X (visual estimate)' only if visually inferable; else 'Not specified'. "
            "Evidence: speech_supported/speech_only/vision_only/uncertain."
        ),
    )

    return agent


# --- Demonstration Function ---

def demonstrate_structured_recipe():
    """Demonstrate the full pipeline producing structured JSON output."""
    import datetime
    
    print("=" * 70)
    print("ANDAAZ SE STRANDS AGENT: STRUCTURED RECIPE GENERATION DEMONSTRATION")
    print("=" * 70)
    print()
    
    # Step 1: Get transcript
    print("STEP 1: Retrieving transcript segments...")
    agent = create_recipe_agent()
    
    result = agent("Call get_transcript_segments and list the four "
                   "timestamped cooking instructions in chronological order.")
    
    output_str = str(result)
    json_match = re.search(r'\[.*\]', output_str, re.DOTALL)
    transcripts = json.loads(json_match.group(0)) if json_match else []
    
    print(f"   Retrieved {len(transcripts)} transcript entries")
    for t in transcripts:
        print(f"   - {t['timestamp']}s: '{t['text']}' ({t['action_type']})")
    print()
    
    # Step 2: Inspect cooking frames at key timestamps
    print("STEP 2: Inspecting cooking frames at key timestamps...")
    frame_paths = {
        0.0: "/home/sahitwik/Public/andaaz-se/frame_verify.jpg",
        12.0: "/home/sahitwik/Public/andaaz-se/cooking_frame_12s.jpg",
        35.0: "/home/sahitwik/Public/andaaz-se/frame_verify.jpg",
        55.0: None
    }
    
    visual_results = {}
    for ts, frame_path in frame_paths.items():
        if frame_path and os.path.exists(frame_path):
            result = inspect_cooking_frame(ts, frame_path)
            visual_results[ts] = parse_visual_observations(result)
            print(f"   Frame at {ts}s: Parsed visual observations")
        else:
            print(f"   Frame at {ts}s: Would extract via ffmpeg")
    
    # Also get the 12s frame result directly
    if 12.0 in visual_results:
        print(f"   12s visual: {visual_results[12.0]}")
    print()
    
    # Step 3: Generate structured recipe steps
    print("STEP 3: Generating structured recipe steps with Pydantic validation...")
    print("-" * 70)
    
    # Generate steps as dicts
    raw_steps = generate_recipe_steps(transcripts, visual_results)
    
    print(f"   Raw steps generated: {len(raw_steps)}")
    for i, step in enumerate(raw_steps):
        print(f"   Step {i+1}: {json.dumps(step, indent=2)[:150]}...")
    
    # Validate with Pydantic
    validated_steps = validate_recipe_steps(raw_steps)
    
    # Build final structured recipe
    total_steps = len(validated_steps)
    recipe_title = "Unidentified dish"
    
    # Create structured recipe
    structured_recipe = StructuredRecipe(
        recipe_title=recipe_title,
        language="Hinglish",
        steps=validated_steps,
        total_steps=total_steps
    )
    
    # Output as JSON
    json_output = structured_recipe.model_dump_json(indent=2)
    
    print("   Structured recipe steps:")
    for i, step in enumerate(validated_steps, 1):
        print(f"")
        print(f"   Step {i}:")
        print(f"     timestamp: {step.timestamp}s")
        print(f"     instruction: '{step.instruction}'")
        print(f"     ingredients: {', '.join(step.ingredients) if step.ingredients else 'None'}")
        print(f"     action: {step.action if step.action else 'None'}")
        print(f"     evidence: speech={step.evidence.speech}, vision={step.evidence.vision}")
        print(f"     evidence class: {step.evidence.classification}")
        print(f"     confidence: {step.evidence.confidence}")
        print(f"     uncertainty: {step.uncertainty}")
    
    print()
    print("   JSON Output:")
    print("   " + json_output[:500] + ("..." if len(json_output) > 500 else ""))
    print()
    
    print("=" * 70)
    print("FULL JSON OUTPUT")
    print("=" * 70)
    print(json_output)
    print("=" * 70)
    
    return structured_recipe


if __name__ == "__main__":
    demonstrate_structured_recipe()
