"""
Generování C5 obálek na šířku (landscape).

C5 = 229 × 162 mm. V PDF pracujeme v bodech (1 mm = 2.8346 pt).
"""
from __future__ import annotations

import io
import os
from typing import Dict, List

import fitz  # PyMuPDF

MM = 2.8346  # 1 mm v bodech

C5_W_MM = 229.0
C5_H_MM = 162.0

C5_W = C5_W_MM * MM
C5_H = C5_H_MM * MM

FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts")
FONT_REGULAR = os.path.join(FONT_DIR, "DejaVuSans.ttf")
FONT_BOLD = os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf")


def _addr_lines(rec: Dict[str, str]) -> List[str]:
    """Sestaví řádky adresy z jednoho záznamu."""
    lines: List[str] = []

    # jméno + příjmení (volitelně) nebo název
    jmeno = (rec.get("jmeno") or "").strip()
    prijmeni = (rec.get("prijmeni") or "").strip()
    nazev = (rec.get("nazev") or "").strip()

    first_line = " ".join(p for p in (jmeno, prijmeni) if p).strip()
    if first_line and nazev:
        lines.append(first_line)
        lines.append(nazev)
    elif first_line:
        lines.append(first_line)
    elif nazev:
        lines.append(nazev)

    ulice = (rec.get("ulice") or "").strip()
    if ulice:
        lines.append(ulice)

    psc = (rec.get("psc") or "").strip()
    mesto = (rec.get("mesto") or "").strip()
    psc_mesto = (psc + " " + mesto).strip()
    if psc_mesto:
        lines.append(psc_mesto)

    posta = (rec.get("posta") or "").strip()
    if posta and posta != mesto:
        lines.append(posta)

    return lines


def _sender_lines(sender: Dict[str, str]) -> List[str]:
    lines = []
    for k in ("nazev", "ulice"):
        v = (sender.get(k) or "").strip()
        if v:
            lines.append(v)
    psc = (sender.get("psc") or "").strip()
    mesto = (sender.get("mesto") or "").strip()
    psc_mesto = (psc + " " + mesto).strip()
    if psc_mesto:
        lines.append(psc_mesto)
    return lines


def _draw_envelope(
    page: fitz.Page,
    rec: Dict[str, str],
    sender: Dict[str, str],
    addr_x_mm: float,
    addr_y_mm: float,
    addr_size_pt: float,
    sender_x_mm: float,
    sender_y_mm: float,
    sender_size_pt: float,
) -> None:
    page.insert_font(fontname="dv", fontfile=FONT_REGULAR)
    page.insert_font(fontname="dvb", fontfile=FONT_BOLD)

    # --- odesílatel (vlevo nahoře) ---
    sx = sender_x_mm * MM
    sy = sender_y_mm * MM
    for i, ln in enumerate(_sender_lines(sender)):
        page.insert_text(
            (sx, sy + i * (sender_size_pt + 2)),
            ln,
            fontname="dv",
            fontsize=sender_size_pt,
        )

    # --- adresát (vpravo dole) ---
    ax = addr_x_mm * MM
    ay = addr_y_mm * MM
    for i, ln in enumerate(_addr_lines(rec)):
        # první řádek bold
        font = "dvb" if i == 0 else "dv"
        page.insert_text(
            (ax, ay + i * (addr_size_pt + 3)),
            ln,
            fontname=font,
            fontsize=addr_size_pt,
        )


def render_preview_png(
    rec: Dict[str, str],
    sender: Dict[str, str],
    addr_x_mm: float = 120.0,
    addr_y_mm: float = 90.0,
    addr_size_pt: float = 12.0,
    sender_x_mm: float = 10.0,
    sender_y_mm: float = 12.0,
    sender_size_pt: float = 9.0,
    dpi: int = 120,
) -> bytes:
    """Vrátí PNG náhled jedné obálky."""
    doc = fitz.open()
    page = doc.new_page(width=C5_W, height=C5_H)
    _draw_envelope(
        page, rec, sender,
        addr_x_mm, addr_y_mm, addr_size_pt,
        sender_x_mm, sender_y_mm, sender_size_pt,
    )
    # obrys obálky jen v náhledu, aby bylo vidět, kde končí (do tiskového PDF se nekreslí)
    page.draw_rect(page.rect + (1, 1, -1, -1), color=(0.6, 0.6, 0.6), width=1.2)
    pix = page.get_pixmap(dpi=dpi, alpha=False)
    buf = pix.tobytes("png")
    doc.close()
    return buf


def render_envelopes_pdf(
    records: List[Dict[str, str]],
    sender: Dict[str, str],
    addr_x_mm: float = 120.0,
    addr_y_mm: float = 90.0,
    addr_size_pt: float = 12.0,
    sender_x_mm: float = 10.0,
    sender_y_mm: float = 12.0,
    sender_size_pt: float = 9.0,
) -> bytes:
    """Vrátí PDF se všemi obálkami (každá obálka = jedna stránka C5 landscape)."""
    doc = fitz.open()
    for rec in records:
        page = doc.new_page(width=C5_W, height=C5_H)
        _draw_envelope(
            page, rec, sender,
            addr_x_mm, addr_y_mm, addr_size_pt,
            sender_x_mm, sender_y_mm, sender_size_pt,
        )
    out = doc.tobytes()
    doc.close()
    return out
