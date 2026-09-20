"""python -m dysfr [--headless]"""
import sys

from dysfr.platform.job import tie_children


def main() -> int:
    tie_children()
    if "--headless" in sys.argv[1:]:
        from dysfr.app.headless import main as run
    else:
        from dysfr.app.window import main as run
    return run()


if __name__ == "__main__":
    sys.exit(main())
