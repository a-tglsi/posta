"""
Lokální Streamlit aplikace pro generování:
  • C5 obálek (PDF)
  • Podacího archu ČP (PDF, šablona Dobírka bez dokladu, 10 adresátů/strana)

Spuštění:
    streamlit run app.py
"""
from __future__ import annotations

import io
import json
import os
from typing import Dict

import pandas as pd
import streamlit as st

from core import data_import as di
from core import envelopes as env
from core import podaci_arch as arch

# ---------------------------------------------------------------------------
# Persistence nastavení (odesílatel + offsety obálky)
# ---------------------------------------------------------------------------
SETTINGS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")

DEFAULT_SETTINGS = {
    # ukázkový odesílatel – po prvním uložení se přepíše hodnotami ze settings.json
    "sender": {
        "nazev": "Ukázková zemědělská a.s.",
        "ulice": "Polní 140",
        "psc": "500 02",
        "mesto": "Hradec Králové",
    },
    "podavatel": "",
    "odesilatel": "",
    "envelope": {
        "addr_x_mm": 120.0,
        "addr_y_mm": 95.0,
        "addr_size_pt": 12.5,
        "sender_x_mm": 10.0,
        "sender_y_mm": 12.0,
        "sender_size_pt": 10.0,
    },
}


def load_settings() -> Dict:
    if os.path.exists(SETTINGS_PATH):
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            # doplnit chybějící klíče
            merged = json.loads(json.dumps(DEFAULT_SETTINGS))
            for k, v in data.items():
                if isinstance(v, dict) and k in merged:
                    merged[k].update(v)
                else:
                    merged[k] = v
            return merged
        except Exception:
            pass
    return json.loads(json.dumps(DEFAULT_SETTINGS))


def save_settings(s: Dict) -> None:
    try:
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=2)
    except Exception as e:
        st.warning(f"Nepodařilo se uložit settings.json: {e}")


# ---------------------------------------------------------------------------
# Streamlit UI
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Pošta tool", layout="wide")

if "settings" not in st.session_state:
    st.session_state.settings = load_settings()

st.title("📮 Pošta tool")
st.caption("C5 obálky + podací arch ČP (Dobírka bez dokladu)")

# === 1. Vstupní soubor ===
st.header("1. Vstupní data")
UKAZKA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sample_data", "adresy_ukazka.csv")

up_col, demo_col = st.columns([3, 1], vertical_alignment="bottom")
uploaded = up_col.file_uploader("Nahraj XLSX nebo CSV s adresami",
                                type=["xlsx", "xlsm", "xls", "csv", "tsv", "txt"])
if demo_col.button("👀 Vyzkoušet na ukázkových datech", width="stretch"):
    st.session_state.ukazka = True

if uploaded:
    obsah, nazev_souboru = uploaded.getvalue(), uploaded.name
elif st.session_state.get("ukazka"):
    with open(UKAZKA_PATH, "rb") as f:
        obsah, nazev_souboru = f.read(), os.path.basename(UKAZKA_PATH)
    st.caption("Používáš ukázkový adresář (25 smyšlených adres, schválně s pár chybami pro kontrolu dat).")
else:
    st.info("Nahraj soubor s adresáty (sloupce typu Jméno / Příjmení / Název / Ulice / PSČ / Obec / Pošta), "
            "nebo si appku vyzkoušej na ukázkových datech.")
    st.stop()

try:
    raw_df = di.load_file(obsah, nazev_souboru)
except Exception as e:
    st.error(f"Chyba při čtení souboru: {e}")
    st.stop()

st.success(f"Načteno {len(raw_df)} řádků, {len(raw_df.columns)} sloupců.")

with st.expander("Náhled zdrojových dat", expanded=False):
    st.dataframe(raw_df.head(20), width="stretch")

# === 2. Mapování sloupců ===
st.header("2. Mapování sloupců")
guess = di.guess_mapping(raw_df.columns.tolist())

cols = st.columns(4)
labels = {
    "jmeno": "Jméno",
    "prijmeni": "Příjmení",
    "nazev": "Název (firma)",
    "ulice": "Ulice + č.p.",
    "psc": "PSČ",
    "mesto": "Město / Obec",
    "posta": "Dodací pošta",
    "pozn": "Poznámka",
}

mapping: Dict[str, str] = {}
src_options = ["(nepoužít)"] + list(raw_df.columns)
for i, target in enumerate(di.TARGET_FIELDS):
    with cols[i % 4]:
        default = guess.get(target) or "(nepoužít)"
        if default not in src_options:
            default = "(nepoužít)"
        sel = st.selectbox(
            labels[target],
            src_options,
            index=src_options.index(default),
            key=f"map_{target}",
        )
        mapping[target] = None if sel == "(nepoužít)" else sel

df = di.apply_mapping(raw_df, mapping)
warnings = di.validate(df)
for w in warnings:
    st.warning(w)

