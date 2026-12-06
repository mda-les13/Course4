"""Сборка курсовой работы в .docx из черновиков thesis/*.md по образцу оформления из Пример/.

Оформление (снято с образца): A4, поля 30/10/20/20 мм (левое/правое/верхнее/нижнее), Times New Roman 14,
межстрочный интервал 1,5, абзацный отступ 1,25 см, выравнивание по ширине; заголовки глав — по центру,
полужирные, малые прописные, 16 пт, каждая глава с новой страницы; подписи рисунков — по центру полужирным,
подписи таблиц — над таблицей слева. Номера страниц внизу по центру, на титульном листе номера нет.

Что делает скрипт:
- переводит Markdown в абзацы Word (заголовки, абзацы, списки, таблицы, рисунки, формулы с номером справа);
- заменяет метки [src:Ключ] номерами источников по порядку первого упоминания и строит список источников
  из thesis/06-references.md;
- пропускает служебные заметки черновиков (строки «> …»); пометки [TODO: …] выделяет жёлтым, чтобы их
  было видно в Word;
- вставляет титульный лист и поле оглавления; если установлен Microsoft Word, скрипт сам обновляет
  оглавление и номера страниц (--no-word — не обновлять; тогда Word предложит это при открытии).

  .venv/Scripts/python thesis/build_docx.py            # → «Курсовая работа.docx» в корне проекта
"""

from __future__ import annotations

import argparse
import re
import subprocess
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_COLOR_INDEX, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt, Twips

THESIS = Path(__file__).resolve().parent
ROOT = THESIS.parent
CHAPTERS = ["00-introduction.md", "01-problem.md", "02-dataset.md", "03-model.md", "04-app.md", "05-conclusion.md"]
APPENDICES = ["07-appendix.md"]  # после списка источников

TITLE = {
    "ministry": "МИНИСТЕРСТВО ОБРАЗОВАНИЯ РЕСПУБЛИКИ БЕЛАРУСЬ",
    "university": "БЕЛОРУССКИЙ ГОСУДАРСТВЕННЫЙ УНИВЕРСИТЕТ",
    "faculty": "ФАКУЛЬТЕТ ПРИКЛАДНОЙ МАТЕМАТИКИ И ИНФОРМАТИКИ",
    "department": "Кафедра информационных систем управления",
    "topic": "ЯЗЫКОВАЯ МОДЕЛЬ ДЛЯ ОЦЕНКИ ПРОГРАММНОГО КОДА НА ЯЗЫКЕ C#",
    "student": ["Ласого Ивана Максимовича", "обучающегося 4 курса специальности", "«Прикладная информатика»"],
    "supervisor": ["Научный руководитель:", "кандидат технических наук, доцент", "В.В. Мацкевич"],
    "city": "Минск, 2026",
}

# Формулы для редактора формул Word: линейная запись (UnicodeMath) по номеру формулы в тексте.
FA = "⁡"  # «применение функции» для log, ln, max
EQUATIONS = {
    "2.1": "CC=1+d",
    "2.2": f"V=N∙log_2{FA}(η_1+η_2)",
    "2.3": f"MI=max{FA}(0, (171−5,2∙ln{FA}V−0,23∙CC−16,2∙ln{FA}L)∙100/171)",
    "2.4": 's(x)={█(10,&"при " x≤g;@10∙(b−x)/(b−g),&"при " g<x<b;@0,&"при " x≥b)┤',
    "2.5": "S=(∑_k▒〖w_k∙s_k〗)/(∑_k▒w_k )",
    "3.1": "h=(∑_i▒〖m_i∙h_i〗)/(∑_i▒m_i )",
    "3.2": "L=(∑_n▒∑_k▒〖c_nk∙(ŷ_nk−y_nk )^2〗)/(∑_n▒∑_k▒c_nk )",
}

SRC = re.compile(r"\[src:([A-Za-z0-9_]+)\]")
INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\[TODO:[^\]]*\])")
FORMULA = re.compile(r"^(?P<body>.+?),?\s*\((?P<num>\d+\.\d+)\)$")


# ---------- источники ----------

