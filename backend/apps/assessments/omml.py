"""Rumus Word (Insert > Equation, format OMML) -> LaTeX yang ditampilkan KaTeX di LMS.

Rumus Word disimpan sebagai XML (pecahan, pangkat, akar, integral, matriks, ...). Saat soal disalin
lalu ditempel ke kotak teks, struktur itu hilang (pecahan jadi "1/2" atau malah kosong). Karena itu
file .docx dibaca langsung dan setiap rumus diubah ke LaTeX di sini.

Hanya membaca XML (tidak pernah menjalankan apa pun). Elemen yang tidak dikenal tetap diambil
isinya, jadi rumus yang aneh paling buruk tampil kurang rapi, tidak hilang.
"""

import re

M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def m(tag):
    return f"{{{M_NS}}}{tag}"


def w(tag):
    return f"{{{W_NS}}}{tag}"


# Simbol Unicode yang sering muncul di rumus Word -> perintah LaTeX.
SYMBOLS = {
    "α": r"\alpha", "β": r"\beta", "γ": r"\gamma", "δ": r"\delta", "ε": r"\varepsilon", "ϵ": r"\epsilon",
    "ζ": r"\zeta", "η": r"\eta", "θ": r"\theta", "ϑ": r"\vartheta", "ι": r"\iota", "κ": r"\kappa",
    "λ": r"\lambda", "μ": r"\mu", "ν": r"\nu", "ξ": r"\xi", "π": r"\pi", "ρ": r"\rho", "σ": r"\sigma",
    "τ": r"\tau", "υ": r"\upsilon", "φ": r"\varphi", "ϕ": r"\phi", "χ": r"\chi", "ψ": r"\psi",
    "ω": r"\omega", "Γ": r"\Gamma", "Δ": r"\Delta", "∆": r"\Delta", "Θ": r"\Theta", "Λ": r"\Lambda",
    "Ξ": r"\Xi", "Π": r"\Pi", "Σ": r"\Sigma", "Φ": r"\Phi", "Ψ": r"\Psi", "Ω": r"\Omega",
    "×": r"\times", "÷": r"\div", "±": r"\pm", "∓": r"\mp", "⋅": r"\cdot", "·": r"\cdot", "∙": r"\cdot",
    "−": "-", "∗": "*", "≤": r"\le", "≥": r"\ge", "≦": r"\le", "≧": r"\ge", "≠": r"\neq",
    "≈": r"\approx", "≅": r"\cong", "≡": r"\equiv", "∼": r"\sim", "∝": r"\propto", "≪": r"\ll",
    "≫": r"\gg", "∞": r"\infty", "→": r"\to", "←": r"\leftarrow", "↔": r"\leftrightarrow",
    "⇒": r"\Rightarrow", "⇐": r"\Leftarrow", "⇔": r"\Leftrightarrow", "↑": r"\uparrow",
    "↓": r"\downarrow", "∈": r"\in", "∉": r"\notin", "∋": r"\ni", "⊂": r"\subset", "⊃": r"\supset",
    "⊆": r"\subseteq", "⊇": r"\supseteq", "∪": r"\cup", "∩": r"\cap", "∅": r"\emptyset",
    "∀": r"\forall", "∃": r"\exists", "¬": r"\neg", "∧": r"\wedge", "∨": r"\vee", "∠": r"\angle",
    "∡": r"\measuredangle", "△": r"\triangle", "⊥": r"\perp", "∥": r"\parallel", "∦": r"\nparallel",
    "°": r"^{\circ}", "∘": r"\circ", "…": r"\dots", "⋯": r"\cdots", "⋮": r"\vdots", "⋱": r"\ddots",
    "∂": r"\partial", "∇": r"\nabla", "√": r"\surd", "′": "'", "″": "''", "∴": r"\therefore",
    "∵": r"\because", "ℝ": r"\mathbb{R}", "ℕ": r"\mathbb{N}", "ℤ": r"\mathbb{Z}", "ℚ": r"\mathbb{Q}",
    "ℂ": r"\mathbb{C}", "ℓ": r"\ell", "ℏ": r"\hbar", "Ω": r"\Omega", "∣": "|", "‖": r"\|",
    "⟨": r"\langle", "⟩": r"\rangle", "〈": r"\langle", "〉": r"\rangle", "⌊": r"\lfloor",
    "⌋": r"\rfloor", "⌈": r"\lceil", "⌉": r"\rceil", "∑": r"\sum", "∏": r"\prod", "∫": r"\int",
    "⊕": r"\oplus", "⊗": r"\otimes", "≔": ":=", "‰": r"\text{‰}", "\u00a0": " ", "\u2009": r"\,",
    "​": "",
}  # fmt: skip
ESCAPES = {"#": r"\#", "$": r"\$", "%": r"\%", "&": r"\&", "_": r"\_", "{": r"\{", "}": r"\}",
           "\\": r"\backslash ", "~": r"\sim ", "^": r"\wedge "}  # fmt: skip
