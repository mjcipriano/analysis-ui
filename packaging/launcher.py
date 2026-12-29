"""Entry point of the frozen desktop application (see analysis-ui.spec)."""
import sys

from analysis_ui.desktop import main

if __name__ == "__main__":
    sys.exit(main())
