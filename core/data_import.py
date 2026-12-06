"""
Načítání zdrojových dat (XLSX / CSV) a mapování sloupců.

Cílový datový model:
    jmeno      – křestní jméno (volitelné)
    prijmeni   – příjmení (volitelné)
    nazev      – název firmy / celý název příjemce (volitelné, alternativa k jmeno+prijmeni)
    ulice      – ulice + č.p.
    psc        – PSČ
    mesto      – obec
    posta      – dodací pošta (volitelné)
    pozn       – poznámka (volitelné)
"""
from __future__ import annotations

import io
import re
from typing import Dict, List, Optional

import pandas as pd

# Cílová pole a klíčová slova, podle kterých se snaží auto-namapovat ze zdroje
TARGET_FIELDS = [
    "jmeno",
    "prijmeni",
    "nazev",
    "ulice",
    "psc",
    "mesto",
    "posta",
    "pozn",
]

KEYWORDS: Dict[str, List[str]] = {
    "jmeno":    ["jmeno", "jméno", "jmen", "first", "krestni", "křestní"],
    "prijmeni": ["prijmeni", "příjmení", "prijm", "surname", "lastname", "last name"],
    "nazev":    ["nazev", "název", "firma", "company", "spolecnost", "společnost", "subjekt"],
    "ulice":    ["ulice", "adresa", "street", "address"],
    "psc":      ["psc", "psč", "zip", "postcode", "postal"],
    "mesto":    ["mesto", "město", "obec", "city", "town"],
    "posta":    ["posta", "pošta", "post office", "dodaci pošta", "dodací pošta"],
    "pozn":     ["pozn", "poznámka", "note", "remarks", "popis"],
}


def load_file(content: bytes, filename: str) -> pd.DataFrame:
    """Načte XLSX nebo CSV. Vrací DataFrame se stringy (NaN -> '')."""
    lower = filename.lower()
    if lower.endswith((".xlsx", ".xlsm", ".xls")):
        df = pd.read_excel(io.BytesIO(content), dtype=str)
    elif lower.endswith((".csv", ".tsv", ".txt")):
        # Zkusíme nejprve s utf-8-sig (BOM), pak windows-1250
        for enc in ("utf-8-sig", "utf-8", "cp1250", "iso-8859-2"):
            for sep in (",", ";", "\t"):
                try:
                    df = pd.read_csv(
                        io.BytesIO(content),
                        dtype=str,
                        encoding=enc,
                        sep=sep,
                    )
                    if df.shape[1] >= 2:
                        break
                except Exception:
                    continue
            else:
                continue
            break
        else:
            raise ValueError(f"Nepodařilo se rozpoznat formát CSV: {filename}")
    else:
        raise ValueError(f"Nepodporovaný formát: {filename}")

    df = df.fillna("").astype(str).map(lambda x: x.strip())
    return df


def _normalize(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"[\s\-_\.]+", "", s)
    return s


def guess_mapping(columns: List[str]) -> Dict[str, Optional[str]]:
    """Pro každé cílové pole vrátí název sloupce ze zdroje (nebo None)."""
    mapping: Dict[str, Optional[str]] = {f: None for f in TARGET_FIELDS}
    norm_cols = {c: _normalize(c) for c in columns}

    for target, keys in KEYWORDS.items():
        for col, ncol in norm_cols.items():
            if col in mapping.values():
                continue  # už použito
            for kw in keys:
                if _normalize(kw) in ncol:
                    mapping[target] = col
                    break
            if mapping[target]:
                break
    return mapping


PSC_RE = re.compile(r"^\d{3} \d{2}$")


def normalize_psc(psc: str) -> str:
    """'51741' / '517 41' / '517  41' -> '517 41'. Nevalidní hodnotu vrátí beze změny."""
    digits = re.sub(r"\s+", "", psc or "")
    if re.fullmatch(r"\d{5}", digits):
        return f"{digits[:3]} {digits[3:]}"
    return (psc or "").strip()


def apply_mapping(df: pd.DataFrame, mapping: Dict[str, Optional[str]]) -> pd.DataFrame:
    """Vytvoří DataFrame s cílovými sloupci. Chybějící sloupce = ''."""
    out = pd.DataFrame(index=df.index)
    for target in TARGET_FIELDS:
        src = mapping.get(target)
        if src and src in df.columns:
            out[target] = df[src].astype(str).fillna("").str.strip()
        else:
            out[target] = ""
    out["psc"] = out["psc"].map(normalize_psc)
    return out.reset_index(drop=True)


def _radky(mask: pd.Series, max_pocet: int = 8) -> str:
    """Čísla řádků (od 1) pro výpis ve varování."""
    cisla = [str(i + 1) for i in mask[mask].index]
    text = ", ".join(cisla[:max_pocet])
    return text + (f" a dalších {len(cisla) - max_pocet}" if len(cisla) > max_pocet else "")


def validate(df: pd.DataFrame) -> List[str]:
    """Vrátí seznam varování i s čísly řádků, které je potřeba zkontrolovat."""
    warnings: List[str] = []
    if df.empty:
        warnings.append("Soubor je prázdný.")
        return warnings

    kontroly = [
        ((df["jmeno"] == "") & (df["prijmeni"] == "") & (df["nazev"] == ""), "nemá Jméno, Příjmení ani Název"),
        (df["ulice"] == "", "nemá Ulici / č.p."),
        (df["psc"] == "", "nemá PSČ"),
        ((df["psc"] != "") & ~df["psc"].str.match(PSC_RE), "má PSČ v neplatném formátu"),
        (df["mesto"] == "", "nemá Obec"),
    ]
    for mask, popis in kontroly:
        if mask.any():
            warnings.append(f"{int(mask.sum())}× adresa {popis} – řádek {_radky(mask)}.")
    return warnings
