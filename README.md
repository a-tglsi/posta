[README.md](https://github.com/user-attachments/files/35949056/README.md)
# 📮 Pošta tool – obálky a podací arch pro hromadnou korespondenci

Aplikace, která z Excelu s adresami vygeneruje obálky C5 a vyplněný podací arch České pošty, připravené k tisku. Než něco vytiskne, zkontroluje adresy a upozorní na chybějící údaje.

**▶ Živé demo:** [doplň odkaz ze Streamlit Cloudu] (tlačítko „Vyzkoušet na ukázkových datech“)

![Načtení a kontrola dat](docs/01-nacteni-a-kontrola.png)

---

## Problém

Akciová společnost v zemědělské skupině posílá několikrát ročně všem akcionářům (cca 260 adres) doporučené dopisy, například pozvánky na valnou hromadu nebo oznámení o výměně akcií.

- Adresy by se jinak musely ručně přepisovat na stovky obálek i do podacího archu.
- Adresář byl nekonzistentní: chyběly ulice u malých obcí, PSČ byla v různých formátech nebo úplně chyběla.
- U doporučené zásilky chybná adresa znamená vrácený dopis. U právních oznámení akcionářům to navíc může mít následky.

## Řešení

```
Excel / CSV s adresami → automatické mapování sloupců → kontrola dat → náhled obálky → PDF obálek + podací arch
```

**Co aplikace umí:**
- **Načte XLSX i CSV**, a to i s českým kódováním z Windows (cp1250) a různými oddělovači.
- **Sama pozná sloupce** (Jméno, Příjmení, Firma, Ulice, PSČ, Obec…). Mapování jde ručně upravit.
- **Zkontroluje adresy:** chybějící jméno, ulice, PSČ nebo obec a neplatný formát PSČ. Vypíše **čísla řádků**, které je potřeba opravit. PSČ sjednotí na tvar `517 41`.
- **Vygeneruje obálky C5** s odesílatelem a adresátem, jedna obálka = jedna stránka PDF.
- **Ukáže živý náhled obálky.** Pozice a velikost písma se dají doladit v milimetrech podle tiskárny a typu obálky a nastavení se uloží pro příště.
- **Vyplní podací arch** do **oficiální PDF šablony ČP**: podavatel, odesílatel, pořadová čísla a adresáti, 10 na stranu. Pořadová čísla můžou navazovat na předchozí arch.
- **Tiskne jen část:** obálky se dají vygenerovat jen pro vybraný rozsah řádků.

![Náhled obálky](docs/02-nahled-obalky.png)

![Export](docs/03-export.png)

**Ukázky výstupu:** [obálky](docs/ukazka-obalky.pdf) · [podací arch](docs/ukazka-podaci-arch.pdf)

<img src="docs/04-podaci-arch.png" width="420" alt="Vyplněný podací arch">

## Výsledek

- Rozesílku pro **cca 260 akcionářů** jsem od začátku dělala touto aplikací, takže obálky i podací arch vzniknou z jednoho Excelu na jedno kliknutí.
- Chybné a neúplné adresy se najdou **před tiskem**, ne až když se dopis vrátí.
- Stejný postup jde použít na každou další rozesílku, stačí nahrát aktuální adresář.

## Technologie

| Část | Použito |
|---|---|
| UI | Python, Streamlit |
| Data | pandas (XLSX, CSV, mapování a validace) |
| PDF | PyMuPDF – kreslení obálek a vyplnění oficiální šablony ČP podle souřadnic jejích formulářových polí |
| Testy | pytest |

Podací arch se nevyplňuje přes formulářová pole. Aplikace si z šablony přečte jejich souřadnice, pole smaže a text nakreslí přímo do stránky. Díky tomu se vytiskne stejně v každém PDF prohlížeči.

```
app.py                  # Streamlit UI
core/data_import.py     # načtení souborů, mapování sloupců, kontrola adres
core/envelopes.py       # obálky C5
core/podaci_arch.py     # vyplnění podacího archu do šablony ČP
templates/              # prázdná šablona podacího archu ČP
sample_data/            # ukázkový adresář (smyšlené adresy)
tests/
```

## Co jsem se naučila

- **Kontrola dat se vyplatí víc než samotný tisk.** Největší přínos nebyly obálky, ale to, že se chyby v adresáři najdou dřív, než dopis odejde.
- **Formulářová PDF tisknou každý prohlížeč jinak.** Nakreslit text přímo do stránky je spolehlivější než vyplňovat formulářová pole.
- **Nasazení na firemní Windows:** závislosti (Visual C++ Redistributable pro PyMuPDF) a spouštění bez příkazové řádky.

## Spuštění

```bash
pip install -r requirements.txt
streamlit run app.py
```

Testy: `pip install pytest && python -m pytest`

---

**Autorka:** Adéla Tölgyesi · adela.tolgyesi@outlook.com
