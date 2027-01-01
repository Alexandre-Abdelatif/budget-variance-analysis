"""Where every figure comes from: two open data files and fifteen official PDF documents."""

from dataclasses import dataclass

OPEN_DATA = "https://opendata.paris.fr/api/explore/v2.1/catalog/datasets"
VOTED_DATASET = "budgets-votes-principaux-a-partir-de-2019-m57-ville-departement"
ACTUAL_DATASET = "comptes-administratifs-budgets-principaux-a-partir-de-2019-m57-ville-departement"

CDN = "https://cdn.paris.fr/paris"


@dataclass(frozen=True)
class Document:
    """One official PDF and the pages (numbered from 1) that hold the tables we read."""

    year: int
    kind: str  # "BP" initial budget, "CA" year-end accounts, "DM" last budget amendment
    path: str
    investment: int
    operating: int
    cross_table: tuple[int, int] | None = None

    @property
    def url(self) -> str:
        """Full address of the document."""
        return f"{CDN}/{self.path}"

    @property
    def filename(self) -> str:
        """Short name used in the local cache."""
        return f"{self.kind}_{self.year}.pdf"


DOCUMENTS = (
    Document(2019, "CA", "2020/07/24/fdc1d31e4b6943ff314aacad5f46693d.pdf", 33, 72, (162, 163)),
    Document(2020, "CA", "2021/06/29/4eb43333f23cb8662a94e73195dbc172.pdf", 32, 71, (153, 154)),
    Document(2021, "CA", "2022/06/28/ad44dec7c85c9544ce6ab9116dcd339a.pdf", 30, 69, (151, 152)),
    Document(
        2022,
        "CA",
        "2023/07/05/02-ca-2022-budget-general-compte-sur-chiffres-et-annexes-tome-1-47gv.pdf",
        30,
        69,
        (156, 157),
    ),
    Document(
        2023,
        "CA",
        "2024/07/03/ca-2023-budget-general-compte-sur-chiffres-et-annexes-tome-1-e0HP.pdf",
        30,
        69,
        (158, 159),
    ),
    Document(2024, "CA", "2025/06/25/ca-bg-2024-tome-1-lBAL.pdf", 31, 72, (166, 168)),
    Document(
        2025,
        "CA",
        "2026/07/01/ca-2025-budget-general-compte-sur-chiffres-et-annexes-tome-1-dhHz.pdf",
        31,
        72,
        (163, 165),
    ),
    Document(2020, "BP", "2025/01/31/bp-2020-editique-bg-avec-est-q1et.pdf", 38, 76, (147, 148)),
    Document(2021, "BP", "2021/02/04/7afb2a3b598405ef955f947999fcdbd5.pdf", 36, 73, (143, 144)),
    Document(2022, "BP", "2022/02/17/1654e867ca0ef70cbbab53e821cd9dc0.pdf", 38, 75, (145, 146)),
    Document(2023, "BP", "2023/02/15/bp-2023-editique-bg_partie01-QLeA.pdf", 37, 75, (145, 146)),
    Document(
        2024, "BP", "2024/02/21/1-bp-2024-editique-premierepartie-bg-ZFnH.pdf", 38, 77, (147, 148)
    ),
    Document(
        2025, "BP", "2025/01/17/bp-2025-editique-premiere-parite-bg-weCs.pdf", 37, 76, (146, 147)
    ),
    Document(
        2026, "BP", "2026/01/21/bp-2026-editique-premiere-partie-bg-bxlu.pdf", 38, 78, (152, 154)
    ),
    Document(2026, "DM", "2026/12/07/dm1-2026-editique-bg-6pyA.pdf", 32, 74),
)
