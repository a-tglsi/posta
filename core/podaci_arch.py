"""
Generování podacího archu nad oficiální PDF šablonou ČP.

Strategie:
1. Otevřeme šablonu (1 stránka, 10 adresátů).
2. Pro každou stránku archu vytvoříme kopii šablony.
3. Smažeme všechny AcroForm widgety (přepínače, textová pole) – tisk pak nezávisí na PDF readeru.
4. Na souřadnice původních polí přímo nakreslíme text.
5. Polí Dobírka/Udaná cena/Platební symbol/Doplňkové služby se NEVYPLŇUJÍ
   (zůstanou prázdná – uživatel je doplní ručně, pokud je třeba).
"""
from __future__ import annotations

import io
import os
from typing import Dict, List, Optional

import fitz  # PyMuPDF

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")
TEMPLATE_PATH = os.path.join(TEMPLATE_DIR, "podaci-arch-dobirka.pdf")

FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts")
FONT_REGULAR = os.path.join(FONT_DIR, "DejaVuSans.ttf")
FONT_BOLD = os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf")

ROWS_PER_PAGE = 10


def _adresat_text(rec: Dict[str, str]) -> str:
    """Sestaví víceřádkový text adresáta pro vyplnění do pole Adresát_N."""
    parts: List[str] = []

    jmeno = (rec.get("jmeno") or "").strip()
    prijmeni = (rec.get("prijmeni") or "").strip()
    nazev = (rec.get("nazev") or "").strip()
    first_line = " ".join(p for p in (jmeno, prijmeni) if p).strip()
    if first_line and nazev:
        parts.append(first_line)
        parts.append(nazev)
    elif first_line:
        parts.append(first_line)
    elif nazev:
        parts.append(nazev)

    ulice = (rec.get("ulice") or "").strip()
    if ulice:
        parts.append(ulice)

    psc = (rec.get("psc") or "").strip()
    mesto = (rec.get("mesto") or "").strip()
    psc_mesto = (psc + " " + mesto).strip()
    if psc_mesto:
        parts.append(psc_mesto)

    posta = (rec.get("posta") or "").strip()
    if posta and posta != mesto:
        parts.append(posta)

    return "\n".join(parts)


def _collect_field_rects(page: fitz.Page) -> Dict[str, fitz.Rect]:
    """Vrátí slovník {field_name: rect} pro všechny textové widgety na stránce."""
    rects: Dict[str, fitz.Rect] = {}
    for w in page.widgets() or []:
        if w.field_type_string == "Text" and w.field_name:
            rects[w.field_name] = fitz.Rect(w.rect)
    return rects


def _delete_widgets(page: fitz.Page) -> None:
    """Smaže všechny widgety (textová pole i přepínače) na stránce."""
    # Iterace musí být přes seznam, protože update_widget mění strom anotací
    widgets = list(page.widgets() or [])
    for w in widgets:
        try:
            page.delete_widget(w)
        except Exception:
            pass


def _draw_in_rect(
    page: fitz.Page,
    rect: fitz.Rect,
    text: str,
    fontname: str = "dv",
    fontsize: float = 10.0,
    align: int = fitz.TEXT_ALIGN_LEFT,
    padding: float = 2.0,
) -> None:
    """Vykreslí text do obdélníku. Víceřádkový → textbox; jednořádkový mělký → insert_text."""
    if not text:
        return
    r = fitz.Rect(rect.x0 + padding, rect.y0 + padding, rect.x1 - padding, rect.y1 - padding)

    # Pokud je rect nízký (jeden řádek), použij insert_text – textbox by neprošel
    if r.height < fontsize * 1.4 or "\n" not in text:
        # Baseline ~ y1 - fontsize*0.25 (sedíme uvnitř rectu)
        baseline_y = rect.y1 - max(2.0, (rect.height - fontsize) / 2)
        # Pro horizontální zarovnání musíme spočítat šířku textu
        if align == fitz.TEXT_ALIGN_CENTER:
            try:
                tw = fitz.get_text_length(text, fontname=fontname, fontsize=fontsize)
            except Exception:
                tw = len(text) * fontsize * 0.5
            x = rect.x0 + (rect.width - tw) / 2
        elif align == fitz.TEXT_ALIGN_RIGHT:
            try:
                tw = fitz.get_text_length(text, fontname=fontname, fontsize=fontsize)
            except Exception:
                tw = len(text) * fontsize * 0.5
            x = rect.x1 - padding - tw
        else:
            x = rect.x0 + padding
        page.insert_text((x, baseline_y), text, fontname=fontname, fontsize=fontsize)
        return

    page.insert_textbox(
        r,
        text,
        fontname=fontname,
        fontsize=fontsize,
        align=align,
    )


