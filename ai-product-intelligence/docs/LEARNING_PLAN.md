# Plán učení

Cíl: rozumět tomu, co systém dělá, umět ho rozvíjet a zvládnout PPC reklamu
pro vlastní projekty i pro firmu (Forteco). Tempo cca 5–7 hodin týdně.

> 💰 Kurzy níže jsou primárně **bezplatné** oficiální materiály. Skutečné peníze stojí až
> spuštěná reklama – **začni s malým denním rozpočtem a vždy si ho nastav předem.**

## 1. Základy pro práci s tímto projektem (týdny 1–4)
| Téma | Proč | Jak |
|---|---|---|
| Python základy (proměnné, funkce, třídy, soubory) | čtení a úpravy kódu | projdi `src/apintel/models.py` a `scoring.py` s Claudem, ať vysvětlí řádek po řádku |
| Git a GitHub | verzování, spolupráce | dokonči cvičení v tomto repozitáři (Introduction to GitHub) |
| SQL a SQLite (SELECT, JOIN, GROUP BY) | dotazy nad výsledky | otevři `data/apintel.db` v DB Browser for SQLite a zkoušej dotazy |
| YAML konfigurace | měnit váhy a limity bez programování | uprav `config/scoring.yaml` a sleduj změnu pořadí v reportu |
| Jak funguje LLM API (tokeny, cena, prompt) | rozumět nákladům | dokumentace Claude API (platform.claude.com/docs) |

## 2. E-commerce byznys (průběžně, týdny 2–8)
- **Unit economics:** marže, DPH, poplatky, vratky, cena za získání zákazníka (CAC). Počítá to
  `profit_analyst.py` – nauč se každý vstup.
- **Výběr produktu:** poptávka vs. konkurence, sezónnost, přepravitelnost, vratkovost.
- **EU pravidla:** bezpečnost výrobků (GPSR), CE značení, WEEE/baterie, ochrana spotřebitele
  (14denní odstoupení), DPH a režim OSS při prodeji do jiných zemí EU.
- **Kanály:** vlastní e-shop vs. marketplace (Allegro, Kaufland, Amazon) vs. affiliate.

## 3. PPC reklama (týdny 4–12)

### 3a. Teorie, kterou potřebuješ v obou případech
- Pojmy: CPC, CTR, konverzní poměr, CPA, ROAS, PNO (podíl nákladů na obratu – v CZ běžná metrika)
- Struktura účtu: kampaň → sestava → reklama / klíčová slova; shody klíčových slov; negativní slova
- **Měření konverzí** (bez něj PPC nedává smysl): Google Analytics 4, Google Tag Manager,
  konverzní kód, souhlas s cookies (Consent Mode)
- Výpočet: max. CPA = marže na objednávku; cílové PNO = marže % → kolik smíš utratit

### 3b. Platformy (v tomto pořadí)
| Platforma | Kdy | Bezplatné učení |
|---|---|---|
| **Google Ads** – Vyhledávání, Shopping, Performance Max | základ pro e-shopy | Google Skillshop (certifikace Google Ads zdarma) |
| **Google Merchant Center** | produktový feed pro Shopping | nápověda Merchant Center |
| **Sklik** (Seznam) | český trh – stále významný | Sklik nápověda / Seznam školení |
| **Meta Ads** (Facebook, Instagram) | vizuální produkty, remarketing | Meta Blueprint (kurzy zdarma) |
| Srovnávače (Heureka, Zboží.cz) | e-shopy v CZ | nápověda jednotlivých služeb |

### 3c. Pro sebe (vlastní projekt / budoucí e-shop)
1. Nejdřív teorie + certifikace Google Ads Search a Shopping (zdarma).
2. Až bude schválený produkt: malá testovací kampaň (např. 100–200 Kč/den, předem pevně
   nastavený limit) jen na vyhledávání se silnou nákupní intencí. 💰
3. Měř: CTR, CPC, konverze → spočítej skutečné CPA a porovnej s marží z Profit Analysta.
4. Napojení na tento systém (etapa 3+): odhad CPC do skóre produktu.

### 3d. Pro firmu (Forteco)
1. Zjisti cíle: B2B poptávky, nebo e-shop? Kdo je zákazník, jaká je marže a průměrná objednávka?
2. Audit (jen čtení, zdarma): existuje Google Ads / Sklik účet, GA4, měření konverzí?
3. Návrh: 1 kampaň na vyhledávání na nejziskovější produkt/službu + negativní klíčová slova.
4. Rozpočet a cíl CPA/PNO **odsouhlasit s vedením písemně předem**. 💰
5. Týdenní report: náklady, konverze, CPA, co se změnilo a proč.

## 4. Doporučený týdenní rytmus
- 2 h teorie (kurz), 2 h praxe (projekt / účet), 1 h shrnutí – zapsat si, co jsem se naučil
- Každý týden si s Claudem projdi jeden modul tohoto projektu

## Ověř si u sebe
- Co přesně je Forteco a jakou roli v PPC máš mít (doplním plán na míru)?
