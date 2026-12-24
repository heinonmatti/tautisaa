"""Finnish time, worked out here because Windows has no time zone database."""

import datetime as dt


def _last_sunday(year, month):
    day = dt.datetime(year, month, 31, 1, tzinfo=dt.timezone.utc)
    return day - dt.timedelta(days=day.isoweekday() % 7)


def finnish(moment):
    """The moment in Finnish time; summer time runs between the last Sundays
    of March and October, from one o'clock in Greenwich."""
    moment = moment.astimezone(dt.timezone.utc)
    summer = _last_sunday(moment.year, 3) <= moment < _last_sunday(moment.year, 10)
    return moment.astimezone(dt.timezone(dt.timedelta(hours=3 if summer else 2)))


def now():
    return finnish(dt.datetime.now(dt.timezone.utc)).replace(microsecond=0)
