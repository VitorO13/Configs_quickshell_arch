#!/usr/bin/env python3
"""Convert a selected image and install it in the active SDDM theme."""
import configparser
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile

THEME = Path("/usr/share/sddm/themes/hyprlock-glass")
OLD_OPACITY = "opacity: 0.5 * screen.introProgress"
OPACITY_PATTERN = re.compile(r"opacity: \(1 - (0\.\d{2}|1\.00)\) \* screen\.introProgress // login-picker-opacity")

def main():
    if len(sys.argv) != 3 or sys.argv[1] not in {"avatar", "background", "opacity"}:
        raise ValueError("Seleção inválida.")
    kind, source = sys.argv[1:]
    if kind != "opacity" and not Path(source).is_file():
        raise ValueError("A imagem selecionada não foi encontrada.")
    config = configparser.ConfigParser(interpolation=None, strict=False)
    config.read(["/etc/sddm.conf", *map(str, sorted(Path("/etc/sddm.conf.d").glob("*.conf")))])
    if config.get("Theme", "Current", fallback="") != "hyprlock-glass":
        raise ValueError("O tema ativo do SDDM não é hyprlock-glass.")
    with tempfile.TemporaryDirectory(prefix="login-picker-") as directory:
        os.chmod(directory, 0o755)
        if kind == "opacity":
            if not source.isdigit() or not 0 <= int(source) <= 100:
                raise ValueError("Opacidade inválida.")
            destination = str(THEME / "Main.qml")
            current = Path(destination).read_text()
            replacement = f"opacity: (1 - {int(source) / 100:.2f}) * screen.introProgress // login-picker-opacity"
            if len(OPACITY_PATTERN.findall(current)) == 1:
                updated = OPACITY_PATTERN.sub(replacement, current, count=1)
            elif current.count(OLD_OPACITY) == 1:
                updated = current.replace(OLD_OPACITY, replacement, 1)
            else:
                raise ValueError("O tema foi alterado e a opacidade não pôde ser localizada com segurança.")
            output = os.path.join(directory, "Main.qml")
            Path(output).write_text(updated)
        else:
            destination = str(THEME / "assets" / f"{kind}.png")
            output = os.path.join(directory, "image.png")
            subprocess.run(["magick", source + "[0]", "-auto-orient", "-resize", "2560x2560>", "-strip", "PNG:" + output], check=True, capture_output=True)
        os.chmod(output, 0o644)
        result = subprocess.run(["pkexec", "/usr/bin/install", "-m", "644", "--", output, destination])
        if result.returncode:
            raise ValueError("Autenticação cancelada ou falha ao instalar a imagem.")

if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print("Não foi possível aplicar a imagem: " + str(error), file=sys.stderr)
        sys.exit(1)
