"""Build a draft without turning an uncertain gesture into an invented measurement."""

import json
import os
import re
from collections import defaultdict

from ml.src.align import align

from .config import ROOT
from .models import ClipError

MODEL = json.loads((ROOT / "ml/models/model.json").read_text())
FOODS = {
    "carrots": "carrots?|gajar|गाजर",
    "ghee": "ghee|घी",
    "milk": "milk|doodh|dudh|दूध",
    "khoya": "khoya|mawa|khoa|खोया|मावा",
    "condensed milk": "condensed milk|milkmaid",
    "cardamom": "cardamom|elaichi|ilaychi|इलायची",
    "sugar": "sugar|cheeni|chini|shakkar|चीनी|शक्कर",
    "jaggery": "jaggery|gud|gur|गुड़",
    "almonds": "almonds?|badam|बादाम",
    "pistachios": "pistachios?|pista|पिस्ता",
    "raisins": "raisins?|kishmish|किशमिश",
    "cashews": "cashews?|kaju|काजू",
    "semolina": "suji|sooji|rava|semolina|सूजी|रवा",
    "gram flour": "besan|gram flour|बेसन",
    "wheat flour": "wheat flour|atta|aata|आटा",
    "flour": "flour|maida|मैदा",
    "rice flour": "rice flour|chawal ka atta",
    "cornflour": "cornflour|cornstarch|corn starch",
    "poha": "poha|flattened rice|पोहा",
    "oats": "oats",
    "saffron": "saffron|kesar|केसर",
    "butter": "butter|makhan|makkhan|मक्खन",
    "mustard oil": "mustard oil|sarson ka tel|सरसों का तेल",
    "oil": "oil|tel|तेल",
    "water": "water|paani|pani|पानी",
    "salt": "salt|namak|नमक",
    "black salt": "black salt|kala namak|काला नमक",
    "cumin seeds": "cumin seeds?|jeera|zeera|जीरा",
    "mustard seeds": "mustard seeds?|rai|sarson|राई|सरसों",
    "asafoetida": "asafoetida|hing|heeng|हींग",
    "coriander powder": "coriander powder|dhania powder|धनिया पाउडर",
    "coriander": "coriander|cilantro|dhania|dhaniya|धनिया",
    "curry leaves": "curry leaves?|kadi patta|kari patta|करी पत्ता",
    "bay leaf": "bay lea(?:f|ves)|tej patta|तेज पत्ता",
    "cloves": "cloves?|laung|लौंग",
    "black pepper": "black pepper|kali mirch|काली मिर्च",
    "nutmeg": "nutmeg|jaiphal|जायफल",
    "fenugreek": "fenugreek|kasuri methi|methi|मेथी",
    "fennel seeds": "fennel seeds?|saunf|सौंफ",
    "carom seeds": "carom seeds?|ajwain|अजवाइन",
    "garlic": "garlic|lehsun|lahsun|लहसुन",
    "ginger": "ginger|adrak|अदरक",
    "turmeric": "turmeric|haldi|हल्दी",
    "onion": "onions?|pyaaz|pyaz|प्याज",
    "tomato": "tomato(?:es)?|tamatar|टमाटर",
    "potato": "potato(?:es)?|aloo|alu|आलू",
    "peas": "peas|matar|मटर",
    "spinach": "spinach|palak|पालक",
    "cauliflower": "cauliflower|gobhi|gobi|गोभी",
    "okra": "okra|bhindi|भिंडी",
    "eggplant": "eggplant|brinjal|baingan|बैंगन",
    "capsicum": "capsicum|bell pepper|shimla mirch|शिमला मिर्च",
    "rice": "rice|chawal|चावल",
    "yogurt": "yogh?urt|curd|dahi|दही",
    "buttermilk": "buttermilk|chaas|chhaas|lassi|छाछ",
    "paneer": "paneer|पनीर",
    "tofu": "tofu",
    "moong dal": "moong daa?l|मूंग दाल",
    "toor dal": "toor daa?l|arhar daa?l|तूर दाल",
    "chana dal": "chana daa?l|चना दाल",
    "urad dal": "urad daa?l|उड़द दाल",
    "lentils": "lentils?|daal|dal|दाल",
    "eggs": "eggs?|anda|ande|अंडा",
    "tea": "tea(?: leaves)?|chai|chay|चाय",
    "green chilli": "green chill?i(?:es)?|hari mirch|हरी मिर्च",
    "red chilli": "red chill?i(?:es)?|laal mirch|lal mirch|लाल मिर्च",
    "chilli": "chill?i(?:es)?|mirch|mirchi|मिर्च",
    "cream": "cream|malai|मलाई",
    "chicken": "chicken|चिकन",
    "cinnamon": "cinnamon|dalchini|दालचीनी",
    "lemon": "lemons?|lime|nimbu|नींबू",
    "tamarind": "tamarind|imli|इमली",
    "coconut milk": "coconut milk|नारियल का दूध",
    "coconut": "coconut|nariyal|नारियल",
    "chickpeas": "chickpeas?|chana|chole|चना|छोले",
    "kidney beans": "kidney beans?|rajma|राजमा",
    "garam masala": "garam masala|गरम मसाला",
    "chaat masala": "chaat masala|चाट मसाला",
    "bread": "bread|pav|ब्रेड",
    "baking powder": "baking powder",
    "baking soda": "baking soda|meetha soda",
    "honey": "honey|shahad|शहद",
    "rose water": "rose water|gulab jal|गुलाब जल",
    "vinegar": "vinegar|sirka|सिरका",
    "soy sauce": "soy sauce",
}
FOOD = re.compile(r"(?<!\w)(?:" + "|".join(FOODS.values()) + r")(?!\w)", re.IGNORECASE)
NUM = r"(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?|half(?: a)?|one|two|three|four|five|six|a quarter(?: of a)?)"
UNIT = r"(?:tsp|tbsp|teaspoons?|tablespoons?|cups?|grams?|kg|g|ml|lit(?:er|re)s?|bowls?|katori|pinches|pinch|cloves?|drops?|handfuls?)"
AMOUNT = re.compile(
    r"(?<![\w./])("
    + NUM
    + r"(?:\s*(?:to|–|-)\s*"
    + NUM
    + r")?\s*"
    + UNIT
    + r")\s*(?:of\s+)?(?:(?:finely|grated|chopped|fresh|whole|warm|ground)\s+){0,3}$",
    re.IGNORECASE,
)
VAGUE = re.compile(
    r"\b(?:some|a little|a bit|little bit|pinch|handful|splash|drizzle|dash|dollop|sprinkle|just enough|as needed|according to taste|to taste|this much|like this|about this|eyeball|thod[ai]?(?:\s+s[ai])?|zar[ai]?(?:\s+s[ai])?|itn[ai]?(?:\s+s[ai])?|bas\s+itn[ai]?|mutthi(?:\s+bhar)?|chutki(?:\s+bhar)?|andaaz(?:e)?\s+se|andaze\s+se|swaad\s+anusaa?r|swad\s+anusaa?r|jitn[ai]?)\b|थोड़|ज़रा|जरा|इतना|चुटकी|मुट्ठी|अंदाज़|स्वाद",
    re.IGNORECASE,
)
CUE = re.compile(
    r"\b(?:until|till|once|when|as soon as|jab\s+tak)\s+([^.!?।]+)"
    r"|\b(?:golden\s+brown|sunehra|translucent|aromatic|fragrant|khushboo|softens?|naram|"
    r"releases?\s+(?:oil|ghee)|(?:ghee|tel)\s+chhod|leaves?\s+the\s+sides|kadhai\s+chhod|"
    r"thickens?|gaadha|bubbles?|foaming|changes?\s+colou?r|rang\s+badl|coats?\s+the\s+(?:back|spoon)|"
    r"ubal\s+aay|gal\s+jaay|pak\s+jaay)\b[^.!?।]*",
    re.IGNORECASE,
)
ACTION = re.compile(
    r"\b(add|grate|chop|mix|roast|cook|pour|heat|stir|fry|boil|simmer|fold|serve|garnish|wash|peel|melt|knead|sprinkle|slice|turn|whisk|drain|cover|bake|let|keep|wait|put|cut|season|crush|blend|reduce|soak|strain|remove|saute|temper|tadka|chhaunk|mash|grind|whisk|caramelize|plate|drizzle|daalo|dalo|daal|milao|hilao|bhuno|pakaao|pakao|ubalo|seko|sek|nichodo)\b",
    re.IGNORECASE,
)

