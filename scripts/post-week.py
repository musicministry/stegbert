# =============================================================================
# author:  mgrossi
# date:    24 Jan 2025
# updated: 27 Dec 2026
#
# This script checks for any celebrations from tomorrow through the following
# Sunday (inclusive), which captures the next weekend. The window can span two
# liturgical years (for example, the week before Advent begins), so the
# calendar for each year it encounters is loaded, and the liturgical year of
# each feast is passed to `post.py`. For any feasts in the window, it first
# checks the hymn lists for a hymn schedule. If one exists, `post.py` will be
# executed to publish a post for it. Otherwise, no music schedule implies the
# feast or solemnity is not being celebrated (or, if it is, there will be no
# music for it), and a notification is printed for awareness. If a liturgical
# year's calendar or season schedule file is missing, that part is skipped with
# a notice. If `--pdf` is passed, PDF (Portable Document Format) documents will
# also be generated.
#
# To execute in terminal:
# python post-week.py
#
#     or, to run as if today were a different date (e.g., to test the week
#     before Advent begins):
#
# python post-week.py --date 2026-11-22
#
#     or, to also produce PDF documents:
#
# python post-week.py --pdf
#
# =============================================================================
# Packages
import datetime as dt
import pandas as pd
import argparse
import subprocess
import utils as u
from pathlib import Path
from zoneinfo import ZoneInfo

# -----------------------------------------------------------------------------
# Local development

# class Args:
#     def __init__(self, date=None, pdf=False):
#         self.date = date
#         self.pdf = pdf

# args = Args(
#     date = '2026-11-22'
# )

# -----------------------------------------------------------------------------
# Command line execution

def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description='Function control parameters.',
        prog='post-week',
        usage='%(prog)s [arguments]')
    parser.add_argument('--date', type=str, default=None,
                        help='Run as if today were this date ("YYYY-MM-DD"). Default: today, Eastern time.')
    parser.add_argument('--pdf', action='store_true',
                        help='Produce a PDF of the post page for distribution.')
    return parser.parse_args()

args = parse_args()

# -----------------------------------------------------------------------------
# Main program

def main():
    PROJECT_ROOT = Path(__file__).resolve().parent.parent

    # "Today" in Eastern time, so a late-evening manual run doesn't roll over
    # to the next day (the GitHub Action runner's clock is in UTC, Coordinated
    # Universal Time)
    if args.date:
        today = pd.Timestamp(args.date)
    else:
        today = pd.Timestamp(dt.datetime.now(ZoneInfo('America/New_York')).date())

    # Window: tomorrow through the following Sunday
    start = today + pd.Timedelta(days=1)
    end = u.next_sunday(from_date=today)

    # The window can straddle two liturgical years, so load each one it touches
    cals, folders = [], {}
    for y in range(u.lit_cal_year(start), u.lit_cal_year(end) + 1):
        try:
            cal_y, folder = u.load_calendar(PROJECT_ROOT, y)
        except FileNotFoundError as e:
            print(f"No calendar for liturgical year {y} ({e.filename}). Skipping it.")
            continue
        cals.append(cal_y)
        folders[y] = folder

    if not cals:
        print("No liturgical calendar available for this window. Nothing to process.")
        return

    cal = pd.concat(cals).sort_index(kind='stable')
    this_week = cal.loc[start:end]

    # Load each season's hymn list from the folder of its own liturgical year
    for (ly, season), ss in this_week.groupby(['lit_year', 'season'], sort=False):
        try:
            hymn_lists = u.load_hymn_schedules(season, folder=folders[ly])
        except FileNotFoundError:
            print(f"No '{season}' schedule file for liturgical year {ly}. Nothing to process.")
            continue
        hymn_lists = {k.replace('_', '-'): v for k, v in hymn_lists.items()}

        # There may be more than one feast (e.g., Christmas Eve, Christmas Day)
        for feast in ss['feast']:
            name = ss.loc[ss['feast'] == feast, 'name'].values[0]
            if feast in hymn_lists:
                print(f"Posting for {name}")
                cmd = ['python3', 'scripts/post.py', str(ly), '--publish', feast]
                if args.pdf:
                    cmd.append('--pdf')
                subprocess.run(cmd, check=True)
            else:
                print(f"{name} occurs this week but no music schedule was found. Nothing to process.")

if __name__ == "__main__":
    main()