"""Reversible Hindi spelling for native assembler records and linker symbols."""
import re

import hindi as h


DIRECTIVES = {
    ".text": ".कोड", ".data": ".डेटा", ".bss": ".अप्रारंभित", ".section": ".खंड",
    ".globl": ".सार्वजनिक", ".global": ".सर्वत्र", ".local": ".स्थानीय",
    ".hidden": ".गुप्त", ".weak": ".दुर्बल", ".extern": ".बाहरी",
    ".def": ".परिभाषा", ".scl": ".संग्रहवर्ग", ".type": ".प्रकार",
    ".endef": ".परिभाषांत", ".size": ".आकार", ".set": ".निर्धारित",
    ".equ": ".समतुल्य", ".intel_syntax": ".इंटेल_वाक्यविन्यास",
    ".file": ".फ़ाइल", ".loc": ".स्थान", ".ident": ".पहचान",
    ".p2align": ".घात_संरेखण", ".balign": ".बाइट_संरेखण", ".align": ".संरेखण",
    ".byte": ".बाइट", ".short": ".लघु", ".word": ".शब्द", ".long": ".दीर्घ",
    ".quad": ".चतुर्शब्द", ".zero": ".शून्य", ".space": ".स्थान_आरक्षित",
    ".ascii": ".अक्षर", ".asciz": ".शून्यांत_अक्षर", ".string": ".पाठ",
    ".secrel32": ".खंड_सापेक्ष३२", ".comm": ".साझा", ".lcomm": ".स्थानीय_साझा",
    ".seh_proc": ".अपवाद_प्रक्रिया", ".seh_endproc": ".अपवाद_प्रक्रियांत",
    ".seh_stackalloc": ".ढेर_आवंटन", ".seh_endprologue": ".प्रस्तावनांत",
    ".seh_pushreg": ".रजिस्टर_सहेजो", ".seh_setframe": ".ढाँचा_निर्धारित",
    ".cfi_startproc": ".वापसी_प्रक्रिया", ".cfi_endproc": ".वापसी_प्रक्रियांत",
    ".cfi_def_cfa_offset": ".ढाँचा_विस्थापन", ".cfi_def_cfa_register": ".ढाँचा_रजिस्टर",
    ".cfi_offset": ".विस्थापन", ".cfi_def_cfa": ".ढाँचा_पता",
    ".addrsig": ".पता_हस्ताक्षर", ".addrsig_sym": ".पता_चिह्न",
}
WORDS = {
    "noprefix": "बिना_उपसर्ग", "is_stmt": "कथन", "prologue_end": "प्रस्तावना_अंत",
    "epilogue_begin": "उपसंहार_आरंभ", "offset": "विस्थापन", "@function": "@फलन",
    "@object": "@वस्तु", "@progbits": "@डेटा", "@feat.00": "@विशेषता.००",
    ".rdata": ".केवल_पठन", ".rodata": ".पठनीय_डेटा", ".bhash": ".भाष",
    ".debug_abbrev": ".दोषजाँच_संक्षेप", ".debug_info": ".दोषजाँच_सूचना",
    ".debug_str": ".दोषजाँच_पाठ", ".debug_pubnames": ".दोषजाँच_सार्वजनिक_नाम",
    ".debug_pubtypes": ".दोषजाँच_सार्वजनिक_प्रकार", ".debug_line": ".दोषजाँच_पंक्ति",
    ".note.GNU-stack": ".टिप्पणी.ग्नू_ढेर",
    "main": "मुख्य", "bhash_entry": "भाष_प्रवेश", "bhash_is_type": "प्रकार_जाँच",
    "bhash_any_equal": "समानता_जाँच", "bhash_debug_schema": "दोषजाँच_संरचना",
    "bh_value_same": "मान_समान", "bh_trace_enter": "अनुसरण_प्रवेश",
    "bh_trace_leave": "अनुसरण_निकास", "bh_trace_at": "अनुसरण_स्थान",
    "bh_roots_push": "मूल_सहेजो", "bh_roots_pop": "मूल_निकालो",
    "bh_print_int": "पूर्णांक_छापो", "bh_print_end": "छपाई_समाप्त",
    "__main": "मुख्य_आरंभ", "bh_runtime_abi_v18": "कार्यकाल_द्विआधारी_अंतरफलक_संस्करण१८",
    "bh_runtime_init": "कार्यकाल_आरंभ", "bh_application_arguments": "अनुप्रयोग_तर्क",
    "bh_exception_configure": "अपवाद_व्यवस्था", "bh_static_roots_configure": "स्थिर_मूल_व्यवस्था",
    "bh_print_licenses_if_requested": "अनुरोध_पर_अनुज्ञप्तियाँ_छापो",
    "bh_print_build_info_if_requested": "अनुरोध_पर_निर्माण_सूचना_छापो",
    "bh_run": "चलाओ", "bh_shutdown": "कार्यकाल_समाप्त",
    "bfn": "फलन", ".LBB": ".खंड", ".Lfunc_begin": ".फलन_आरंभ",
    ".Lfunc_end": ".फलन_अंत", ".Ltmp": ".अस्थायी", ".Ltext": ".पाठ",
    ".Lbox_types": ".पेटी_प्रकार", ".Lbox_info": ".पेटी_सूचना",
    ".Lbox_refs": ".पेटी_संदर्भ", ".Lbox_gc": ".पेटी_सफाई", ".Lbox_name": ".पेटी_नाम",
    ".Lstatic_roots": ".स्थिर_मूल", ".Lbhash_build_info": ".भाष_निर्माण_सूचना",
    ".Lsection_abbrev": ".खंड_संक्षेप", ".Lsection_info": ".खंड_सूचना",
    ".Lcu_begin": ".संकलन_आरंभ", ".Ldebug_info_start": ".दोषजाँच_आरंभ",
    ".Ldebug_info_end": ".दोषजाँच_अंत", ".Linfo_string": ".सूचना_पाठ",
    ".LpubNames_start": ".सार्वजनिक_नाम_आरंभ", ".LpubNames_end": ".सार्वजनिक_नाम_अंत",
    ".LpubTypes_start": ".सार्वजनिक_प्रकार_आरंभ", ".LpubTypes_end": ".सार्वजनिक_प्रकार_अंत",
    ".Lsection_line": ".खंड_पंक्ति", ".Lline_table_start": ".पंक्ति_सारणी_आरंभ",
    ".Lvtable": ".आभासी_सारणी", ".Litable": ".अंतरफलक_सारणी",
    ".Ltypes": ".प्रकार", ".Ltypeinfo": ".प्रकार_सूचना", ".Lrefs": ".संदर्भ",
    ".Lclassname": ".वर्ग_नाम", ".Lclass": ".वर्ग",
}
REVERSE = {value: key for key, value in WORDS.items()}
REVERSE_DIRECTIVES = {value: key for key, value in DIRECTIVES.items()}
QUOTED = r'"(?:\\.|[^"\\])*"'
ENGLISH = re.compile(QUOTED + r"|[a-zA-Z_.$@][a-zA-Z_.$@0-9]*|" + h.NUMBER)
HINDI = re.compile(QUOTED + r"|चिह्न\{[^}]+\}|" + h.NUMBER + r"|[ऀ-ॿ_.$@][ऀ-ॿ_.$@0-9]*")


