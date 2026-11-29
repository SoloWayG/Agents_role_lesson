import argparse
import base64
import hashlib
import io
import json
import re
import tarfile
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

ZIP_SHA256 = "1d58c5bdab0df2a4f25be716e1c6322fffad839b90a4189854701d2ca6e1bfea"
DATA_SHA256 = "25e15087aeab9cabd00e81eebf12b253e09c65a401a0d1811f85af43b2a04b18"
TITLES = {
    "data_preparer": "Готовит и проверяет учебные данные.",
    "statistician": "Анализирует ведомости и проверяет расчёты.",
    "pandas_visualizer": "Строит графики в pandas и сверяет их со сводкой.",
}


def remote(value):
    return urllib.parse.urlsplit(str(value)).scheme in {"http", "https"}


def fetch(url):
    with urllib.request.urlopen(url, timeout=30) as response:
        return response.read()


def unpack_zip(raw):
    if hashlib.sha256(raw).hexdigest() != ZIP_SHA256:
        raise ValueError("Контрольная сумма ZIP отличается от указанной в практикуме.")
    with zipfile.ZipFile(io.BytesIO(raw)) as source:
        return {n: source.read(n) for n in source.namelist() if not n.endswith("/")}


def embedded(markdown):
    part = markdown.rsplit("<!-- faculty-payload-v1 -->", 1)[1]
    encoded = part.split("```base64", 1)[1].split("```", 1)[0]
    raw = base64.b64decode("".join(encoded.split()), validate=True)
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:xz") as source:
        return {member.name: source.extractfile(member).read()
                for member in source.getmembers() if member.isfile()}


def obtain(markdown, origin, url):
    if url:
        if not remote(url):
            raise ValueError("Для --url укажите HTTP(S)-адрес архива.")
        return unpack_zip(fetch(url)), "скачан ZIP по указанной ссылке"
    if remote(origin):
        archive_url = urllib.parse.urljoin(origin, "faculty-data.zip")
        try:
            raw = fetch(archive_url)
        except (urllib.error.URLError, TimeoutError):
            print("Соседний ZIP недоступен; беру вложение в START.md.")
        else:
            if not raw.lstrip().startswith(b"<"):
                return unpack_zip(raw), "скачан соседний ZIP"
    else:
        local = Path(origin).resolve().with_name("faculty-data.zip")
        if local.is_file():
            return unpack_zip(local.read_bytes()), "открыт ZIP из комплекта"
    return embedded(markdown), "распакована резервная копия из Markdown"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("instruction", help="локальный START.md или прямая HTTP(S)-ссылка")
    parser.add_argument("--url", help="прямая ссылка на faculty-data.zip")
    parser.add_argument("--dest", type=Path, default=Path("university_lab"))
    args = parser.parse_args()
    raw = fetch(args.instruction) if remote(args.instruction) else Path(args.instruction).read_bytes()
    markdown = raw.decode("utf-8-sig")
    files, mode = obtain(markdown, args.instruction, args.url)
    digest = hashlib.sha256()
    for name, content in sorted(files.items()):
        digest.update(name.encode("utf-8") + b"\0" + hashlib.sha256(content).digest())
    if digest.hexdigest() != DATA_SHA256:
        raise ValueError("CSV не прошли сверку с учебной версией.")
    csv_count = len(files)
    roles = dict(re.findall(r"<!-- role:(\w+) -->\s*```text\n(.*?)\n```", markdown.replace("\r\n", "\n"), re.S))
    if set(roles) != set(TITLES):
        raise ValueError("Для запуска требуются три карточки ролей.")
    for name, instructions in roles.items():
        spec = {"name": name, "description": TITLES[name], "developer_instructions": instructions}
        toml = "".join(f"{key} = {json.dumps(value, ensure_ascii=False)}\n" for key, value in spec.items())
        files[f".codex/agents/{name}.toml"] = toml.encode("utf-8")
    target = args.dest.resolve()
    if target.exists():
        for name, content in files.items():
            if not (target / name).is_file() or (target / name).read_bytes() != content:
                raise ValueError(f"Рабочая папка отличается: {name}. Укажите новую папку через --dest.")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as temp:
            draft = Path(temp) / "lab"
            for name, content in files.items():
                path = draft / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
            draft.rename(target)
    print(f"{mode}; проверено CSV: {csv_count}, создано карточек: {len(roles)}. Рабочая папка: {target}")


if __name__ == "__main__":
    main()

