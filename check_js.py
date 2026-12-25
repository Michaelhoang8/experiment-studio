from pathlib import Path
import subprocess

for directory in (Path("web"), Path("headlines")):
    for path in sorted(directory.glob("*.js")):
        subprocess.run(["node", "--check", str(path)], check=True)
