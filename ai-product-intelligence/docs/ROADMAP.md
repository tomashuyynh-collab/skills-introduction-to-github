# Roadmapa – AI Product Intelligence

💰 = krok, který může stát peníze. **Před každým takovým krokem se majitel upozorní a musí ho výslovně schválit.**

## Etapa 1 – MVP (hotovo)
- Struktura projektu, konfigurace (YAML), SQLite databáze
- Datový model s povinným zdrojem / datem / stavem ověření
- Trend Hunter, Product Researcher, Profit Analyst, hodnocení, denní report
- Streamlit dashboard se schvalováním, hlídání nákladů (CostGuard)
- Demo data, 50 testů

## Etapa 2 – první skutečná data (cca 2–4 týdny)
1. **Rozhodnutí majitele:** API klíč Claude, schválení limitů (návrh $1/běh, $3/den, $30/měsíc). 💰
2. Ověřit ceny v oficiálním ceníku (tokeny + webové vyhledávání) a doplnit do `settings.yaml`.
3. Implementovat `ClaudeClient` (Messages API) a otestovat na 1–2 voláních. 💰 (haléře)
4. `ClaudeWebSearchSource`: webové vyhledávání jen na povolených doménách; údaj se přijme jen
   pokud jeho URL opravdu vrátil vyhledávací nástroj (ochrana proti vymyšleným zdrojům).
5. Customer Voice: souhrn veřejných recenzí (témata, plusy/mínusy) s odkazy – nikdy vymyšlené citace.
6. Supplier Researcher: kandidáti na dodavatele jen z povolených zdrojů, s URL a datem.
7. Ruční zadání údajů v dashboardu (stav `manual` / `verified`) – majitel může doplnit ověřené ceny.

## Etapa 3 – automatizace a kvalita (cca 1–2 měsíce)
- Automatické denní spouštění (cron / GitHub Actions / server) 💰 pokud placený server
- Další zdroje přes oficiální API (např. marketplace API, Google Trends alternativy) – každé po
  ověření podmínek použití; některé jsou placené 💰
- Historie skóre v čase, upozornění na změny, export do Google Sheets
- Evaluace: sada produktů s ručně ověřeným výsledkem pro kontrolu kvality analýz

## Etapa 4 – monetizace (až po ověření, že data dávají smysl)
- Affiliate web: obsah jen o schválených produktech, transparentní označení affiliate odkazů 💰 hosting/doména
- Vlastní e-shop (Shoptet / Shopify / WooCommerce) na nejlépe hodnocených schválených produktech 💰
- PPC kampaně – viz plán učení 💰 rozpočet na reklamu

## Otevřené otázky pro majitele
- Přesunout projekt do samostatného repozitáře? (doporučeno)
- Na jaké trhy cílit nejdřív (CZ/SK, DE, PL…)? Ovlivní DPH, jazyk i zdroje.
- Prodejní kanál: vlastní e-shop, marketplace (Allegro, Kaufland, Amazon), nebo affiliate?
