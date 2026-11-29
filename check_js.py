from pathlib import Path
import subprocess

for directory in (Path("portfolio/static"), Path("web")):
    for path in sorted(directory.glob("*.js")):
        subprocess.run(["node", "--check", str(path)], check=True)
