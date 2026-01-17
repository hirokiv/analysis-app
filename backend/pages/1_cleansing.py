"""
Data Cleansing Page
Accessible via /cleansing from the main multipage app
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from cleansing.app import main

if __name__ == "__main__":
    main()
else:
    main()
