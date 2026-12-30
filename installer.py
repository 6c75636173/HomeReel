"""Installe HomeReel comme application Windows : bibliothèques, raccourcis (bureau et menu Démarrer), puis lancement.

    python installer.py             installe et ouvre HomeReel
    python installer.py --retirer   enlève les raccourcis et le démarrage automatique (tes données restent)
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PS = r"""
$ErrorActionPreference = 'Stop'
$sh = New-Object -ComObject WScript.Shell
foreach ($d in 'Desktop', 'Programs') {
  $l = Join-Path ([Environment]::GetFolderPath($d)) 'HomeReel.lnk'
  if ($env:HR_REMOVE -eq '1') { if (Test-Path -LiteralPath $l) { Remove-Item -LiteralPath $l } ; continue }
  $s = $sh.CreateShortcut($l)
  $s.TargetPath = $env:HR_EXE
  $s.Arguments = '"' + $env:HR_FILE + '"'
  $s.WorkingDirectory = $env:HR_DIR
  $s.IconLocation = $env:HR_ICON
  $s.Description = 'HomeReel'
  $s.Save()
}
"""


def shortcuts(remove=False):
    exe = Path(sys.executable)
    quiet = exe.with_name("pythonw.exe")
    env = {**os.environ, "HR_EXE": str(quiet if quiet.exists() else exe), "HR_FILE": str(ROOT / "HomeReel.pyw"), "HR_DIR": str(ROOT),
           "HR_ICON": str(ROOT / "static" / "icon.ico"), "HR_REMOVE": "1" if remove else "0"}
    return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", PS], env=env).returncode == 0


def main():
    if not sys.platform.startswith("win"):
        sys.exit("Cet installeur est fait pour Windows. Ailleurs : python HomeReel.pyw")
    if sys.version_info < (3, 10):
        sys.exit("Il faut Python 3.10 ou plus récent : https://www.python.org/downloads/")
    if "--retirer" in sys.argv:
        shortcuts(remove=True)
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_WRITE) as k:
                winreg.DeleteValue(k, "HomeReel")
        except FileNotFoundError:
            pass
        print("Raccourcis retirés. Tes données (bibliothèque, profils, images) sont toujours dans ce dossier.")
        return
    print("Installation des bibliothèques…")
    if subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", str(ROOT / "requirements.txt")]).returncode:
        sys.exit("L'installation des bibliothèques a échoué : vérifie ta connexion, puis relance.")
    print("Création des raccourcis…")
    if not shortcuts():
        print("Les raccourcis n'ont pas pu être créés. HomeReel se lance quand même en double-cliquant sur HomeReel.pyw.")
    import shutil
    if not shutil.which("ffmpeg"):
        print("Conseil : installe ffmpeg pour lire tous les formats, avec : winget install ffmpeg")
    exe = Path(sys.executable).with_name("pythonw.exe")
    subprocess.Popen([str(exe if exe.exists() else sys.executable), str(ROOT / "HomeReel.pyw")], cwd=ROOT)
    print("C'est prêt : HomeReel s'ouvre, et son icône est sur le bureau et dans le menu Démarrer.")


if __name__ == "__main__":
    main()