HINDI_CONCEPTS = {
    "gajar": "carrot",
    "गाजर": "carrot",
    "doodh": "milk",
    "dudh": "milk",
    "दूध": "milk",
    "cheeni": "sugar",
    "chini": "sugar",
    "चीनी": "sugar",
    "elaichi": "cardamom",
    "इलायची": "cardamom",
    "ghee": "ghee",
    "घी": "ghee",
    "khoya": "khoya",
    "mawa": "khoya",
    "badam": "almond",
    "kaju": "cashew",
    "pista": "pistachio",
    "kishmish": "raisin",
    "daalo": "add",
    "dalo": "add",
    "daal": "add",
    "डालो": "add",
    "milao": "mix",
    "मिलाओ": "mix",
    "hilao": "stir",
    "हिलाओ": "stir",
    "bhuno": "roast",
    "भूनो": "roast",
    "pakao": "cook",
    "pakaao": "cook",
    "पकाओ": "cook",
    "ubalo": "boil",
    "उबालो": "boil",
    "garam": "heat",
    "गर्म": "heat",
    "namak": "salt",
    "नमक": "salt",
    "paani": "water",
    "pani": "water",
    "पानी": "water",
    "tel": "oil",
    "तेल": "oil",
    "haldi": "turmeric",
    "हल्दी": "turmeric",
    "jeera": "cumin",
    "जीरा": "cumin",
    "pyaaz": "onion",
    "pyaz": "onion",
    "प्याज": "onion",
    "tamatar": "tomato",
    "टमाटर": "tomato",
    "adrak": "ginger",
    "अदरक": "ginger",
    "lehsun": "garlic",
    "लहसुन": "garlic",
    "mirch": "chilli",
    "मिर्च": "chilli",
    "dhania": "coriander",
    "धनिया": "coriander",
    "sunehra": "golden",
    "gaadha": "thick",
    "naram": "soft",
    "khushboo": "aromatic",
    "kadhai": "pan",
    "pan": "pan",
    "karahi": "pan",
    "spoon": "spoon",
    "chammach": "spoon",
    "pouring": "pour",
    "stirring": "stir",
    "roasting": "roast",
    "simmering": "simmer",
    "boiling": "boil",
    "adding": "add",
    "grating": "grate",
    "chopping": "chop",
    "carrots": "carrot",
    "almonds": "almond",
    "cashews": "cashew",
    "raisins": "raisin",
    "onions": "onion",
    "tomatoes": "tomato",
    "potatoes": "potato",
}
BILINGUAL_STOP = {
    "a",
    "an",
    "the",
    "to",
    "in",
    "on",
    "of",
    "with",
    "and",
    "or",
    "is",
    "are",
    "into",
    "it",
    "this",
    "that",
    "some",
    "little",
    "thoda",
    "thodi",
    "sa",
    "si",
    "hai",
    "mein",
    "me",
    "se",
    "aur",
    "ke",
    "ki",
    "ka",
    "ko",
    "ab",
    "phir",
    "fir",
}


