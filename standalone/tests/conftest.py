"""Tests run the periodic jobs themselves (Platform.run_crons), never in the background."""
import os

os.environ["EH_CRON"] = "0"
