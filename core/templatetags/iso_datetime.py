import datetime

from django import template

register = template.Library()


@register.filter
def iso_datetime(value):
    """An ISO 8601 date and time to the second, for <time datetime>.

    Django's date:"c" keeps microseconds, which HTML's datetime attribute
    does not allow (at most three digits of a second).
    """
    if isinstance(value, datetime.datetime):
        return value.isoformat(timespec='seconds')
    if isinstance(value, datetime.date):
        return value.isoformat()
    return ''