def load_references() -> dict[str, str]:
    refs = {}
    for line in (THESIS / "06-references.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"\|\s*`\[src:([^\]]+)\]`\s*\|\s*(.+?)\s*\|\s*$", line)
        if m:
            refs[m.group(1)] = m.group(2)
    return refs


class Citations:
    """Номера источников по порядку первого упоминания."""

    def __init__(self, refs: dict[str, str]):
        self.refs = refs
        self.order: list[str] = []

    def number(self, key: str) -> str:
        if key not in self.refs:
            print(f"  ! нет источника для метки [src:{key}]")
            return f"[?{key}]"
        if key not in self.order:
            self.order.append(key)
        return str(self.order.index(key) + 1)

    def replace(self, text: str) -> str:
        text = SRC.sub(lambda m: f"[{self.number(m.group(1))}]", text)
        # «[3], [5]» и «[3] [5]» → «[3, 5]»
        return re.sub(r"\[(\d+(?:, \d+)*)\](?:,? \[(\d+)\])+",
                      lambda m: "[" + ", ".join(re.findall(r"\d+", m.group(0))) + "]", text)


# ---------- оформление ----------

def setup(doc: Document) -> None:
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.left_margin, sec.right_margin, sec.top_margin, sec.bottom_margin = Mm(30), Mm(10), Mm(20), Mm(20)

    normal = doc.styles["Normal"]
    set_font(normal)
    normal.font.size = Pt(14)
    pf = normal.paragraph_format
    pf.line_spacing = 1.5
    pf.first_line_indent = Cm(1.25)  # абзацный отступ 1,25 см
    pf.space_after = Pt(0)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    for name, size, center in [("Heading 1", 16, True), ("Heading 2", 14, False)]:
        st = doc.styles[name]
        set_font(st)
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = None
        st.font.small_caps = center
        st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
        st.paragraph_format.first_line_indent = Cm(1.25) if not center else Cm(0)
        st.paragraph_format.space_before = Pt(12)
        st.paragraph_format.space_after = Pt(12)
        st.paragraph_format.keep_with_next = True
        st.paragraph_format.line_spacing = 1.5

    # Стили оглавления: без выравнивания по ширине и абзацного отступа (Word берёт их по имени «toc N»).
    for level, indent in [(1, 0), (2, 0.6)]:
        st = doc.styles.add_style(f"toc {level}", WD_STYLE_TYPE.PARAGRAPH)
        st.base_style = normal
        st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        st.paragraph_format.first_line_indent = Cm(0)
        st.paragraph_format.left_indent = Cm(indent)
        st.paragraph_format.space_after = Pt(0)
        # Встроенный стиль Word: идентификатор TOC1/TOC2 и без признака пользовательского стиля.
        st.element.set(qn("w:styleId"), f"TOC{level}")
        if st.element.get(qn("w:customStyle")) is not None:
            del st.element.attrib[qn("w:customStyle")]

    # номера страниц внизу по центру; на титульном листе — нет
    sec.different_first_page_header_footer = True
    p = sec.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    field(p, "PAGE")


def set_font(style, name: str = "Times New Roman") -> None:
    """Явный шрифт для всех алфавитов; атрибуты шрифтов темы удаляются — иначе они важнее явного шрифта."""
    rpr = style.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    for attr in ["w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"]:
        if fonts.get(qn(attr)) is not None:
            del fonts.attrib[qn(attr)]
    for attr in ["w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"]:
        fonts.set(qn(attr), name)


def field(paragraph, instr: str, placeholder: str = "", dirty: bool = False) -> None:
    """Поле Word: begin → код поля → separate → результат (placeholder) → end, каждое в своём фрагменте.
    Заглушка стоит внутри поля, поэтому по ней работает «Обновить поле»; dirty — Word предлагает обновить поле
    при открытии документа."""
    def fld_char(kind: str) -> None:
        el = OxmlElement("w:fldChar")
        el.set(qn("w:fldCharType"), kind)
        if kind == "begin" and dirty:
            el.set(qn("w:dirty"), "true")
        paragraph.add_run()._r.append(el)

    fld_char("begin")
    code = OxmlElement("w:instrText")
    code.set(qn("xml:space"), "preserve")
    code.text = f" {instr} "
    paragraph.add_run()._r.append(code)
    fld_char("separate")
    if placeholder:
        paragraph.add_run(placeholder).font.highlight_color = WD_COLOR_INDEX.YELLOW
    fld_char("end")


def plain(doc: Document, text: str = "", align=WD_ALIGN_PARAGRAPH.CENTER, bold: bool = False, size: int | None = None,
          indent: bool = False):
    p = doc.add_paragraph()
    p.alignment = align
    if not indent:
        p.paragraph_format.first_line_indent = Cm(0)
    if text:
        r = p.add_run(text)
        r.bold = bold
        if size:
            r.font.size = Pt(size)
    return p


def page_break(doc: Document) -> None:
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def add_inline(p, text: str, cites: Citations, size: int | None = None) -> None:
    """Текст абзаца с **полужирным**, `кодом`, [TODO] и ссылками на источники."""
    # Тире — короткое «–» (как автозамена Word « - »), по требованию руководителя; в черновиках — «—».
    text = cites.replace(text).replace("—", "–")
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            r = p.add_run(part[2:-2])
            r.bold = True
        elif part.startswith("`") and part.endswith("`"):
            # Имена из кода в тексте — тем же Times New Roman (моноширинный шрифт только в листингах).
            r = p.add_run(part[1:-1])
        elif part.startswith("[TODO:"):
            r = p.add_run(part)
            r.font.highlight_color = WD_COLOR_INDEX.YELLOW
        else:
            r = p.add_run(part)
        if size:
            r.font.size = Pt(size)


# ---------- элементы текста ----------

def title_page(doc: Document) -> None:
    t = TITLE
    for key in ["ministry", "university", "faculty"]:
        plain(doc, t[key], size=14)
    plain(doc, t["department"])
    for _ in range(5):
        plain(doc)
    plain(doc, t["topic"], bold=True)
    plain(doc, "Курсовая работа")
    for _ in range(3):
        plain(doc)
    for line in t["student"]:
        p = plain(doc, line, align=WD_ALIGN_PARAGRAPH.LEFT)
        p.paragraph_format.left_indent = Cm(9)
    plain(doc)
    for line in t["supervisor"]:
        p = plain(doc, line, align=WD_ALIGN_PARAGRAPH.LEFT)
        p.paragraph_format.left_indent = Cm(9)
        if line.startswith("[TODO"):
            p.runs[0].font.highlight_color = WD_COLOR_INDEX.YELLOW
    for _ in range(4):
        plain(doc)
    plain(doc, t["city"])
    page_break(doc)


def toc(doc: Document) -> None:
    plain(doc, "ОГЛАВЛЕНИЕ", bold=True)
    p = plain(doc, align=WD_ALIGN_PARAGRAPH.LEFT)
    field(p, 'TOC \\o "1-2" \\h \\z \\u', placeholder="Оглавление: правый щелчок → «Обновить поле».", dirty=True)


def update_fields_in_word(path: Path) -> bool:
    """Открыть документ в установленном Microsoft Word: перенабрать формулы в редакторе формул (EQUATIONS),
    обновить оглавление и номера страниц, сохранить.

    Без Word (или при ошибке) документ остаётся с полем-заглушкой, и Word предложит обновить его при открытии;
    формулы тогда остаются текстом с номером справа.
    """
    eqs = "".join(f"  $eqs['{n}'] = '{lin.replace(chr(39), chr(39) * 2)}#({n})'\n" for n, lin in EQUATIONS.items())
    script = (
        "$ErrorActionPreference = 'Stop'\n"
        "$w = New-Object -ComObject Word.Application\n"
        "$w.Visible = $false\n"
        "$w.DisplayAlerts = 0\n"
        "try {\n"
        "  $d = $w.Documents.Open($args[0], $false, $false)\n"
        "  $eqs = [ordered]@{}\n" + eqs +
        # Абзац «<tab>текст<tab>(N)» → выключная формула редактора Word, номер справа через «#(N)».
        "  foreach ($num in $eqs.Keys) {\n"
        "    $r = $d.Content\n"
        "    while ($r.Find.Execute(\"($num)\")) {\n"
        "      $p = $r.Paragraphs(1).Range\n"
        "      if ($p.Text.StartsWith(\"`t\") -and $p.OMaths.Count -eq 0) {\n"
        "        $p.ParagraphFormat.TabStops.ClearAll(); $p.ParagraphFormat.Alignment = 1\n"
        "        $p.ParagraphFormat.FirstLineIndent = 0\n"
        "        $body = $d.Range($p.Start, $p.End - 1); $body.Text = $eqs[$num]\n"
        "        $m = $d.OMaths.Add($body); $m.OMaths(1).Type = 0; $m.OMaths(1).BuildUp()\n"
        "        break\n"
        "      }\n"
        "      $r.Collapse(0)\n"
        "    }\n"
        "  }\n"
        "  foreach ($t in $d.TablesOfContents) { $t.Update() }\n"
        "  $d.Fields.Update() | Out-Null\n"
        "  foreach ($t in $d.TablesOfContents) { $t.UpdatePageNumbers() }\n"
        "  $d.Save()\n"
        "  $d.Close()\n"
        "} finally { $w.Quit() }\n"
    )
    ps1 = Path(tempfile.gettempdir()) / "cq_update_toc.ps1"
    ps1.write_text(script, encoding="utf-8-sig")  # BOM — чтобы PowerShell 5 прочитал скрипт как UTF-8
    try:
        res = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1), str(path)],
                             capture_output=True, timeout=300)
        return res.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def heading(doc: Document, text: str, level: int, first: list[bool]) -> None:
    if level == 1:
        if not first[0]:
            page_break(doc)
        first[0] = False
        p = doc.add_paragraph(style="Heading 1")
        if text.startswith("ПРИЛОЖЕНИЕ"):
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT  # как в образце
        parts = text.split("\n")
        for i, part in enumerate(parts):
            r = p.add_run(part)
            if i < len(parts) - 1:
                r.add_break()
    else:
        doc.add_paragraph(text, style="Heading 2")


