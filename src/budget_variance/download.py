"""Download the two open data files and keep only the columns and rows the analysis uses."""

import urllib.request
from pathlib import Path

import duckdb

from budget_variance.sources import ACTUAL_DATASET, OPEN_DATA, VOTED_DATASET

# Real operations only. Transfers between sections ("Pour Ordre") move no cash.
SCOPE = """
    sens_depense_recette = 'Dépenses' AND type_d_operation_r_o_i_m = 'Réel'
    AND ({section} = 'Fonctionnement' AND regexp_matches({chapter}, '^9[34]')
      OR {section} = 'Investissement' AND regexp_matches({chapter}, '^90'))
"""
# The files write 9343, the official documents 934-3.
CHAPTER = (
    "CASE WHEN length({0}) = 4 THEN left({0}, 3) || '-' || right({0}, 1) ELSE {0} END AS chapter"
)


def download_open_data(cache: Path, output: Path) -> None:
    """Write `actuals.csv` (2019 to 2024) and `voted_2019.csv`."""
    cache.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    for dataset in (ACTUAL_DATASET, VOTED_DATASET):
        target = cache / f"{dataset}.csv"
        if not target.exists():
            url = f"{OPEN_DATA}/{dataset}/exports/csv?delimiter=%3B"
            print(f"Downloading {url}")
            urllib.request.urlretrieve(url, target)
    database = duckdb.connect()
    read = "read_csv('{}', delim=';', header=true, all_varchar=true)"
    section = "CASE WHEN {0} = 'Fonctionnement' THEN 'operating' ELSE 'investment' END AS section"
    actual_scope = SCOPE.format(section="section_budgetaire_i_f", chapter="chapitre_budgetaire_cle")
    voted_scope = SCOPE.format(
        section="groupe_d_autorisation_i_f", chapter="chapitre_niveau_vote_cle_non_composee"
    )
    database.execute(f"""
        COPY (
            SELECT exercice_comptable AS year,
                {section.format("section_budgetaire_i_f")},
                {CHAPTER.format("chapitre_budgetaire_cle")},
                nature_budgetaire_cle AS account,
                nature_budgetaire_texte AS account_name,
                fonction_cle AS "function",
                fonction_texte AS function_name,
                mandate_titre_apres_regul::DECIMAL(18, 2) AS amount
            FROM {read.format((cache / f"{ACTUAL_DATASET}.csv").as_posix())}
            WHERE {actual_scope}
                AND mandate_titre_apres_regul::DECIMAL(18, 2) <> 0
            ORDER BY ALL
        ) TO '{(output / "actuals.csv").as_posix()}' (HEADER)
    """)
    # Only 2019 is usable: the amounts of 2020 are empty and 2021 has no initial budget.
    database.execute(f"""
        COPY (
            SELECT exercice_comptable AS year,
                {section.format("groupe_d_autorisation_i_f")},
                CASE etape_budgetaire WHEN 'Budget Primitif' THEN 'initial' ELSE 'change' END
                    AS stage,
                {CHAPTER.format("chapitre_niveau_vote_cle_non_composee")},
                nature_reglementaire_cle_non_composee AS account,
                nature_reglementaire_texte AS account_name,
                rubrique_reglementaire_cle AS "function",
                rubrique_reglementaire_texte AS function_name,
                budget_vote_pmt::DECIMAL(18, 2) AS amount
            FROM {read.format((cache / f"{VOTED_DATASET}.csv").as_posix())}
            WHERE exercice_comptable = '2019' AND budget_vote_pmt::DECIMAL(18, 2) <> 0
                AND {voted_scope}
            ORDER BY ALL
        ) TO '{(output / "voted_2019.csv").as_posix()}' (HEADER)
    """)