def render_arch_pdf(
    records: List[Dict[str, str]],
    podavatel: str,
    odesilatel: str,
    start_index: int = 1,
    template_path: Optional[str] = None,
    addr_fontsize: float = 9.0,
    top_fontsize: float = 10.0,
) -> bytes:
    """
    Vytvoří podací arch PDF (víc stran podle počtu záznamů).

    records       – list záznamů (po apply_mapping)
    podavatel     – text do horního pole "Podavatel"
    odesilatel    – text do horního pole "Odesílatel"
    start_index   – číslo prvního řádku v archu (default 1)
    """
    path = template_path or TEMPLATE_PATH
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Šablona podacího archu nenalezena: {path}\n"
            f"Zkopíruj soubor 'podaci-arch-dobirka.pdf' do složky 'templates/'."
        )

    src = fitz.open(path)
    # Souřadnice polí přečteme ze zdroje – geometrie je stejná pro každou kopii.
    # (Důležité: po insert_pdf widgety zůstanou jen na 1. stránce, na dalších ne.)
    src_rects = _collect_field_rects(src[0])

    out = fitz.open()
    page_count = (len(records) + ROWS_PER_PAGE - 1) // ROWS_PER_PAGE
    if page_count == 0:
        # přidáme aspoň jednu prázdnou stránku s vyplněným podavatelem/odesílatelem
        page_count = 1

    for p in range(page_count):
        out.insert_pdf(src, from_page=0, to_page=0)
        page = out[-1]

        # Smažeme všechny widgety, ať tisk nezávisí na AcroFormu (pokud tam jsou)
        _delete_widgets(page)

        # Embed fonty na téhle stránce
        page.insert_font(fontname="dv", fontfile=FONT_REGULAR)
        page.insert_font(fontname="dvb", fontfile=FONT_BOLD)

        # --- hlavička: Podavatel + Odesílatel ---
        if "Podavatel" in src_rects:
            _draw_in_rect(page, src_rects["Podavatel"], podavatel, fontname="dv", fontsize=top_fontsize)
        if "Odesílatel" in src_rects:
            _draw_in_rect(page, src_rects["Odesílatel"], odesilatel, fontname="dv", fontsize=top_fontsize)

        # --- řádky 1..10 ---
        for row in range(1, ROWS_PER_PAGE + 1):
            rec_idx = p * ROWS_PER_PAGE + (row - 1)
            if rec_idx >= len(records):
                break
            rec = records[rec_idx]
            adr_key = f"Adresát_{row}"

            if adr_key in src_rects:
                _draw_in_rect(
                    page, src_rects[adr_key], _adresat_text(rec),
                    fontname="dv", fontsize=addr_fontsize,
                )

            por_key = f"Pořadové číslo_{row}"
            if por_key in src_rects:
                _draw_in_rect(
                    page, src_rects[por_key], str(start_index + rec_idx),
                    fontname="dv", fontsize=top_fontsize, align=fitz.TEXT_ALIGN_CENTER,
                )

    src.close()
    data = out.tobytes()
    out.close()
    return data


def render_arch_preview_png(
    records: List[Dict[str, str]],
    podavatel: str,
    odesilatel: str,
    start_index: int = 1,
    dpi: int = 110,
    page_index: int = 0,
) -> bytes:
    """Náhled vybrané strany podacího archu jako PNG."""
    pdf_bytes = render_arch_pdf(records, podavatel, odesilatel, start_index)
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    if page_index >= len(doc):
        page_index = len(doc) - 1
    pix = doc[page_index].get_pixmap(dpi=dpi, alpha=False)
    out = pix.tobytes("png")
    doc.close()
    return out
