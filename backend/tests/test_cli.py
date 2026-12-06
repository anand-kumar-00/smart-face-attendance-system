import unittest
from unittest.mock import patch

from app import cli


class AdminCliTests(unittest.TestCase):
    def test_cli_explains_that_ram_storage_must_be_configured_before_startup(self):
        with patch("sys.argv", ["app.cli", "create-admin"]):
            with self.assertRaises(SystemExit) as error:
                cli.main()

        self.assertIn("ADMIN_EMAIL", str(error.exception))
        self.assertIn("process-local RAM", str(error.exception))


if __name__ == "__main__":
    unittest.main()
