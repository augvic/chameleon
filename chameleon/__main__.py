import sys

from chameleon import Chameleon


def main() -> int:
    return Chameleon().run(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
