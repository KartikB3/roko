"""Kannada and Telugu: every line is there, formats, and a whole conversation stays in the
person's language (no Hindi slipping in), while calls Roko places for them go out in English."""
import re

import pytest

from app.help import lines as L
from app.help.understand import situation_of
from app.nlu import rules
from tests.test_help import Help

DEVANAGARI = re.compile(r"[ऀ-ॿ]")
SCRIPT = {"kn": re.compile(r"[ಀ-೿]"), "te": re.compile(r"[ఀ-౿]")}


def _ph(text: str) -> set[str]:
    out = set()
    for p in re.findall(r"\{(\w+)\}", text):
        p = re.sub(r"_(hi|en|mr|kn|te)$", "", p)
        out.add("period" if p == "period" else p)
    return out


@pytest.mark.parametrize("lang", ["kn", "te"])
def test_every_person_line_has_kannada_and_telugu_with_the_same_placeholders(lang):
    for table in (L.LINES, L.QUESTIONS, L.LABELS, L.SAID_NO):
        for key, v in table.items():
            if "mr" not in v:          # office lines: Hindi and English only, by design
                continue
            assert lang in v, f"{key} has no {lang}"
            others = set().union(*(_ph(v[k]) for k in ("hi", "en", "mr") if k in v))
            assert _ph(v[lang]) <= others, (key, _ph(v[lang]) - others)
            assert not DEVANAGARI.search(v[lang]), key


@pytest.mark.parametrize("lang", ["kn", "te"])
def test_fallback_is_english_not_hindi(lang):
    assert L.line("O_BYE", lang) == L.line("O_BYE", "en")
    assert L.pick({"hi": "हाँ", "en": "yes"}, lang) == "yes"
    assert L.pick({"hi": "हाँ", "en": "yes"}, "mr") == "हाँ"


def test_script_decides_the_language():
    assert rules.detect_language("ಎಸ್ಬಿಐ ಹೆಸರಿನಲ್ಲಿ ಮೆಸೇಜ್ ಬಂತು") == "kn"
    assert rules.detect_language("యజమాని జీతం ఇవ్వలేదు") == "te"
    assert situation_of("ಮಾಲೀಕರು ಎರಡು ತಿಂಗಳ ಸಂಬಳ ಕೊಟ್ಟಿಲ್ಲ") == "owe_me"
    assert situation_of("ಯಾರೋ ಪೊಲೀಸ್ ಅಂತ ಹೇಳಿ ಬೆದರಿಸುತ್ತಿದ್ದಾರೆ") == "threatened"
    assert situation_of("ఎస్బీఐ పేరు మీద మెసేజ్ వచ్చింది, ఖాతా బ్లాక్ అవుతుందని") == "is_this_real"


def _spoken_in(h: Help, lang: str) -> None:
    for t in h.texts():
        assert not DEVANAGARI.search(t), t
        assert SCRIPT[lang].search(t) or t.strip() in ("",), t


async def test_kannada_kyc_check_end_to_end(tmp_path):
    h = Help(tmp_path, lang="kn")
    await h.flow.start()
    out = await h.turn("ಎಸ್ಬಿಐ ಹೆಸರಿನಲ್ಲಿ ಮೆಸೇಜ್ ಬಂತು, ಕೆವೈಸಿ ಮಾಡದಿದ್ದರೆ ಖಾತೆ ಬ್ಲಾಕ್ ಆಗುತ್ತೆ ಅಂತ")
    assert out == ["P_ASK_FACT"]
    assert await h.turn("ಗೊತ್ತಿಲ್ಲ") == ["P_ASK_NAME"]
    out = await h.turn("ಲಕ್ಷ್ಮಿ")
    assert out[0] == "P_PLAN"
    assert (await h.turn("ಹೌದು, ಕರೆ ಮಾಡಿ"))[0] == "P_CALLING"
    oc = h.office()
    assert oc.lang == "en"                                   # the office hears English
    await oc.answer()
    assert "AI" in oc.transcript[0]["text"] and not SCRIPT["kn"].search(oc.transcript[0]["text"])
    await h.office_says("No, there is no KYC pending, we never send such links")
    await h.office_says("No reference number")
    assert "P_VERDICT_FAKE" in h.says()
    _spoken_in(h, "kn")
    assert "ಲಕ್ಷ್ಮಿ" in h.texts()[h.says().index("P_PLAN")]


async def test_telugu_wages_plan_names_the_month_in_telugu(tmp_path):
    h = Help(tmp_path, lang="te")
    await h.flow.start()
    assert await h.turn("యజమాని రెండు నెలల జీతం ఇవ్వలేదు") == ["W_ASK_EMPLOYER"]
    assert await h.turn("రవి కన్స్ట్రక్షన్స్") == ["W_ASK_PHONE"]
    assert await h.turn("98765 43210") == ["W_ASK_AMOUNT"]
    assert await h.turn("15000, నవంబర్ నెలది") == ["P_ASK_NAME"]
    out = await h.turn("సునీత")
    assert out == ["W_PLAN"]
    plan = h.texts()[-1]
    assert "నవంబర్ నెల ₹15,000" in plan and "సునీత తరఫున" in plan
    _spoken_in(h, "te")


async def test_kannada_meta_and_unclear(tmp_path):
    h = Help(tmp_path, lang="kn")
    await h.flow.start()
    assert (await h.turn("ನೀವು ಯಾರು?"))[0] == "P_ABOUT"
    assert await h.turn("ಹ್ಮ್") == ["P_WHAT"]
    _spoken_in(h, "kn")
