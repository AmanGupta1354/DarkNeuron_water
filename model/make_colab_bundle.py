"""Zip the three files Colab needs."""
import zipfile
from pathlib import Path

here = Path(__file__).resolve().parent
files = [here / "train_colab.py", here / "features.py", here / "requirements-colab.txt",
         here.parent / "data" / "irrigation_clean.csv"]
with zipfile.ZipFile(here / "colab_bundle.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in files:
        z.write(f, f.name)
print("wrote", here / "colab_bundle.zip")
