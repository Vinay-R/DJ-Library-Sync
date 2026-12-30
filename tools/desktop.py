"""Entry point for the macOS bundle and its private CLI workers."""
import sys

from dj_sync import cli, setup_gui

if __name__ == "__main__":
    if sys.argv[1:2] == ["--cli"]:
        sys.exit(cli.main(sys.argv[2:]))
    setup_gui.main()
