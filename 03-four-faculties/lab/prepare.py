"""Проверка локальной учебной выборки. Запускается из любого каталога."""
import argparse
import hashlib
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
EXPECTED = "25e15087aeab9cabd00e81eebf12b253e09c65a401a0d1811f85af43b2a04b18"


def main():
    digest = hashlib.sha256()
    files = sorted(DATA.rglob("*.csv"), key=lambda path: path.as_posix())
    for path in files:
        name = path.relative_to(DATA.parent).as_posix()
        digest.update(name.encode("utf-8") + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    if digest.hexdigest() != EXPECTED:
        raise SystemExit(f"Набор CSV отличается от учебной версии. Проверьте файлы в {DATA}.")
    print(f"Исходная версия подтверждена. CSV: {len(files)}. Каталог: {DATA}")


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    main()
