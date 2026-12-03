"""Import every integration module on the installed Home Assistant; fail on our warnings.

Used by the weekly workflow against the newest Home Assistant release, which the
pytest framework (pytest-homeassistant-custom-component) can lag behind by weeks.
It catches removed or deprecated HA APIs at import time; it is not a runtime test.
"""

import importlib
import pkgutil
import sys
import warnings
from pathlib import Path

import homeassistant.const

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
PACKAGE = ROOT / "custom_components" / "creator5"

with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    importlib.import_module("custom_components.creator5")
    for module in pkgutil.iter_modules([str(PACKAGE)]):
        importlib.import_module(f"custom_components.creator5.{module.name}")

ours = [w for w in caught if str(PACKAGE) in str(w.filename)]
for warning in ours:
    print(f"::warning file={warning.filename},line={warning.lineno}::{warning.message}")
print(f"Imported all modules on Home Assistant {homeassistant.const.__version__}")
sys.exit(1 if ours else 0)