# Nama fungsi yang ditulis tegak (\sin x, \log x, \lim ...).
FUNCTIONS = {
    "sin", "cos", "tan", "cot", "sec", "csc", "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh",
    "log", "ln", "lg", "exp", "lim", "max", "min", "sup", "inf", "det", "gcd", "deg", "dim", "ker", "arg",
}  # fmt: skip
NARY = {"∑": r"\sum", "∏": r"\prod", "∐": r"\coprod", "∫": r"\int", "∬": r"\iint", "∭": r"\iiint",
        "∮": r"\oint", "⋃": r"\bigcup", "⋂": r"\bigcap", "⋁": r"\bigvee", "⋀": r"\bigwedge"}  # fmt: skip
DELIMITERS = {"(": "(", ")": ")", "[": "[", "]": "]", "{": r"\{", "}": r"\}", "|": "|", "‖": r"\|",
              "⟨": r"\langle", "⟩": r"\rangle", "〈": r"\langle", "〉": r"\rangle", "⌊": r"\lfloor",
              "⌋": r"\rfloor", "⌈": r"\lceil", "⌉": r"\rceil", "": "."}  # fmt: skip
ACCENTS = {"̂": r"\hat", "̃": r"\tilde", "̇": r"\dot", "̈": r"\ddot", "⃗": r"\vec",
           "→": r"\vec", "̄": r"\bar", "̅": r"\overline", "‾": r"\overline",
           "̆": r"\breve", "̌": r"\check", "́": r"\acute", "̀": r"\grave"}  # fmt: skip
# Matriks dalam kurung -> lingkungan matriks LaTeX yang umum (sama dengan Contekan Rumus).
MATRIX_ENVS = {("(", ")"): "pmatrix", ("[", "]"): "bmatrix", ("|", "|"): "vmatrix", ("‖", "‖"): "Vmatrix",
               ("{", "}"): "Bmatrix"}  # fmt: skip

DECIMAL_COMMA = re.compile(r"(?<=\d),(?=\d)")
COMMAND_END = re.compile(r"\\[A-Za-z]+$")


def join(pieces):
    """Gabungkan potongan LaTeX; beri spasi agar '\\sin' + 'x' tidak menjadi '\\sinx'."""
    out = ""
    for piece in pieces:
        if piece and out and COMMAND_END.search(out) and piece[0].isalpha():
            out += " "
        out += piece
    return out


def prop(element, path, default=None):
    """Nilai atribut m:val dari elemen properti, mis. prop(f, 'fPr/type')."""
    node = element
    for tag in path.split("/"):
        node = node.find(m(tag)) if node is not None else None
    if node is None:
        return default
    return node.get(m("val"), default)


def is_on(element, path):
    value = prop(element, path)
    if value is None:
        node = element
        for tag in path.split("/"):
            node = node.find(m(tag)) if node is not None else None
        return node is not None  # <m:degHide/> tanpa val = menyala
    return value.lower() in ("1", "on", "true")