def table(doc: Document, rows: list[list[str]], cites: Citations) -> None:
    header, body = rows[0], [r for r in rows[1:] if not all(re.fullmatch(r":?-{2,}:?", c) for c in r)]
    t = doc.add_table(rows=1 + len(body), cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate([header, *body]):
        for j, cell_text in enumerate(row[:len(header)]):
            cell = t.cell(i, j)
            p = cell.paragraphs[0]
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing = 1.0
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            add_inline(p, cell_text, cites, size=12)
            if i == 0:
                for r in p.runs:
                    r.bold = True
    plain(doc)  # отступ после таблицы


def image(doc: Document, path: Path) -> None:
    p = plain(doc)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Cm(16.5))


def formula(doc: Document, body: str, num: str, cites: Citations) -> None:
    """Формула с номером справа, по пустой строке до и после. Если для номера есть запись в EQUATIONS,
    при обновлении в Word она перенабирается в редакторе формул (выключная формула, номер через «#»)."""
    plain(doc)
    p = plain(doc, align=WD_ALIGN_PARAGRAPH.LEFT)
    stops = p.paragraph_format.tab_stops
    stops.add_tab_stop(Cm(8.5), WD_TAB_ALIGNMENT.CENTER)
    stops.add_tab_stop(Cm(17), WD_TAB_ALIGNMENT.RIGHT)
    p.add_run("\t")
    add_inline(p, body.rstrip(","), cites)
    p.add_run(f"\t({num})")
    plain(doc)


