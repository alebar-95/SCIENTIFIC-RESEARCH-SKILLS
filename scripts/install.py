"""Install missing approved skills while preserving existing copies."""

import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from _cli import distribution_cli


if __name__ == "__main__":
    distribution_cli(allow_update=False, description=__doc__)
