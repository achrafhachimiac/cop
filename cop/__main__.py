"""python -m cop up: the same as `cop up`, for when the cop command is not on your PATH (pip on Windows)."""
from .cli import main

raise SystemExit(main())