def paragraph(doc: Document, text: str, cites: Citations) -> None:
    if re.match(r"^Рисунок \d+\.\d+ [–-] ", text):
        p = plain(doc, bold=True)
        add_inline(p, text, cites)
        for r in p.runs:
            r.bold = True
        return
    if re.match(r"^(Таблица \d+\.\d+|Листинг [А-ЯA-Z]\.\d+) [–-] ", text):
        p = plain(doc, align=WD_ALIGN_PARAGRAPH.LEFT)
        p.paragraph_format.keep_with_next = True
        add_inline(p, text, cites)
        return
    m = FORMULA.match(text)
    if m and "=" in m.group("body") and len(text) < 160:
        formula(doc, m.group("body"), m.group("num"), cites)
        return
    p = doc.add_paragraph()
    if text.startswith("где "):
        p.paragraph_format.first_line_indent = Cm(0)
    add_inline(p, text, cites)


def listing(doc: Document, spec: str) -> None:
    """«@listing путь | начало | конец»: строки файла проекта от первой, совпавшей с «начало», до первой,
    совпавшей с «конец» (не включая); код — моноширинным шрифтом 9 пт с одинарным интервалом."""
    parts = [x.strip() for x in spec.split("|")]
    path, start = ROOT / parts[0], re.compile(parts[1])
    end = re.compile(parts[2]) if len(parts) > 2 and parts[2] else None
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    i = next((k for k, l in enumerate(lines) if start.search(l)), None)
    if i is None:
        raise ValueError(f"листинг: в {parts[0]} нет строки «{parts[1]}»")
    j = next((k for k in range(i + 1, len(lines)) if end and end.search(lines[k])), len(lines))
    chunk = lines[i:j]
    while chunk and not chunk[-1].strip():
        chunk.pop()
    indent = min((len(l) - len(l.lstrip()) for l in chunk if l.strip()), default=0)
    for k, line in enumerate(chunk):
        p = plain(doc, align=WD_ALIGN_PARAGRAPH.LEFT)
        pf = p.paragraph_format
        pf.line_spacing = 1.0
        # Висячий отступ: перенесённая часть длинной строки сдвинута вправо и не путается со следующей строкой.
        pf.left_indent = Cm(1)
        pf.first_line_indent = Cm(-1)
        if k < len(chunk) - 1 and k < 2:
            pf.keep_with_next = True  # не отрывать начало листинга от подписи
        r = p.add_run(line[indent:].replace("\t", "    ").replace("—", "–") or " ")
        r.font.name = "Courier New"
        r.font.size = Pt(9)
        # Размер знака абзаца — тоже 9 пт, иначе пустые строки кода получают высоту 14-пунктовой строки.
        mark = p._p.get_or_add_pPr().get_or_add_rPr() if hasattr(p._p.get_or_add_pPr(), "get_or_add_rPr") else None
        if mark is None:
            ppr = p._p.get_or_add_pPr()
            mark = ppr.find(qn("w:rPr"))
            if mark is None:
                mark = OxmlElement("w:rPr")
                ppr.append(mark)
        for tag in ("w:sz", "w:szCs"):
            el = OxmlElement(tag)
            el.set(qn("w:val"), "18")
            mark.append(el)
    plain(doc)