with st.expander("Náhled namapovaných dat", expanded=False):
    st.dataframe(df.head(20), width="stretch")

# === 3. Odesílatel / Podavatel ===
st.header("3. Odesílatel / Podavatel")

s = st.session_state.settings

c1, c2 = st.columns(2)
with c1:
    st.subheader("Obálky – adresa odesílatele")
    s["sender"]["nazev"] = st.text_input("Název", s["sender"].get("nazev", ""))
    s["sender"]["ulice"] = st.text_input("Ulice + č.p.", s["sender"].get("ulice", ""))
    cpsc, cmesto = st.columns([1, 2])
    with cpsc:
        s["sender"]["psc"] = st.text_input("PSČ", s["sender"].get("psc", ""))
    with cmesto:
        s["sender"]["mesto"] = st.text_input("Město", s["sender"].get("mesto", ""))

with c2:
    st.subheader("Podací arch – horní pole")
    s["podavatel"] = st.text_input(
        "Podavatel",
        s.get("podavatel", "") or f"{s['sender'].get('nazev','')}, {s['sender'].get('ulice','')}, {s['sender'].get('psc','')} {s['sender'].get('mesto','')}".strip(", "),
        help="Kdo fyzicky podává zásilky na poště.",
    )
    s["odesilatel"] = st.text_input(
        "Odesílatel",
        s.get("odesilatel", "") or s["sender"].get("nazev", ""),
        help="Subjekt, který je odesílatelem (může být totožný s podavatelem).",
    )

if st.button("💾 Uložit nastavení"):
    save_settings(s)
    st.success("Uloženo do settings.json")

# === 4. Náhled obálky ===
st.header("4. Náhled obálky")

env_cfg = s["envelope"]

# Nastavení a živý náhled jsou vedle sebe, aby při posouvání X/Y byla
# změna na obálce okamžitě vidět bez scrollování dolů.
settings_col, preview_col = st.columns([1, 2.25], gap="large")

with settings_col:
    st.subheader("Pozice a velikost")

    ax, ay = st.columns(2)
    with ax:
        env_cfg["addr_x_mm"] = st.number_input(
            "Adresát X (mm)", 0.0, 250.0, float(env_cfg["addr_x_mm"]), 1.0
        )
    with ay:
        env_cfg["addr_y_mm"] = st.number_input(
            "Adresát Y (mm)", 0.0, 180.0, float(env_cfg["addr_y_mm"]), 1.0
        )
    env_cfg["addr_size_pt"] = st.number_input(
        "Adresát font (pt)", 6.0, 24.0, float(env_cfg["addr_size_pt"]), 0.5
    )

    sx, sy = st.columns(2)
    with sx:
        env_cfg["sender_x_mm"] = st.number_input(
            "Odesílatel X (mm)", 0.0, 250.0, float(env_cfg["sender_x_mm"]), 1.0
        )
    with sy:
        env_cfg["sender_y_mm"] = st.number_input(
            "Odesílatel Y (mm)", 0.0, 180.0, float(env_cfg["sender_y_mm"]), 1.0
        )
    env_cfg["sender_size_pt"] = st.number_input(
        "Odesílatel font (pt)", 6.0, 18.0, float(env_cfg["sender_size_pt"]), 0.5
    )

    if len(df) > 0:
        preview_idx = st.slider("Řádek pro náhled", 1, len(df), 1) - 1
    else:
        preview_idx = 0

with preview_col:
    st.subheader("Živý náhled")
    if len(df) > 0:
        rec = df.iloc[preview_idx].to_dict()
        try:
            png = env.render_preview_png(
                rec, s["sender"],
                addr_x_mm=env_cfg["addr_x_mm"],
                addr_y_mm=env_cfg["addr_y_mm"],
                addr_size_pt=env_cfg["addr_size_pt"],
                sender_x_mm=env_cfg["sender_x_mm"],
                sender_y_mm=env_cfg["sender_y_mm"],
                sender_size_pt=env_cfg["sender_size_pt"],
            )
            st.image(
                png,
                caption=f"Obálka C5 (229×162 mm) – řádek {preview_idx + 1}",
                width="stretch",
            )
        except Exception as e:
            st.error(f"Chyba při generování náhledu: {e}")

# === 5. Export ===
st.header("5. Export PDF")

# Rozsah pro obálky
ec1, ec2 = st.columns(2)
with ec1:
    rng_from = st.number_input("Obálky od řádku", 1, max(len(df), 1), 1)
with ec2:
    rng_to = st.number_input("Obálky do řádku", 1, max(len(df), 1), max(len(df), 1))

start_index = st.number_input(
    "Pořadové číslo prvního řádku v archu", 1, 9999, 1,
    help="Pokud navazuješ na předchozí arch, nastav např. 7 (kdyby předchozí končil na 6).",
)

records_all = df.to_dict("records")
records_env = records_all[int(rng_from) - 1 : int(rng_to)]