def _concept_tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z]+|[\u0900-\u097f]+", text.lower())
    out = set()
    for w in words:
        if w in BILINGUAL_STOP:
            continue
        mapped = HINDI_CONCEPTS.get(w)
        if not mapped and w.isascii() and len(w) > 4:
            for suffix in ("ing", "ed", "es", "s"):
                if w.endswith(suffix) and len(w) > len(suffix) + 2:
                    mapped = HINDI_CONCEPTS.get(w[: -len(suffix)], w[: -len(suffix)])
                    break
        out.add(mapped or w)
    return out


def bilingual_match(text: str, frames, start: float, end: float, window: float = 8.0):
    """Fallback semantic matcher for Hinglish/Hindi speech and non-halwa frame captions."""
    src_tokens = _concept_tokens(text)
    if not src_tokens or not frames:
        return None
    mid = (start + end) / 2
    best = None
    best_rank = 0.0
    for f in frames:
        t = f.get("timestamp_s", -1)
        desc = f.get("description", "")
        if not (start - window <= t <= end + window) or not desc:
            continue
        dst_tokens = _concept_tokens(desc)
        shared = src_tokens & dst_tokens
        if not shared:
            continue
        overlap = len(shared) / max(1, (len(src_tokens) * len(dst_tokens)) ** 0.5)
        proximity = 1.0 / (1.0 + abs(t - mid))
        score = overlap + 0.2 * proximity
        if overlap >= 0.25 and score > best_rank:
            best_rank = score
            best = f
    return best


