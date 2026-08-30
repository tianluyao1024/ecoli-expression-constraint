from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

FILES = [
    ROOT / "01_raw_data/essentiality/mbo001183726st1.xlsx",
    ROOT / "01_raw_data/essentiality/mbo001183726st4.xlsx",
    ROOT / "01_raw_data/crispri/Hawkins2020_TableS3_fitness.xlsx",
    ROOT / "01_raw_data/crispri/Hawkins2020_TableS7_gene_curves.xlsx",
    ROOT / "01_raw_data/crispri/PMC8510551/mbio.02561-21-st001.xlsx",
    ROOT / "01_raw_data/crispri/PMC8510551/mbio.02561-21-st002.xlsx",
    ROOT / "01_raw_data/crispri/PMC8510551/mbio.02561-21-st003.xlsx",
]


def inspect_excel(path: Path) -> None:
    print(f"\nFILE\t{path.relative_to(ROOT)}\t{path.stat().st_size} bytes")
    book = pd.ExcelFile(path)
    print("SHEETS\t" + " | ".join(book.sheet_names))
    for sheet in book.sheet_names:
        raw = pd.read_excel(path, sheet_name=sheet, header=None, nrows=12)
        print(f"\nSHEET\t{sheet}\tpreview_shape={raw.shape}")
        print(raw.fillna("").to_string(index=False, header=False, max_cols=16))


if __name__ == "__main__":
    for source in FILES:
        inspect_excel(source)
