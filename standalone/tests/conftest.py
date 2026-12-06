"""Tests run the periodic jobs themselves (Platform.run_crons), never in the background."""
import os

os.environ["EH_CRON"] = "0"

# the tests of the systems sign in with the code by e-mail/SMS; tests/test_auth.py sets the policy of the second
# factor itself
os.environ.setdefault("EH_AUTH_TOTP_REQUIRED", "off")