COOKING_VOCABULARY_PROMPT = (
    "Home Indian cooking commentary in Hindi, Hinglish, and English: "
    "gajar ka halwa, ghee, doodh, khoya, mawa, cheeni, elaichi, badam, kaju, "
    "jeera, haldi, hing, tadka, kadhai, besan, atta, namak, mirch, dhania, "
    "thoda sa, chutki bhar, andaze se, sunehra, khushboo, ubal, bhuno, milao."
)

ALLERGENS = {
    "dairy (milk, ghee, butter, cream, paneer, yogurt, khoya)": {
        "milk",
        "ghee",
        "butter",
        "cream",
        "paneer",
        "yogurt",
        "buttermilk",
        "khoya",
        "condensed milk",
    },
    "tree nuts (almonds, cashews, pistachios)": {"almonds", "cashews", "pistachios"},
    "gluten/wheat (flour, wheat flour, semolina, bread)": {
        "wheat flour",
        "flour",
        "semolina",
        "bread",
    },
    "eggs": {"eggs"},
    "soy": {"soy sauce", "tofu"},
}


def normalize_ingredient_name(raw: str) -> str:
    cleaned = raw.strip()
    if not cleaned:
        return ""
    for canonical, pattern in FOODS.items():
        if re.fullmatch(pattern, cleaned, re.IGNORECASE):
            return canonical
    return cleaned


def safety_checks(items: list[dict], steps: list[dict], sources: list[dict]) -> list[str]:
    """Generate food-safety and allergen advisories grounded in recipe text."""
    flags = []
    names = {normalize_ingredient_name(x.get("name", "")).lower() for x in items}
    present_allergens = [label for label, group in ALLERGENS.items() if names & group]
    if present_allergens:
        flags.append("Allergens: " + "; ".join(present_allergens) + ".")

    corpus = " ".join(
        [s.get("instruction", "") + " " + s.get("cue", "") for s in steps]
        + [src.get("quote", "") for src in sources]
    ).lower()
    if re.search(r"\b(?:chicken|meat|mutton|fish|poultry|eggs?)\b", corpus) or (
        names & {"chicken", "eggs"}
    ):
        flags.append(
            "Food safety: cook raw poultry, meat, and eggs thoroughly to safe temperature."
        )
    if re.search(r"\b(?:tadka|temper|chhaunk|deep fry|hot oil|hot ghee|smoking)\b", corpus):
        flags.append(
            "Kitchen safety: hot oil/ghee splatter risk — keep flame controlled and dry utensils."
        )
    if re.search(r"\b(?:pressure cooker|whistle|seeti)\b", corpus):
        flags.append(
            "Kitchen safety: allow pressure cooker steam to release safely before opening."
        )
    return flags