# Signatura aktuálního nastavení obálek + rozsahu + odesílatele.
# Pokud už PDF existuje a uživatel změní X/Y/font/odesílatele/rozsah,
# PDF se automaticky přegeneruje, aby tlačítko Stáhnout nikdy nenabízelo starou verzi.
def _envelope_signature():
    payload = {
        "sender": s.get("sender", {}),
        "envelope": env_cfg,
        "range": [int(rng_from), int(rng_to)],
        "records": records_env,
    }
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)

current_env_signature = _envelope_signature()

if (
    "envelopes_pdf" in st.session_state
    and st.session_state.get("envelopes_pdf_signature") != current_env_signature
):
    try:
        st.session_state["envelopes_pdf"] = env.render_envelopes_pdf(
            records_env, s["sender"],
            addr_x_mm=env_cfg["addr_x_mm"],
            addr_y_mm=env_cfg["addr_y_mm"],
            addr_size_pt=env_cfg["addr_size_pt"],
            sender_x_mm=env_cfg["sender_x_mm"],
            sender_y_mm=env_cfg["sender_y_mm"],
            sender_size_pt=env_cfg["sender_size_pt"],
        )
        st.session_state["envelopes_pdf_signature"] = current_env_signature
    except Exception as e:
        st.warning(f"Nepodařilo se automaticky obnovit PDF obálek: {e}")

bc1, bc2, bc3 = st.columns(3)

with bc1:
    if st.button("📨 Vygenerovat obálky", width="stretch"):
        if not records_env:
            st.error("Není co generovat (prázdný rozsah).")
        else:
            try:
                pdf = env.render_envelopes_pdf(
                    records_env, s["sender"],
                    addr_x_mm=env_cfg["addr_x_mm"],
                    addr_y_mm=env_cfg["addr_y_mm"],
                    addr_size_pt=env_cfg["addr_size_pt"],
                    sender_x_mm=env_cfg["sender_x_mm"],
                    sender_y_mm=env_cfg["sender_y_mm"],
                    sender_size_pt=env_cfg["sender_size_pt"],
                )
                st.session_state["envelopes_pdf"] = pdf
                st.session_state["envelopes_pdf_signature"] = current_env_signature
                st.success(f"Vygenerováno {len(records_env)} obálek.")
            except Exception as e:
                st.error(f"Chyba: {e}")

with bc2:
    if st.button("📄 Vygenerovat podací arch", width="stretch"):
        try:
            pdf = arch.render_arch_pdf(
                records_all,
                podavatel=s["podavatel"],
                odesilatel=s["odesilatel"],
                start_index=int(start_index),
            )
            st.session_state["arch_pdf"] = pdf
            n_pages = (len(records_all) + arch.ROWS_PER_PAGE - 1) // arch.ROWS_PER_PAGE
            st.success(f"Vygenerován arch ({n_pages} stran, {len(records_all)} adresátů).")
        except FileNotFoundError as e:
            st.error(str(e))
        except Exception as e:
            st.error(f"Chyba: {e}")

with bc3:
    if st.button("📦 Vygenerovat obojí", width="stretch"):
        try:
            env_pdf = env.render_envelopes_pdf(
                records_env, s["sender"],
                addr_x_mm=env_cfg["addr_x_mm"],
                addr_y_mm=env_cfg["addr_y_mm"],
                addr_size_pt=env_cfg["addr_size_pt"],
                sender_x_mm=env_cfg["sender_x_mm"],
                sender_y_mm=env_cfg["sender_y_mm"],
                sender_size_pt=env_cfg["sender_size_pt"],
            )
            arch_pdf = arch.render_arch_pdf(
                records_all,
                podavatel=s["podavatel"],
                odesilatel=s["odesilatel"],
                start_index=int(start_index),
            )
            st.session_state["envelopes_pdf"] = env_pdf
            st.session_state["envelopes_pdf_signature"] = current_env_signature
            st.session_state["arch_pdf"] = arch_pdf
            st.success("Vygenerováno obojí.")
        except FileNotFoundError as e:
            st.error(str(e))
        except Exception as e:
            st.error(f"Chyba: {e}")

st.divider()

# Stahování
dc1, dc2 = st.columns(2)
with dc1:
    if "envelopes_pdf" in st.session_state:
        st.download_button(
            "⬇️ Stáhnout obálky.pdf",
            data=st.session_state["envelopes_pdf"],
            file_name="obalky.pdf",
            mime="application/pdf",
            width="stretch",
        )
with dc2:
    if "arch_pdf" in st.session_state:
        st.download_button(
            "⬇️ Stáhnout podaci_arch.pdf",
            data=st.session_state["arch_pdf"],
            file_name="podaci_arch.pdf",
            mime="application/pdf",
            width="stretch",
        )

# Auto-save settings při změnách (na konci, aby se uložily aktuální hodnoty)
st.session_state.settings = s
save_settings(s)
