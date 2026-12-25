"""Allow running the package with: python3 -m apk_anywhere"""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