def unsupported_units(instruction, quote):
    # A number on its own is insufficient. "2 tsp" cannot support "2 tbsp".
    def amounts(text):
        return {
            re.sub(r"\s+", "", m[0].lower())
            for m in re.finditer(rf"(?<![\w./]){NUM}\s*{UNIT}\b", text, re.IGNORECASE)
        }

    return bool(amounts(instruction) - amounts(quote))


def ingredients(segments):
    seen = defaultdict(list)
    for seg in segments:
        previous = 0
        for match in FOOD.finditer(seg["text"]):
            name = next(k for k, v in FOODS.items() if re.fullmatch(v, match[0], re.IGNORECASE))
            left = seg["text"][previous : match.start()]
            previous = match.end()
            amount = AMOUNT.search(left)
            if amount and not re.search(
                r"(?:less than|more than|about|around|nearly)\s*$",
                left[: amount.start()],
                re.IGNORECASE,
            ):
                seen[name].append(amount[1])
            elif not seen[name] or re.search(
                r"\b(?:add|pour|more|another|remaining|extra|rest|put)\b", left, re.I
            ):
                seen[name].append("")
    return [
        {"name": name, "amount": values[0] if len(values) == 1 else ""}
        for name, values in seen.items()
    ]


def parse_notes(text, duration):
    """A transcript correction is explicit and timestamped, never spread evenly across a clip."""
    rows = []
    for line in text.strip().splitlines():
        if not line.strip():
            continue
        m = re.fullmatch(r"\s*(\d{1,2}):([0-5]\d)\s+(.{1,900})", line)
        if not m:
            raise ClipError("Start each transcript line with a time, for example 00:03 Add milk.")
        t = int(m[1]) * 60 + int(m[2])
        if t >= duration or (rows and rows[-1]["start_s"] >= t):
            raise ClipError("Use increasing timestamps within the length of the clip.")
        if rows:
            rows[-1]["end_s"] = t
        rows.append({"start_s": t, "end_s": duration, "text": m[3].strip()})
    if not 1 <= len(rows) <= 60:
        raise ClipError("Use 1–60 timestamped lines.")
    return rows


