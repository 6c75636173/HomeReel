"""Compile HomeReel.exe (Windows 64 bits) depuis n'importe quel système : pip install -r native/requirements.txt, puis python native/build.py

    python native/build.py          HomeReel.exe dans native/dist
    python native/build.py tests    programme de vérification du cœur (analyse, base)
    python native/build.py mpv      télécharge libmpv-2.dll (variante LGPL) et vérifie son empreinte
    python native/build.py paquet   HomeReel.zip, prêt à partager
"""
import hashlib
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
OBJ, DIST = HERE / "obj", HERE / "dist"
ZIG = [sys.executable, "-m", "ziglang"]
TARGET = ["-target", "x86_64-windows-gnu", "-mcpu=x86_64_v2", "-Os", "-ffunction-sections", "-fdata-sections"]
LIBS = ["d2d1", "dwrite", "user32", "gdi32", "ole32", "oleaut32", "uuid", "shell32", "dwmapi", "bcrypt", "winhttp", "comdlg32", "advapi32", "psapi"]

MPV = "https://github.com/zhongfly/mpv-winbuild/releases/download/2026-12-30-26d96d4092/mpv-dev-lgpl-x86_64-20261230-git-26d96d4092.7z"
MPV_SECOURS = "https://raw.githubusercontent.com/6c75636173/HomeReel/6e4d937/libmpv-2.dll"   # si la version ci-dessus disparaît
MPV_SHA256 = "73e2bed56a220a20f7e15648f147641154df8e3984e80becdad04eb7da2349cd"


def newer(out, *deps):
    return not out.exists() or any(d.stat().st_mtime > out.stat().st_mtime for d in deps)


def compile_one(src):
    out = OBJ / (src.stem + ".o")
    heads = list((HERE / "src").glob("*.h"))
    if src.suffix == ".c":
        cmd = [*ZIG, "cc", *TARGET, "-DSQLITE_OMIT_LOAD_EXTENSION", "-DSQLITE_DQS=0", "-DSQLITE_DEFAULT_MEMSTATUS=0", "-DSQLITE_THREADSAFE=1"]
        heads = []
    else:
        cmd = [*ZIG, "c++", *TARGET, "-std=c++20", "-Wall", "-Wno-dangling-else", "-Wno-unused-lambda-capture", "-Wno-deprecated-this-capture", "-Wno-missing-field-initializers"]
    if newer(out, src, *heads):
        print("  ", src.name, flush=True)
        r = subprocess.run([*cmd, "-c", str(src), "-o", str(out)])
        if r.returncode:
            raise SystemExit(f"Échec : {src.name}")
    return str(out)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def get_mpv():
    dll = DIST / "libmpv-2.dll"
    if dll.exists() and sha256(dll) == MPV_SHA256:
        return dll
    DIST.mkdir(exist_ok=True)
    tmp = OBJ / "mpv"
    for url in (MPV, MPV_SECOURS):
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        got = tmp / url.rsplit("/", 1)[1]
        try:
            print("  ", url, flush=True)
            with urllib.request.urlopen(url, timeout=60) as r, got.open("wb") as f:
                shutil.copyfileobj(r, f)
            if got.suffix == ".7z":
                seven = shutil.which("7z") or shutil.which("7zz") or shutil.which("7za")
                cmd = [seven, "x", "-y", got.name, "libmpv-2.dll"] if seven else ["tar", "-xf", got.name, "libmpv-2.dll"]
                subprocess.run(cmd, cwd=tmp, check=True, stdout=subprocess.DEVNULL)
            if sha256(tmp / "libmpv-2.dll") != MPV_SHA256:
                raise ValueError("empreinte différente de celle attendue")
        except (OSError, ValueError, subprocess.CalledProcessError) as e:
            print("   échec :", e)
            continue
        shutil.move(tmp / "libmpv-2.dll", dll)
        shutil.rmtree(tmp)
        return dll
    raise SystemExit("libmpv-2.dll n'a pas pu être téléchargé")


def package(exe):
    root = HERE.parent
    out = DIST / "HomeReel.zip"
    files = [(exe, exe.name), (get_mpv(), "libmpv-2.dll"), (HERE / "LISEZ-MOI.txt", "LISEZ-MOI.txt"), (root / "LICENSE", "LICENSE.txt"),
             *((f, f"licences/{f.name}") for f in sorted((root / "licences").iterdir()))]
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f, name in files:
            if f.suffix in (".txt", ".md") or f.name == "LICENSE":   # fins de ligne Windows
                z.writestr("HomeReel/" + name, f.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"), zipfile.ZIP_DEFLATED)
            else:
                z.write(f, "HomeReel/" + name)
    print(out, f"{out.stat().st_size / 2**20:.1f} Mo")


def main():
    if "mpv" in sys.argv:
        print(get_mpv())
        return
    tests = "tests" in sys.argv
    OBJ.mkdir(exist_ok=True)
    DIST.mkdir(exist_ok=True)
    src = [HERE / "vendor/sqlite3.c", *sorted((HERE / "src").glob("*.cpp"))]
    if tests:
        src = [s for s in src if s.stem in ("sqlite3", "base", "model", "scan")] + [HERE / "tests/core.cpp"]
    with ThreadPoolExecutor(2) as pool:
        objs = list(pool.map(compile_one, src))
    out = DIST / ("tests.exe" if tests else "HomeReel.exe")
    extra = [] if tests else ["-Wl,--subsystem,windows", "-municode"]
    rc = HERE / "src/app.rc"
    if not tests:
        res = OBJ / "app.res"
        if newer(res, rc, HERE.parent / "static/icon.ico"):
            subprocess.run([*ZIG, "rc", "/:auto-includes", "gnu", str(rc), str(res)], check=True, cwd=rc.parent)
        objs.append(str(res))
    subprocess.run([*ZIG, "c++", *TARGET, "-s", "-Wl,--gc-sections", *extra, *objs, "-o", str(out), *[f"-l{x}" for x in LIBS]], check=True)
    for junk in DIST.glob("*.pdb"):
        junk.unlink()
    print(out, f"{out.stat().st_size / 2**20:.1f} Mo")
    if "paquet" in sys.argv:
        package(out)


if __name__ == "__main__":
    main()