def list_item(doc: Document, marker: str, text: str, cites: Citations) -> None:
    p = doc.add_paragraph()
    add_inline(p, ("- " if marker in "-*" else f"{marker} ") + text, cites)


# ---------- разбор Markdown ----------

def render(doc: Document, md: str, base: Path, cites: Citations, first: list[bool]) -> None:
    lines = md.splitlines()
    i = 0
    buf: list[str] = []

    def flush():
        if buf:
            paragraph(doc, " ".join(s.strip() for s in buf), cites)
            buf.clear()

    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s:
            flush()
        elif s.startswith(">"):
            flush()  # служебные заметки черновика
        elif s.startswith("# "):
            flush()
            text = s[2:].strip()
            if text.startswith("ГЛАВА") and i + 1 < len(lines) and lines[i + 1].strip():
                text += "\n" + lines[i + 1].strip()
                i += 1
            heading(doc, text, 1, first)
        elif s.startswith("## "):
            flush()
            heading(doc, s[3:].strip(), 2, first)
        elif s.startswith("@listing "):
            flush()
            listing(doc, s[len("@listing "):])
        elif s.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            table(doc, rows, cites)
            continue
        elif m := re.match(r"^!\[[^\]]*\]\(([^)]+)\)$", s):
            flush()
            image(doc, (base / m.group(1)).resolve())
        elif m := re.match(r"^([-*]|\d+\.)\s+(.*)$", s):
            flush()
            marker, text = m.group(1), [m.group(2)]
            i += 1
            while i < len(lines) and lines[i].startswith("  ") and lines[i].strip() \
                    and not re.match(r"^\s*([-*]|\d+\.)\s", lines[i]):
                text.append(lines[i].strip())
                i += 1
            list_item(doc, marker, " ".join(text), cites)
            continue
        else:
            buf.append(line)
        i += 1
    flush()


def references(doc: Document, cites: Citations, first: list[bool]) -> None:
    heading(doc, "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ", 1, first)
    unused = [k for k in cites.refs if k not in cites.order]
    if unused:
        print("  ! источники без ссылок в тексте (в список не включены):", ", ".join(unused))
    for n, key in enumerate(cites.order, 1):
        p = doc.add_paragraph()
        entry = re.sub(r"P\. (\d+)-(\d+)", r"P. \1–\2", cites.refs[key].replace(" - ", " – "))
        p.add_run(f"{n}. {entry}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-o", "--output", default=str(ROOT / "Курсовая работа.docx"))
    ap.add_argument("--no-word", action="store_true", help="не обновлять оглавление через Microsoft Word")
    args = ap.parse_args()

    doc = Document()
    setup(doc)
    cites = Citations(load_references())
    title_page(doc)
    toc(doc)
    first = [False]  # первая глава тоже с новой страницы (после оглавления)
    for name in CHAPTERS:
        render(doc, (THESIS / name).read_text(encoding="utf-8"), THESIS, cites, first)
    references(doc, cites, first)
    for name in APPENDICES:
        render(doc, (THESIS / name).read_text(encoding="utf-8"), THESIS, cites, first)
    doc.save(args.output)
    if not args.no_word:
        ok = update_fields_in_word(Path(args.output).resolve())
        print("Оглавление обновлено в Word." if ok else
              "  ! Word недоступен или файл открыт: оглавление обновится при открытии документа (F9).")
    todo = sum((THESIS / n).read_text(encoding="utf-8").count("[TODO:") for n in CHAPTERS + APPENDICES)
    print(f"Готово: {args.output}; источников: {len(cites.order)}; пометок TODO: {todo}")


if __name__ == "__main__":
    main()
