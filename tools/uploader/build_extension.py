from pathlib import Path
import hashlib
import shutil
import subprocess
import tarfile

root = Path(__file__).resolve().parent
vendor = root / "vendor"
archive = root / "target/bili138.tar.gz"
archive.parent.mkdir(exist_ok=True)
if not archive.exists():
    subprocess.run(
        [
            "curl.exe",
            "-fLsS",
            "https://codeload.github.com/biliup/biliup/tar.gz/refs/tags/v1.3.8",
            "-o",
            archive,
        ],
        check=True,
    )
if (
    hashlib.sha256(archive.read_bytes()).hexdigest()
    != "d5b4c539844c42f951b89c8bf196318fb828f33ae92a690ea00d5ff6d93f0a6c"
):
    raise ValueError("Unexpected biliup source archive")
with tarfile.open(archive) as src:
    for member in src:
        name = member.name.removeprefix("biliup-1.3.8/")
        if member.isfile() and (
            name == "Cargo.toml" or name.startswith("crates/biliup/")
        ):
            member.name = name
            src.extract(member, vendor, filter="data")


def replace(file, old, new):
    path = vendor / file
    text = path.read_text(encoding="utf8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf8")


replace("crates/biliup/src/lib.rs", "pub mod downloader;", "")
replace(
    "crates/biliup/Cargo.toml", 'features = ["default"]', 'features = ["native-tls"]'
)
replace("crates/biliup/Cargo.toml", '"charset", "http2", "brotli", ', "")

subprocess.run(["cargo", "build", "--release", "--locked"], cwd=root, check=True)
shutil.copy2(
    root / "target/release/mcsr_uploader.dll", root.parents[1] / "src/mcsr_uploader.pyd"
)
