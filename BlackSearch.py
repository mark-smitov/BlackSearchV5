import sys

try:
    from interface.handlers import main
except ImportError:
    sys.exit(1)


if __name__ == "__main__":
    main()
