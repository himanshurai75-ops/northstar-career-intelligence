from pathlib import Path
import subprocess, unittest

class DiscoverySnapshot(unittest.TestCase):
    def test_periods(self):
        root=Path(__file__).resolve().parents[1]
        subprocess.run(['node','tests/desk.cjs'],cwd=root,check=True)