def text_latex(text, normal=False):
    if normal:
        return r"\text{" + "".join(ESCAPES.get(c, c) for c in text) + "}"
    stripped = text.strip()
    if stripped in FUNCTIONS:
        return "\\" + stripped + " "
    out = "".join(SYMBOLS[c] if c in SYMBOLS else ESCAPES.get(c, c) for c in text)
    return DECIMAL_COMMA.sub("{,}", out)


def run_latex(run):
    text = "".join(t.text or "" for t in run.iter(m("t"), w("t")))
    if not text:
        return ""
    # Teks biasa di dalam rumus (Word: "Normal Text") ditulis tegak sebagai \text{...}.
    normal = run.find(f"{m('rPr')}/{m('nor')}") is not None
    if not normal and prop(run, "rPr/sty") == "p" and re.fullmatch(r"[A-Za-z]{2,}", text.strip() or "x"):
        normal = text.strip() not in FUNCTIONS
    return text_latex(text, normal=normal)


def group(latex):
    """Bungkus dengan { } bila lebih dari satu simbol (untuk dasar pangkat/indeks)."""
    latex = latex.strip()
    if len(latex) <= 1 or re.fullmatch(r"\\[A-Za-z]+", latex) or latex.startswith(r"\left"):
        return latex
    return "{" + latex + "}"


def child(element, tag):
    found = element.find(m(tag))
    return convert(found) if found is not None else ""


def rows_of(element, row_tag=None):
    """Baris eqArr (m:e) atau baris matriks (m:mr berisi m:e)."""
    if row_tag:
        return [" & ".join(convert(e) for e in row.findall(m("e"))) for row in element.findall(m(row_tag))]
    return [convert(e).replace(r"\&", "") for e in element.findall(m("e"))]


def delimiter(element):
    beg = prop(element, "dPr/begChr", "(")
    end = prop(element, "dPr/endChr", ")")
    items = element.findall(m("e"))
    # Matriks dalam kurung: ( ) -> pmatrix, | | -> vmatrix (determinan), dst.
    if len(items) == 1 and len(items[0]) and all(c.tag in (m("m"), m("ctrlPr")) for c in items[0]):
        matrix = items[0].find(m("m"))
        env = MATRIX_ENVS.get((beg, end))
        if matrix is not None and env:
            return rf"\begin{{{env}}} " + r" \\ ".join(rows_of(matrix, "mr")) + rf" \end{{{env}}}"
    # Kurung kurawal kiri saja + susunan persamaan (eqArr) atau matriks satu kolom = sistem persamaan.
    if beg == "{" and end == "" and len(items) == 1:
        content = [c for c in items[0] if c.tag != m("ctrlPr")]
        if len(content) == 1 and content[0].tag == m("eqArr"):
            return r"\begin{cases} " + r" \\ ".join(rows_of(content[0])) + r" \end{cases}"
        if len(content) == 1 and content[0].tag == m("m"):
            return r"\begin{cases} " + r" \\ ".join(rows_of(content[0], "mr")) + r" \end{cases}"
    sep = DELIMITERS.get(prop(element, "dPr/sepChr", "|"), "|")
    inner = f" {sep} ".join(convert(e) for e in items)
    return rf"\left{DELIMITERS.get(beg, beg)} {inner} \right{DELIMITERS.get(end, end)}"


def fraction(element):
    num, den = child(element, "num"), child(element, "den")
    kind = prop(element, "fPr/type", "bar")
    if kind == "lin":
        return f"{group(num)}/{group(den)}"
    if kind == "skw":
        return rf"{{}}^{{{num}}}/_{{{den}}}"
    if kind == "noBar":
        return rf"\genfrac{{}}{{}}{{0pt}}{{}}{{{num}}}{{{den}}}"
    return rf"\frac{{{num}}}{{{den}}}"