def codes(text):
    return ".".join(str(ord(c)) for c in text).translate(h.TO_HINDI)


def decode_codes(text):
    return "".join(chr(h.number(n)) for n in text.split("."))


def symbol(name):
    if name in WORDS:
        return WORDS[name]
    stem, suffix = re.fullmatch(r"(.*?)([0-9]+(?:_[0-9]+)*)?", name).groups()
    if suffix and stem in WORDS:
        return WORDS[stem] + suffix.translate(h.TO_HINDI)
    return "चिह्न{" + codes(name) + "}"


def literal(text):
    """Keep the original string contents, including escaped bytes, for the linker."""
    body = text[1:-1]
    if re.fullmatch(r"(?:\\[0-7]{3})+", body):
        try:
            decoded = bytes(int(n, 8) for n in body.split("\\")[1:]).decode()
        except UnicodeDecodeError:
            pass
        else:
            if re.fullmatch(r"[ऀ-ॿ]+", decoded):
                return '"' + decoded + '"'
    body = re.sub(r'\\\\|\\"|\\[a-zA-Z]|[a-zA-Z]+',
                  lambda m: "\\{" + codes(m[0]) + "}" if m[0][-1].isalpha() else m[0], body)
    return '"' + body.translate(h.TO_HINDI) + '"'


def english_literal(text):
    body = text[1:-1]
    if re.fullmatch(r"[ऀ-ॿ]+", body):
        body = "".join(f"\\{b:03o}" for b in body.encode())
    body = re.sub(r"\\\{([^}]+)\}", lambda m: decode_codes(m[1]), body)
    return '"' + body.translate(h.TO_ASCII) + '"'


def to_hindi(text, directive=False):
    def token(match):
        word = match[0]
        if word.startswith('"'):
            if word.startswith('".L'):
                return '"' + to_hindi(word[1:-1]) + '"'
            return literal(word)
        if word[0].isdigit():
            return str(h.number(word)).translate(h.TO_HINDI)
        if directive and match.start() == 0 and word in DIRECTIVES:
            return DIRECTIVES[word]
        if word.lower() in h.HINDI_REGS:
            return h.HINDI_REGS[word.lower()]
        return symbol(word)

    return ENGLISH.sub(token, text)


def to_english(text, directive=False):
    def token(match):
        word = match[0]
        if word.startswith('"'):
            if word.startswith('".'):
                return '"' + to_english(word[1:-1]) + '"'
            return english_literal(word)
        if word.startswith("चिह्न{"):
            name = decode_codes(word.removeprefix("चिह्न{")[:-1])
            if not re.fullmatch(r"[a-zA-Z_.$@][a-zA-Z_.$@0-9]*", name):
                raise ValueError("गलत चिह्न")
            return name
        if word[0].isdigit():
            return str(h.number(word))
        if directive and match.start() == 0 and word in REVERSE_DIRECTIVES:
            return REVERSE_DIRECTIVES[word]
        if word in REVERSE:
            return REVERSE[word]
        stem, suffix = re.fullmatch(r"(.*?)([0-9०-९]+(?:_[0-9०-९]+)*)?", word).groups()
        if suffix and stem in REVERSE:
            return REVERSE[stem] + suffix.translate(h.TO_ASCII)
        return word

    return HINDI.sub(token, text)
