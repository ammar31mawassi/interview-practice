import sys

if sys.version_info < (3, 10):
    sys.exit('search-q requires Python 3.10 or newer.')

from practice.cli import main

if __name__ == '__main__':
    sys.exit(main())
