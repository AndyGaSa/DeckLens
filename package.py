"""Write redistributable source and plain decklists without private caches."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from examples import examples


def bundle(destination):
    destination.mkdir(exist_ok=True, parents=True)
    with ZipFile(destination / "DeckLens.zip", "w", ZIP_DEFLATED) as z:
        for folder in (Path("."), Path("static"), Path("tests")):
            for p in sorted(folder.iterdir()):
                if (
                    p.is_file()
                    and p.suffix not in (".zip", ".pyc")
                    and p.name != "NIGHT.md"
                    and not p.name.startswith(".env")
                ):
                    z.write(p, "DeckLens/" + str(p))
    with ZipFile(destination / "Mazos-TXT.zip", "w", ZIP_DEFLATED) as z:
        z.write("Buggy-manual.txt")
        for d in examples():
            payload = "".join(f"{qty}x{code}\n" for code, qty in d["deck"].items())
            suffix = "-" + d["variant"] if d["variant"] else ""
            z.writestr(f"{d['author']}-{d['leader']}{suffix}.txt", payload)
    for name in ["DeckLens.zip", "Mazos-TXT.zip"]:
        with ZipFile(destination / name) as z:
            assert z.testzip() is None
            if name.startswith("Mazos"):
                for txt in z.namelist():
                    entries = z.read(txt).decode().splitlines()
                    assert (
                        entries[0].startswith("1x")
                        and sum(int(line.split("x")[0]) for line in entries[1:]) == 50
                    )
            print(name, len(z.namelist()), "files")


if __name__ == "__main__":
    bundle(Path("../shared"))
