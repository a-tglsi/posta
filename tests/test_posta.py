"""Základní testy: načtení dat, kontrola adres a počet stran výstupů."""
from pathlib import Path

import fitz

from core import data_import as di
from core import envelopes as env
from core import podaci_arch as arch

UKAZKA = Path(__file__).resolve().parent.parent / "sample_data" / "adresy_ukazka.csv"
ODESILATEL = {"nazev": "Test a.s.", "ulice": "Polní 1", "psc": "500 02", "mesto": "Hradec Králové"}


def nacti():
    raw = di.load_file(UKAZKA.read_bytes(), UKAZKA.name)
    return di.apply_mapping(raw, di.guess_mapping(list(raw.columns)))


def test_mapovani_sloupcu():
    raw = di.load_file(UKAZKA.read_bytes(), UKAZKA.name)
    m = di.guess_mapping(list(raw.columns))
    assert m["jmeno"] == "Jmeno" and m["nazev"] == "Firma" and m["mesto"] == "Obec"


def test_psc_se_sjednoti():
    assert di.normalize_psc("51741") == "517 41"
    assert di.normalize_psc("517  41") == "517 41"
    assert di.normalize_psc("ABC") == "ABC"


def test_kontrola_najde_chyby_s_cisly_radku():
    varovani = di.validate(nacti())
    assert any("nemá Ulici" in w and "řádek 14" in w for w in varovani)
    assert any("nemá PSČ" in w and "řádek 16" in w for w in varovani)


def test_podaci_arch_10_adres_na_stranu_a_poradova_cisla():
    zaznamy = nacti().to_dict("records")
    pdf = fitz.open(stream=arch.render_arch_pdf(zaznamy, "Test a.s.", "Test a.s.", start_index=7), filetype="pdf")
    assert pdf.page_count == 3
    text = pdf[0].get_text()
    assert "7" in text and "16" in text            # pořadová čísla navazují od 7
    assert "Jana Dvořáková" in text


def test_obalka_na_kazdou_adresu():
    zaznamy = nacti().to_dict("records")[:5]
    pdf = fitz.open(stream=env.render_envelopes_pdf(zaznamy, ODESILATEL), filetype="pdf")
    assert pdf.page_count == 5
    assert round(pdf[0].rect.width / env.MM) == 229   # C5 na šířku
