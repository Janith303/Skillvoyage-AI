"""Sinhala wording for the discovery coach, and detection of Sinhala or Singlish from a worker.

The Sinhala text is a first draft; a native speaker should review it before the demo.
Target-language check sentences (German, Russian, Chinese) stay in that language on purpose.
"""

import re
from typing import Final, Literal

ReplyLanguage = Literal["en", "si"]

_SINHALA_SCRIPT: Final = re.compile(r"[඀-෿]")
_WORD: Final = re.compile(r"[a-z]+")
# Common Singlish words. Two different ones in one message count as Singlish.
_SINGLISH_WORDS: Final = frozenset(
    {
        "mama",
        "oya",
        "oyaa",
        "eka",
        "ekak",
        "ekata",
        "mata",
        "mokada",
        "naha",
        "nehe",
        "ganna",
        "karanna",
        "kiyanna",
        "kiyala",
        "ona",
        "oni",
        "hari",
        "wage",
        "innawa",
        "thiyenawa",
        "ugannanna",
        "hondai",
        "nisa",
    }
)

SINHALA: Final[dict[str, str]] = {
    "job": (
        "ඔබ සංචාරකයන් සමඟ කරන්නේ කුමන වැඩක්ද: රියදුරු, වෙළෙන්දා, නවාතැන් සපයන්නා, "
        "ආපනශාලා සේවකයා, සංචාරක මාර්ගෝපදේශක, නැතහොත් වෙනත් රැකියාවක්ද? මේවාට නොගැළපේ නම් Other ලෙස පිළිතුරු දෙන්න."
    ),
    "job_clarify": (
        "ඔබේ රැකියාව හඳුනාගැනීමට අපහසු වුණා. මේවායින් වඩාත් සමීප කුමක්ද: රියදුරු, වෙළෙන්දා, "
        "නවාතැන් සපයන්නා, ආපනශාලා සේවකයා, සංචාරක මාර්ගෝපදේශක? නොගැළපේ නම් Other ලෙස පිළිතුරු දෙන්න."
    ),
    "custom_job": "ඔබේ රැකියාව කුමක්ද? කෙටි රැකියා නාමයක් ලියන්න.",
    "language": "ඔබේ පාරිභෝගිකයන්ට උදව් වන්නේ කුමන භාෂාවද: German, Russian, නැතහොත් Chinese?",
    "experience": "ඔබ මේ වැඩ කරන්නේ කොපමණ කාලයක් ද? ඔබේ අත්දැකීම ගැන මට ටිකක් කියන්න.",
    "areas": "ඔබ සාමාන්‍යයෙන් වැඩ කරන ප්‍රදේශ මොනවාද? ඔබ හොඳින් දන්නා දේශීය ස්ථාන හෝ මාර්ග මොනවාද?",
    "local_knowledge": "ඔබේ පාරිභෝගිකයන් සමඟ බෙදා ගත හැකි මාර්ග, ස්ථාන හෝ දේශීය දැනුම මොනවාද?",
    "knowledge": (
        "ඔබ දැනටමත් {language} කොපමණ දන්නවාද? සම්පූර්ණයෙන්ම අලුත් වීම, වචන කිහිපයක් දැනීම, "
        "හෝ දැනටමත් සංවාද කර ඇති වීම — ඒ සියල්ලම හරියි."
    ),
    "placement_intro": (
        "{language} භාෂාවෙන් ඔබට භාවිතා කළ හැකි දේ පරීක්ෂා කරමු. පාරිභෝගිකයෙකුට පිළිතුරු දෙන "
        "ආකාරයටම පිළිතුරු දෙන්න. ඔබ නොදන්නේ නම්, එය කියන්න; දඬුවමක් නැත.\n\n"
    ),
    "opening": (
        "{language} ඉගෙනුම් සැලැස්මක් ඔබේ වැඩට — {role} ලෙස — ගොඩනඟමු. "
        "ඔබේ වැඩ අත්දැකීමද සටහන් කර ගන්නෙමු.\n\n"
    ),
    "role_driver": "ටුක්-ටුක්/සංචාරක රියදුරු",
    "welcome": (
        "ඔබ මේ භාෂාවට අලුත් බව කීවේය, එබැවින් Level 1: Welcome වෙන් ආරම්භ කරන්න. "
        "මෙය ආරම්භක නිර්දේශයක් පමණයි, තහවුරු කළ කථන සහතිකයක් නොවේ."
    ),
    "roadmap_ready": (
        "ඔබේ {language} ඉගෙනුම් මාර්ගය සූදානම්. මම යෝජනා කරන්නේ Level {level} වෙන් ආරම්භ කිරීමටයි. {evidence}\n\n"
    ),
    "profile_saved": (
        "ඔබේ වැඩ අත්දැකීම සහ දේශීය දැනුම ඔබ විසින්ම විස්තර කළ පැතිකඩ තොරතුරු ලෙස සුරකින ලදී. "
        "ඔබේ පළමු ක්වෙස්ට් පහතින් ඇත. වලංගු බැජ් එකක් ලබා ගැනීමට සමත් වූ පරීක්ෂණයක් අවශ්‍යයි."
    ),
}


def writes_sinhala(text: str) -> bool:
    """True when the text uses Sinhala script, or at least two common Singlish words."""
    if _SINHALA_SCRIPT.search(text):
        return True
    words = set(_WORD.findall(text.lower()))
    return len(words & _SINGLISH_WORDS) >= 2
