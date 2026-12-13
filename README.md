# EP International Signing Data Audit

**Headline: public international-signing data is good enough to build on, with three gaps.**

- **Team is fully reliable:** 100% agreement with MLB's own signing transactions.
- **Identity resolves well:** 97.5% of names resolve to one player, and the name matcher went 50/50 against the IDs embedded in the 2026 page.
- **Bonuses are often rounded, but it barely matters.** Every 2024 bonus was rounded. Re-reporting exact bonuses that way moves a team's tracked spend by **at most $22,500, or 0.4% of its pool**.
- **The gaps that matter:** missing bonuses, stale signing status, and a public ID crosswalk that covers **1%** of these players on FanGraphs.

![Field reliability](figures/field_reliability.png)

**Explorer for scouts and coordinators:** [ejimenezperformance.github.io/ep-intl-signing-audit](https://ejimenezperformance.github.io/ep-intl-signing-audit/) (`docs/index.html`). It is one HTML file with no install and an EN/ES toggle. Users can:
- filter by year, country, team and position;
- compare groups by median bonus and age at signing;
- open any player to see what the Pipeline list and MLB's records each say, with every data issue explained in plain words.

| Field | n | Pass rate | 95% CI | Verdict | Practical impact |
|:--|--:|--:|:--|:--|:--|
| Team (vs. first signing transaction) | 192 | 100% | 100–100% | RELIABLE | Use as-is |
| Signing status is current (not stale) | 200 | 98.5% | 96.5–100% | RELIABLE | Refresh against Stats API |
| One name per player in transactions | 195 | 97.9% | 95.9–99.5% | RELIABLE | Keep an alias table |
| Identity (Pipeline name → one MLBAM id) | 200 | 97.5% | 95.0–99.5% | RELIABLE | Matcher 50/50 vs. page IDs |
| Country (vs. birth country) | 195 | 96.4% | 93.8–99.0% | RELIABLE* | Store as two fields |
| Position group (vs. current primary position) | 195 | 95.9% | 92.8–98.5% | RELIABLE* | Changes are development signal |
| Bonus present, full precision | 200 | 72.0% | 65.5–78.0% | NOT RELIABLE | Rounding: ≤ 0.4% of a pool. Missing values: need a second source |
| FanGraphs ID in public crosswalk | 195 | 1.0% | 0.0–2.6% | NOT RELIABLE | Build in-house |

\*These pass the rule, but the mismatches are about what is measured, not typing errors. See Findings 4 and 5.

**Decision question:** *Before building tools or valuation models on international signings, which fields of the public data can be used as-is, which need a second source, and which must be built in-house?*

---

## Findings

All findings are `CONFIRMED` (from the data and tests) unless they are marked `INTERPRETATION`.

1. **Team is fully reliable (`CONFIRMED`).** In all 192 entries where both sources name a team, the Pipeline team matches the team on the player's first-ever `SFA` (Signed as Free Agent) transaction in the MLB Stats API.

2. **Bonus rounding is real but small in dollars (`CONFIRMED`).** The 2024 tracker rounded every bonus: 45 entries show "$1.9 million" or "$950K", and 5 have no bonus. To size the damage, the exact 2025–2026 bonuses (n = 97, Sasaki excluded) were re-reported in 2024 style (nearest $50K above $1M, nearest $1K below):

   | Measure | Result |
   |:--|--:|
   | Bonuses changed by the rounding | 29.9% |
   | Mean error per bonus | $1,119 |
   | Max error per bonus | $22,500 |
   | Median team-season error | $0 |
   | Max team-season error | $22,500 (Mets 2026) = **0.41% of pool** |

   **Practical conclusion:** do not over-react to rounded bonuses. For pool tracking they are accurate to under half a percent. What rounding *does* erase is pricing structure: **24.7%** of exact bonuses end in $7,500 ($1,372,500, $4,997,500), i.e. priced just under a round number. A model of how clubs price players needs the exact figure.

3. **Missing and broken bonus values need a second source (`CONFIRMED`).**
   - 9 entries have no bonus at all, 3 of them with a known team: Jun-Seok Shim, Yandel Ricardo and Djean Macares.
   - 2 values are broken in the source: "3,000,000" has no dollar sign and "$1,100.000" has a typo.

4. **"Country" means two different things (`CONFIRMED` + `INTERPRETATION`).** Of the 7 mismatches with birth country:
   - **Born in the USA (3):** Ethan Salas, Luis Almeyda and Andrew Salas are listed under the country they represent or trained in.
   - **Naming difference (1):** "S. Korea" vs. "Republic of Korea".
   - **Real conflicts (3):** Yophery Rodriguez, Daiverson Gutierrez and Yandel Ricardo.
   - *Interpretation:* keep **birth country** and **signing market** as separate columns.

5. **Position changes are development signals, not errors (`CONFIRMED`).** Janero Miller, Gian Zapata and Hendry Chivilli signed as position players in 2023 and are now listed as pitchers.

6. **Status goes stale (`CONFIRMED`).** Three entries show no team, but the Stats API has a signing:
   - Tony Ruiz signed with Kansas City on opening day (Jan 15, 2023), yet the page still shows no team.
   - Carlos Taveras signed with Minnesota on Feb 11, 2025.
   - Kennew Blanco (2024 list) signed with Toronto in the *next* period, in January 2025.

7. **Names vary inside MLB's own records (`CONFIRMED`).**
   - Enmanuel/Emmanuel Bonilla, Leo/Leodalis De Vries and Ricki/Ricky Moneys each appear under two spellings in their own transactions.
   - Josuar Gonzalez appears under three versions of his name.
   - Pipeline's "Abdiel Feliz" is "Adbiel Feliz" in the Stats API.
   - Five entries could not be tied to one player. Jesus Caba and Marwys Jorge (2023) have a team but no name match. Raymel Ortiz, Jeremy Denaud and Anderson Paula (2024) show no team and no match.

8. **The public ID crosswalk does not cover these players (`CONFIRMED`).** The Chadwick register has the MLBAM id and the Baseball-Reference minors id for 100% of matched players, but a FanGraphs id for only 1%.

9. **Formatting carries data, so store the raw page (`CONFIRMED`).**
   - In 2025–2026 official deals are marked only in **bold**, which plain-text extraction loses. The raw HTML keeps it: bold covers 98% of 2025 entries (all except the unsigned Carlos Taveras) and 100% of 2026.
   - The 2026 page also embeds each player's MLBAM id in his link.
   - One 2024 line has broken punctuation ("Jose Ramos OF, Ven., Athletics+"), and three 2026 lines say "Venezeula".

10. **A cached bonus differs from the live page (`INTERPRETATION`, unconfirmed).** A search-engine snippet showed Luis Hernández (2026) at $5,000,000. Both live URLs now show $4,997,500. This is consistent with a revision after publication, but the earlier version could not be retrieved (`data/raw/version_conflicts.csv`).

### Practical conclusion
- **Use as-is:** team, MLBAM id (with the matcher used here), position *at signing*, rounded bonuses *for pool tracking*.
- **Refresh:** signing status, checked against Stats API transactions.
- **Second source:** missing bonuses, and exact bonuses when modeling how clubs price players.
- **Model as two fields:** birth country and signing market.
- **Build in-house:** a FanGraphs/minor-league ID crosswalk and a `player_id → spellings` alias table.

---

## Method

**Sources**
- **A. MLB Pipeline Top 50 international signing trackers, 2023–2026** (200 entries): the original MLB.com HTML, saved untouched in `data/raw/html/` and parsed by `src/parse_html.py`.
- **B. MLB Stats API:** person search, person record and transactions.
- **C. Chadwick Bureau register:** ID crosswalk.

**Pipeline (Bronze → Silver → Gold)**
1. `src/pull_data.py` downloads A, B and C (cached) and parses A.
2. `src/build_dataset.py` matches each entry to one Stats API person and builds the Silver table. Matching needs API calls and fuzzy logic, so it stays in Python.
3. **dbt project (`dbt/`, dbt-duckdb)** owns everything after Silver:
   - `models/staging/stg_signings.sql` is a typed view over Silver.
   - `models/marts/gold_signings.sql` builds the audit flags.
   - `models/schema.yml` declares **12 generic tests**: `unique`, `not_null`, `accepted_values`.
   - `tests/*.sql` holds **14 singular tests**, each with a severity: `error` for wrong or unusable data, `warn` for cases that need a human look.
   - An `error` in staging (e.g. a duplicated entry) **blocks the build**, so Gold is never built on broken data.
4. `src/audit.py` runs `dbt build`, reads the results and scores each field with a bootstrap 95% CI (10,000 resamples).
5. `src/impact.py` runs the rounding counterfactual against the pools parsed from the 2025–2026 pages.

**Matching never uses the fields being audited.** An entry is matched only by:
- name similarity of at least 0.70, checked against every name the API stores;
- an age window (born 15–26 years before the period);
- the player's *first-ever* `SFA` falling in the period year.

**The matcher was validated** against the MLBAM ids embedded in the 2026 page: 50 of 50 agree (`matcher_vs_page_id` dbt test).

**Decision rule (set before seeing the results)**
- `RELIABLE`: pass rate ≥ 95% and CI lower bound ≥ 90%.
- `NEEDS SECOND SOURCE`: pass rate ≥ 80%.
- `NOT RELIABLE`: pass rate < 80%.

**Known-answer tests** (`tests/test_audit.py`, 11 tests, run end-to-end through dbt):
- Clean rows must pass all 26 dbt tests.
- Planted errors must each be caught: wrong team, malformed bonus, duplicate id, stale status, underage player and country conflict.
- A duplicated entry must **stop** the dbt build.
- Parser and rounding functions are tested on every layout.

```bash
pip install -r requirements.txt
python src/pull_data.py              # ~8 min first run, then cached
python src/build_dataset.py
python src/audit.py                  # runs: dbt build (models + 26 tests)
# or directly:  cd dbt && dbt build --profiles-dir .
python src/impact.py
python src/make_figure.py
python src/export_explorer.py        # rebuilds docs/index.html from the Gold table
python src/compare_transcription.py  # optional: v1 transcription vs. raw HTML
python -m pytest tests -q
```

**Publishing the explorer:** in the GitHub repository, go to Settings → Pages, then choose "Deploy from a branch", branch `main`, folder `/docs`.

## Corrections log
- **v3:** the SQL layer was moved from plain DuckDB scripts into a dbt project (same logic, same results), and a duplicated entry now blocks the build.
- **v1 (2026-12-13):** Source A was read with a web-reading tool because MLB.com was not reachable from the build environment. **v2** parses the original HTML instead. The v1 transcription was faithful on name, position, team, bonus and official marker (0 differences in 200 entries). It differed only on country: 81 abbreviations were expanded and 3 "Venezeula" were silently corrected (`output/transcription_vs_html.csv`). All results held.
- **v1** reported the Luis Hernández $4,997,500 vs. $5,000,000 difference as a confirmed version conflict. **v2** downgrades it to unconfirmed: both live URLs show $4,997,500.
- **v1** said rounded 2024 bonuses were too imprecise for bonus pool math. **v2** measured it: the error is at most 0.41% of a pool.

## Limitations
- **Top 50 only.** Lower-bonus signings are probably less clean, but no public full list exists.
- **No official bonus source.** The Stats API carries no bonus amounts, so bonuses are audited for format, consistency and dollar impact, not for truth.
- **Partial spend only.** The impact test covers Top 50 spend, not each club's full pool usage, and leaves out traded pool space.
- **Name search is capped.** The Stats API search returns at most 50 people, which limits the surname fallback.

---

# Auditoría de datos de firmas internacionales (ES)

**Titular: los datos públicos de firmas internacionales sirven para construir modelos, con tres huecos.**

- **El equipo es totalmente fiable:** coincide al 100% con las transacciones de firma de MLB.
- **La identidad se resuelve bien:** el 97.5% de los nombres se liga a un solo jugador, y el emparejador acertó 50 de 50 contra los IDs que trae la página de 2026.
- **Los bonos suelen venir redondeados, pero casi no importa.** Todos los de 2024 vinieron redondeados. Al publicar así los bonos exactos, el gasto de un equipo se mueve **como máximo $22,500, el 0.4% de su pool**.
- **Los huecos que importan:** bonos faltantes, estado de firma desactualizado y un cruce público de IDs que cubre solo el **1%** de estos jugadores en FanGraphs.

**Pregunta de decisión:** *antes de construir herramientas o modelos sobre firmas internacionales, ¿qué campos de los datos públicos se pueden usar tal cual, cuáles necesitan una segunda fuente y cuáles hay que construir internamente?*

## Hallazgos
1. **El equipo es totalmente fiable.** Coincide en los 192 casos comparables con la primera transacción `SFA` (firma como agente libre) de la Stats API.
2. **El redondeo del bono es real pero pequeño en dólares.** Se tomaron los bonos exactos de 2025–2026 (n = 97, sin Sasaki) y se redondearon como en 2024:
   - El redondeo cambia el 29.9% de los bonos.
   - El error promedio es de $1,119 por bono y el máximo de $22,500.
   - El error máximo por equipo es de $22,500 (Mets 2026), el **0.41% de su pool**.
   - **Conclusión práctica:** no hay que sobrerreaccionar al redondeo para seguir el pool. Lo que sí se pierde es la estructura de precios: el **24.7%** de los bonos exactos termina en $7,500 (como $4,997,500), es decir, justo debajo de una cifra redonda. Un modelo de cómo ponen precio los equipos necesita la cifra exacta.
3. **Los bonos faltantes o rotos necesitan una segunda fuente.** Faltan 9 bonos, 3 de ellos con equipo conocido, y 2 vienen mal escritos en la fuente.
4. **"País" significa dos cosas.** Hay 3 jugadores nacidos en EE. UU., 1 diferencia de nombre y 3 conflictos reales. Conviene guardar país de nacimiento y mercado de firma por separado.
5. **Los cambios de posición son señal de desarrollo.** Tres jugadores de 2023 pasaron a ser pitchers.
6. **El estado se desactualiza.** Tony Ruiz, Carlos Taveras y Kennew Blanco firmaron, pero la página no los muestra con equipo.
7. **Los nombres varían dentro de los registros de MLB.** Bonilla, De Vries, Moneys y Josuar Gonzalez tienen varias grafías, y "Abdiel" aparece como "Adbiel" Feliz. Cinco entradas no se pudieron ligar a un jugador.
8. **El cruce público de IDs cubre solo el 1% en FanGraphs.**
9. **El formato también es un dato.** La negrita que marca las firmas oficiales y los IDs dentro de los enlaces solo existen en el HTML original. Por eso hay que guardar la página tal cual.
10. **Un bono en caché difiere de la página actual (sin confirmar).** Un buscador mostraba $5,000,000 para Luis Hernández, y hoy la página dice $4,997,500.

### Conclusión práctica
- **Usar tal cual:** equipo, ID de MLBAM, posición al firmar y bonos redondeados *para seguir el pool*.
- **Actualizar:** el estado de firma, contra la Stats API.
- **Segunda fuente:** los bonos faltantes, y los bonos exactos cuando se modela cómo ponen precio los equipos.
- **Dos campos:** país de nacimiento y mercado de firma.
- **Construir internamente:** un cruce de IDs con FanGraphs y ligas menores, y una tabla de alias de nombres.

**Explorador para scouts y coordinadores:** [ejimenezperformance.github.io/ep-intl-signing-audit](https://ejimenezperformance.github.io/ep-intl-signing-audit/). Es una sola página, sin instalar nada, en inglés y español. Permite:
- filtrar por año, país, equipo y posición;
- comparar grupos por bono mediano y edad al firmar;
- abrir cualquier jugador para ver qué dice cada fuente, con cada problema de datos explicado en palabras simples.

## Método
- Fuentes: el HTML original de MLB.com (Top 50 de 2023 a 2026), la MLB Stats API y el registro de Chadwick.
- Python descarga los datos y liga cada nombre con un jugador; nunca usa para eso los campos que se auditan.
- Todo lo que va después de Silver es un proyecto **dbt** real (dbt-duckdb), con 26 tests: 12 genéricos y 14 singulares, con severidad `error` o `warn`.
- Un error en staging detiene el pipeline, así que la tabla Gold nunca se construye con datos rotos.
- La fiabilidad de cada campo se calcula con un intervalo bootstrap del 95% y una regla fijada antes de ver los resultados.
- Hay 11 pruebas con respuesta conocida, que corren de punta a punta a través de dbt.

## Log de correcciones
- **Fuente principal:** la v1 usaba una transcripción hecha con una herramienta de lectura web. La v2 parsea el HTML original. La transcripción fue fiel en todo menos en el país, y los resultados se mantienen.
- **Bono de Luis Hernández:** la diferencia ya no se considera confirmada, porque las dos URLs muestran hoy $4,997,500.
- **Redondeo de 2024:** la v1 decía que no servía para las cuentas del pool. La v2 lo midió, y el error es como máximo el 0.41% del pool.

---
*Emerson Jimenez · Emerson Performance · https://ejimenezperformance.github.io*
