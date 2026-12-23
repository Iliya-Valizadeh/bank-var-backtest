"""Find trading days that the price source left out.

Yahoo sometimes blanks a day that it had before. The return after the hole then covers two
days, which makes the next loss limit wrong without any error. Each market is checked
against a source that is not Yahoo.
"""

from __future__ import annotations

import pandas as pd
from pandas.tseries.holiday import (
    AbstractHolidayCalendar,
    GoodFriday,
    Holiday,
    USLaborDay,
    USMartinLutherKingJr,
    USMemorialDay,
    USPresidentsDay,
    USThanksgivingDay,
    nearest_workday,
    sunday_to_monday,
)

# Days the New York Stock Exchange closed for a storm or a day of mourning. A new one has to
# be added by hand, and the live job stops until it is.
US_SPECIAL = ("2012-10-29", "2012-10-30", "2018-12-05", "2025-01-09")


class NewYorkHolidays(AbstractHolidayCalendar):
    """The yearly holidays of the New York Stock Exchange."""

    rules = [
        Holiday("New Year", month=1, day=1, observance=sunday_to_monday),
        USMartinLutherKingJr,
        USPresidentsDay,
        GoodFriday,
        USMemorialDay,
        Holiday("Juneteenth", month=6, day=19, start_date="2022-01-01", observance=nearest_workday),
        Holiday("July 4", month=7, day=4, observance=nearest_workday),
        USLaborDay,
        USThanksgivingDay,
        Holiday("Christmas", month=12, day=25, observance=nearest_workday),
    ]


def new_york_days(first: pd.Timestamp, last: pd.Timestamp) -> pd.DatetimeIndex:
    """Every day the New York market was open between two dates."""
    closed = NewYorkHolidays().holidays(first, last).union(pd.DatetimeIndex(US_SPECIAL))
    return pd.bdate_range(first, last).difference(closed)


def stop_on_missing_day(name: str, have: pd.DatetimeIndex, want: pd.DatetimeIndex) -> None:
    """Raise if a day in `want` is not in `have`, between the first and last day of `have`."""
    inside = want[(want >= have[0]) & (want <= have[-1])]
    lost = inside.difference(have)
    if len(lost):
        days = ", ".join(str(day.date()) for day in lost[:5])
        raise ValueError(f"no {name} price for {days}, so nothing is published")
