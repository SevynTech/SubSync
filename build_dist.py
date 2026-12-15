"""Build what gets shared:  dist\\SubSync\\ (the program folder) and dist\\SubSync-Setup-<version>.exe (an installer
for it; needs Inno Setup 6).

Usage (from the project folder):  uv run python build_dist.py

Only the files listed below go in. Nothing personal can ride along: no subtitle files, voices or words heard,
logs, settings or Python environment, and the build stops if your Windows user folder (or any word listed in an
optional .private-terms.txt, one per line) shows up anywhere in the package.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import downloads
import subsync as ss

HERE = Path(__file__).resolve().parent
DIST = HERE / "dist"
APP = DIST / "SubSync"
CSC = Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe")

UV_SHA256 = "2bfbe53d3cc95799e98fa08323b04844fc01d4f8c87dd5c00089e43f6554f162"      # uv 0.13.0, official Windows build
COPY = ["subsync.py", "subsync_gui.py", "editions.py", "libraryview.py", "fitscreen.py", "notify.py", "downloads.py", "logins.py", "subsync.ico",
        "pyproject.toml", "uv.lock", "README.md", "CHANGELOG.md", "LICENSE", "THIRD-PARTY-NOTICES.md",
        "launcher/SubSync.cs", "launcher/make_icon.py",
        "licenses/uv-LICENSE-MIT.txt", "licenses/uv-LICENSE-APACHE.txt"]


def build_launcher():
    if not (HERE / "subsync.ico").is_file():
        subprocess.run([sys.executable, str(HERE / "launcher" / "make_icon.py")], check=True)
    if not CSC.is_file():
        if not (HERE / "SubSync.exe").is_file():
            sys.exit(f"cannot build SubSync.exe: {CSC} not found")
        return print("  C# compiler not found, keeping the existing SubSync.exe")
    subprocess.run([str(CSC), "/nologo", "/target:winexe", "/optimize", "/win32icon:subsync.ico",
                    "/r:System.Windows.Forms.dll", "/out:SubSync.exe", r"launcher\SubSync.cs"], cwd=HERE, check=True)


def build_installer():
    places = [Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
              Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"), Path(r"C:\Program Files\Inno Setup 6\ISCC.exe")]
    iscc = next((p for p in places if p.is_file()), None) or shutil.which("ISCC")
    if not iscc:
        print("  Inno Setup not found, so no installer was built (winget install --id JRSoftware.InnoSetup -e)")
        return None
    subprocess.run([str(iscc), "/Qp", f"/DAppVersion={ss.VERSION}", str(HERE / "installer" / "SubSync.iss")],
                   check=True)
    return DIST / f"SubSync-Setup-{ss.VERSION}.exe"


def private_terms():
    home = str(Path.home())
    terms = {home, home.replace("\\", "/"), home.replace("\\", "\\\\"),
             "Users\\" + Path.home().name, "Users/" + Path.home().name}
    extra = HERE / ".private-terms.txt"
    if extra.is_file():
        terms |= {line.strip() for line in extra.read_text(encoding="utf-8").splitlines() if line.strip()}
    return sorted(terms)


def leaks(folder, skip=()):
    found = []
    for f in sorted(p for p in folder.rglob("*") if p.is_file()):
        if f.name in skip:
            continue
        data = f.read_bytes().lower()
        for term in private_terms():
            if term.lower().encode("utf-8") in data or term.lower().encode("utf-16-le") in data:
                found.append(f"{f.relative_to(folder)}: contains {term!r}")
    return found


def main():
    print("Building SubSync", ss.VERSION)
    build_launcher()
    if APP.exists():
        shutil.rmtree(APP)
    for name in COPY + ["SubSync.exe"]:
        target = APP / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERE / name, target)
    uv = shutil.which("uv")
    if not uv:
        sys.exit("uv.exe not found on this PC; it is needed in the package for first-time setup")
    if downloads.checksum(uv) != UV_SHA256:
        sys.exit(f"{uv} is not the uv.exe this package is made with (uv 0.13.0). After updating uv, check the new one "
                 "against the checksum on uv's release page and change UV_SHA256.")
    (APP / "tools").mkdir(exist_ok=True)
    shutil.copy2(uv, APP / "tools" / "uv.exe")
    problems = leaks(APP, skip={"uv.exe"})
    if problems:
        sys.exit("NOT SHAREABLE - personal information found in the package:\n  " + "\n  ".join(problems))
    total = sum(p.stat().st_size for p in APP.rglob("*") if p.is_file())
    print(f"  {APP}  ({total / 1e6:.0f} MB, {sum(1 for p in APP.rglob('*') if p.is_file())} files)")
    installer = build_installer()
    if installer:
        print(f"  {installer}  ({installer.stat().st_size / 1e6:.0f} MB)")
    print("  nothing personal found in SubSync's own files. Ready to share.")


if __name__ == "__main__":
    main()
