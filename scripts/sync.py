"""Synchronize missing copies and replace intact, approved older releases."""

import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from _cli import distribution_cli


if __name__ == "__main__":
    distribution_cli(allow_update=True, description=__doc__)