def nary(element):
    symbol = prop(element, "naryPr/chr", "∫")  # tanpa chr = integral (bawaan Word)
    out = NARY.get(symbol, SYMBOLS.get(symbol, symbol))
    sub, sup = child(element, "sub"), child(element, "sup")
    if sub and not is_on(element, "naryPr/subHide"):
        out += f"_{{{sub}}}"
    if sup and not is_on(element, "naryPr/supHide"):
        out += f"^{{{sup}}}"
    return f"{out} {child(element, 'e')}"


def function(element):
    name = child(element, "fName").strip()
    body = child(element, "e")
    if re.fullmatch(r"[A-Za-z]+", name):
        name = "\\" + name if name in FUNCTIONS else rf"\operatorname{{{name}}}"
    return join([name, " ", body]).replace("  ", " ")


def accent(element):
    command = ACCENTS.get(prop(element, "accPr/chr", "̂"), r"\hat")
    return f"{command}{{{child(element, 'e')}}}"


def bar(element):
    command = r"\overline" if prop(element, "barPr/pos", "bot") == "top" else r"\underline"
    return f"{command}{{{child(element, 'e')}}}"


def group_char(element):
    symbol = prop(element, "groupChrPr/chr", "⏟")
    top = prop(element, "groupChrPr/pos", "bot") == "top"
    body = child(element, "e")
    if symbol in ("⏟", "⏞"):
        return (r"\overbrace" if symbol == "⏞" else r"\underbrace") + f"{{{body}}}"
    command = r"\overset" if top else r"\underset"
    return f"{command}{{{SYMBOLS.get(symbol, symbol)}}}{{{body}}}"


def radical(element):
    degree = child(element, "deg").strip()
    body = child(element, "e")
    if degree and not is_on(element, "radPr/degHide"):
        return rf"\sqrt[{degree}]{{{body}}}"
    return rf"\sqrt{{{body}}}"


HANDLERS = {
    "r": run_latex,
    "f": fraction,
    "sSup": lambda e: f"{group(child(e, 'e'))}^{{{child(e, 'sup')}}}",
    "sSub": lambda e: f"{group(child(e, 'e'))}_{{{child(e, 'sub')}}}",
    "sSubSup": lambda e: f"{group(child(e, 'e'))}_{{{child(e, 'sub')}}}^{{{child(e, 'sup')}}}",
    "sPre": lambda e: f"{{}}_{{{child(e, 'sub')}}}^{{{child(e, 'sup')}}}{child(e, 'e')}",
    "rad": radical,
    "nary": nary,
    "d": delimiter,
    "func": function,
    "limLow": lambda e: f"{group(child(e, 'e'))}_{{{child(e, 'lim')}}}",
    "limUpp": lambda e: f"{group(child(e, 'e'))}^{{{child(e, 'lim')}}}",
    "acc": accent,
    "bar": bar,
    "groupChr": group_char,
    "m": lambda e: r"\begin{matrix} " + r" \\ ".join(rows_of(e, "mr")) + r" \end{matrix}",
    "eqArr": lambda e: r"\begin{gathered} " + r" \\ ".join(rows_of(e)) + r" \end{gathered}",
}


def convert(element):
    tag = element.tag
    if tag == w("r"):  # teks Word biasa yang terselip di dalam rumus
        return text_latex("".join(t.text or "" for t in element.iter(w("t"))))
    if isinstance(tag, str) and tag.startswith(f"{{{M_NS}}}"):
        name = tag.split("}", 1)[1]
        if name.endswith("Pr"):
            return ""  # properti (fPr, dPr, ctrlPr, ...) bukan isi
        handler = HANDLERS.get(name)
        if handler:
            return handler(element)
    # oMath, e, num, den, box, borderBox, phant, dan elemen lain: ambil isinya.
    return join(convert(c) for c in element)


def omml_to_latex(element):
    """Elemen m:oMath / m:oMathPara -> teks LaTeX (tanpa tanda $)."""
    if element.tag == m("oMathPara"):
        return r" \\ ".join(omml_to_latex(o) for o in element.findall(m("oMath")))
    latex = convert(element)
    return re.sub(r"\s+", " ", latex).strip()
