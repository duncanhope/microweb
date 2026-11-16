import datetime

from django import template

register = template.Library()


@register.filter
def iso_datetime(value):
    if isinstance(value, datetime.datetime):
        return value.isoformat(timespec='seconds')
    if isinstance(value, datetime.date):
        return value.isoformat()
    return ''
