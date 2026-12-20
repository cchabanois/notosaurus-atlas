"""The archives a release uploads, checked against the checkout (tools/release.sh): each
package's own files (typst.toml, lib.typ, internal.typ and the files it imports, its README,
NOTICE and licences: tools/atlas_archives.py's shipped) byte for byte the checkout's, its data the only
other files. An archive built at another commit (`--upload` of an older folder) is refused, said.

  python tools/release_check.py dist/notosaurus-atlas-<version>.tar.gz dist/notosaurus-atlas-history-<version>.tar.gz
"""

import sys
import tarfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import atlas_archives


def differences(archive: Path, package: str) -> list[str]:
    """What in `archive` is not the checkout's `package` as a build ships it; none: the same."""
    with tarfile.open(archive, mode="r:gz") as tar:
        files = {m.name: tar.extractfile(m).read() for m in tar.getmembers() if m.isfile()}  # type: ignore[union-attr]
    found = []
    for name, content in atlas_archives.shipped(package).items():
        if name not in files:
            found.append(f"{name}: missing")
        elif files[name] != (content.encode() if isinstance(content, str) else content):
            found.append(f"{name}: not the checkout's")
    own = set(atlas_archives.shipped(package))
    found += [f"{n}: not a file of the package" for n in sorted(files) if n not in own and not n.endswith(".cbor")]
    return found


def main(archives: list[str]) -> None:
    wrong = []
    for path, package in zip(archives, (atlas_archives.PRESENT, atlas_archives.PAST), strict=True):
        wrong += [f"{Path(path).name}: {d}" for d in differences(Path(path), package)]
    if wrong:
        sys.exit("The archives are not the checkout's (built at another commit?):\n" + "\n".join(wrong))
    print("The archives' own files are the checkout's.")


if __name__ == "__main__":
    main(sys.argv[1:])