def draft(title, segments, duration, frames=(), actions=None, items=None, method="cpu"):
    if not segments:
        raise ClipError(
            "We couldn't hear any speech. Add a timestamped transcript or record closer to the cook."
        )
    if actions is None:
        actions = []
        for i, seg in enumerate(segments):
            text = seg["text"].strip()
            if method != "notes" and not (
                ACTION.search(text) or FOOD.search(text) or CUE.search(text) or VAGUE.search(text)
            ):
                continue
            instruction = re.sub(
                r"^(?:(?:okay|so|now|then|next|and|first)[, ]+|(?:we(?:'ll| will)?|i(?:'ll| will)?) (?:are going to |am going to )?)+",
                "",
                text,
                flags=re.IGNORECASE,
            )
            instruction = instruction or text
            cue = CUE.search(text)
            actions.append(
                {
                    "ids": [i],
                    "instruction": instruction[0].upper() + instruction[1:],
                    "cue": cue[0][:500] if cue else "",
                }
            )
        if not actions:
            actions = [
                {"ids": [i], "instruction": s["text"], "cue": ""} for i, s in enumerate(segments)
            ]
    sources = []
    steps = []
    for action in actions:
        ids = sorted(set(action["ids"]))
        if not ids or min(ids) < 0 or max(ids) >= len(segments):
            continue
        group = [segments[i] for i in ids]
        quote = " ".join(s["text"] for s in group)
        start, end = group[0]["start_s"], group[-1]["end_s"]
        if not 0 <= start < duration:
            continue
        end = max(start, min(end, duration))
        flags = list(action.get("flags", []))
        if VAGUE.search(quote):
            flags.append("Check the gesture. No exact amount assumed.")
        instruction = action["instruction"].strip()
        if not instruction:
            continue
        if set(re.findall(r"\d+(?:[./]\d+)?", instruction)) - set(
            re.findall(r"\d+(?:[./]\d+)?", quote)
        ):
            flags.append("Number missing from the cited speech.")
            instruction = quote
        elif unsupported_units(instruction, quote):
            flags.append("Amount or unit missing from the cited speech.")
            instruction = quote
        # Rank semantic captions only. Time alone is never called a model match.
        search_text = action.get("translation") or quote
        candidate = align(
            [{"text": search_text, "start_s": start, "end_s": end}],
            frames,
            MODEL,
        )[0]
        frame = candidate["frame"]
        match_kind = "ml" if frame else "timing"
        if frame is None and frames:
            frame = bilingual_match(search_text, frames, start, end)
            if frame is not None:
                match_kind = "bilingual"
        moment = action.get("moment")
        if moment is None:
            moment = frame["timestamp_s"] if frame else (start + end) / 2
        if not 0 <= moment < duration or moment < start - 8 or moment > end + 8:
            moment = frame["timestamp_s"] if frame else (start + end) / 2
        if not 0 <= moment < duration or moment < start - 8 or moment > end + 8:
            moment = (start + end) / 2
            frame = None
            match_kind = "timing"
        if frames and not frame:
            flags.append("Weak visual match. Check the nearby frames.")
        before_s = action.get("before_s")
        after_s = action.get("after_s")
        source_entry = {
            "quote": quote,
            "start": round(start, 2),
            "end": round(end, 2),
            "flags": flags,
            "caption": frame["description"] if frame else "",
            "matched": frame is not None,
            "matchKind": match_kind,
            "suggested": round(moment, 2),
            "translation": action.get("translation", ""),
            "gestureEstimate": (action.get("gesture_estimate") or "")[:240],
            "gestureFrames": [],
            "gestureWindow": None,
        }
        if isinstance(before_s, (int, float)) and 0 <= before_s <= duration:
            source_entry["beforeMoment"] = round(float(before_s), 2)
        if isinstance(after_s, (int, float)) and 0 <= after_s <= duration:
            source_entry["afterMoment"] = round(float(after_s), 2)
        cue_text = (action.get("cue") or "").strip()[:500]
        cue_conf = action.get("cue_confidence")
        min_cue_conf = float(os.getenv("CUE_CONF_MIN", "0.45"))
        if isinstance(cue_conf, (int, float)) and cue_conf < min_cue_conf:
            cue_text = ""
        sources.append(source_entry)
        steps.append(
            {
                "source": len(sources) - 1,
                "instruction": instruction[:1200],
                "cue": cue_text,
                "moment": min(duration, round(moment, 2)),
                "checked": False,
            }
        )
    if not steps:
        raise ClipError(
            "No steps could be linked to the recording. Try adding timestamped notes."
        )
    if len(steps) > 80:
        raise ClipError("Too many steps. Split this video into shorter clips.")
    steps.sort(key=lambda s: sources[s["source"]]["start"])
    resolved_items = (
        [
            {
                "name": normalize_ingredient_name(x["name"])[:120],
                "amount": (x.get("amount") or "")[:80],
            }
            for x in items
            if x.get("name", "").strip()
        ]
        if items is not None
        else ingredients(segments)
    )
    return {
        "title": title[:120],
        "duration": duration,
        "ingredients": resolved_items,
        "steps": steps,
        "sources": sources,
        "safetyFlags": safety_checks(resolved_items, steps, sources),
        "method": method,
        "transcript": segments,
    }
