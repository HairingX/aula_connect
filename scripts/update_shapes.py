"""Add the answers in diagnostics files to the known shapes, the shapes of each kind of
notification and the relations between ids: python scripts/update_shapes.py FILE..."""

import sys
from pathlib import Path

from aula_connect.shapes import main

PACKAGE = Path(__file__).parent.parent / "src" / "aula_connect"

main(sys.argv[1:], str(PACKAGE / "shapes.json"), str(PACKAGE / "notification_shapes.json"), str(PACKAGE / "relations.json"))
