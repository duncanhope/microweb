"""Comment reports on Bootstrap 5: the Report button on a comment, the Report
comment modal and its script, the moderators' Reports link in the base,
reports.html with block_report_comment.html, the _reports.scss partial, and
400.html, which arrived with them from main.

Every Site, person, comment and report here is made up."""
import json
import os
import re
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from django.conf import settings
from django.template import engines
from django.test import RequestFactory, SimpleTestCase

from core.api.resources import Conversation, ReportList
from core.tests.helpers import make_site, make_user

REPO = Path(settings.PROJECT_ROOT).parent
DATA = Path(__file__).resolve().parent / 'data'
SCRIPT = REPO / 'core' / 'static' / 'js' / 'bs5' / 'report-comment.js'

FAMILY = ['reports.html', 'block_report_comment.html', 'modal_report_comment.html', '400.html']


OPEN_COUNT = 'core.templatetags.report_count.ReportList.open_count'


def moderator():
    user = make_user()
    user.meta.permissions = {'moderator': True}
    return user


def reports(comment):
    """One open report of a made-up comment, reported once and moved to reviewing once."""
    return ReportList({'reports': {
        'total': 1, 'limit': 25, 'offset': 0, 'maxOffset': 0, 'totalPages': 1, 'page': 1, 'type': 'report',
        'items': [{
            'id': 7, 'commentId': comment['id'], 'comment': comment, 'state': 'open',
            'reporters': [{'profileId': 9, 'profileName': 'Samwise', 'note': 'Not kind.',
                           'type': {'key': 'abuse', 'title': 'Abuse'}, 'createdAt': '2026-11-01T10:00:00Z'}],
            'stateChanges': [{'author': {'id': 3, 'profileName': 'Gandalf'}, 'fromState': 'open',
                              'toState': 'reviewing', 'text': 'Looking.', 'createdAt': '2026-11-02T10:00:00Z'}],
        }],
    }})


class Bs5ReportsTests(SimpleTestCase):

    def setUp(self):
        with open(DATA / 'conversation_with_paginated_comments.json') as f:
            data = json.load(f)['data']
        self.comment_data = data['comments']['items'][0]
        self.content = Conversation.from_api_response(data)

    def render(self, name, user=None, **context):
        context.setdefault('site', make_site())
        context['user'] = user
        return engines['bs5'].get_template(name).render(context, RequestFactory().get('/reports/'))

    def assert_bootstrap_5_only(self, html):
        self.assertIn('bs5.min.css', html)
        for old in ('data-toggle=', 'data-dismiss=', 'sprite-', 'btn-default', 'btn-primary', 'form-group',
                    'row-meta', 'content-header', 'metabar-module', 'pull-right', 'js/report-comment.js'):
            self.assertNotIn(old, html)

    # The family ---------------------------------------------------------------------

    def test_every_family_template_is_served_from_the_bs5_tree(self):
        for name in FAMILY:
            with self.subTest(template=name):
                origin = engines['bs5'].get_template(name).origin.name
                self.assertEqual(os.path.relpath(origin, settings.BS5_TEMPLATE_DIR), name)


    def test_script_is_a_module_without_jquery(self):
        code = re.sub(r'(?m)^\s*//.*$', '', SCRIPT.read_text())
        self.assertIsNone(re.search(r'\$\(|\$\.|jQuery', code))
        self.assertIn("import('./report-comment.js')", (SCRIPT.parent / 'base.js').read_text())

    # The Report button and modal ----------------------------------------------------

    def comment(self, user):
        comment = self.content.comments.items[0]
        context = {'site': make_site(), 'user': user, 'content': self.content, 'comment': comment,
                   'item_type': 'conversation', 'pagination': {'offset': 0}, 'forloop': {'counter': 1}}
        return engines['bs5'].get_template('block_comment_single.html').render(context, RequestFactory().get('/'))

    def test_members_can_report_a_comment(self):
        comment_id = self.content.comments.items[0].id
        self.assertIn('data-mw-report="%s"' % comment_id, self.comment(make_user()))
        self.assertNotIn('data-mw-report', self.comment(None))

    def test_members_get_the_modal(self):
        with mock.patch(OPEN_COUNT) as open_count:
            html = self.render('400.html', make_user())
        open_count.assert_not_called()
        self.assertIn('id="modal-report-comment"', html)
        self.assertIn('data-types-url="/reports/types/"', html)
        self.assertIn('action="/reports/submit/"', html)
        self.assertIn('data-bs-dismiss="modal"', html)
        self.assertNotIn('id="modal-report-comment"', self.render('400.html'))

    # The Reports link ---------------------------------------------------------------

    def test_only_moderators_see_reports(self):
        with mock.patch(OPEN_COUNT, return_value=0):
            self.assertNotIn('href="/reports/"', self.render('400.html', make_user()))
            html = self.render('400.html', moderator())
        # Once on the desktop account box, once in the phone drawer.
        self.assertEqual(html.count('href="/reports/"'), 2)
        self.assertIn('bi-flag"', html)
        self.assertNotIn('bi-flag-fill', html)

    def test_open_reports_fill_the_flag(self):
        with mock.patch(OPEN_COUNT, return_value=3):
            html = self.render('400.html', moderator())
        self.assertEqual(html.count('aria-label="Reports are open"'), 2)

    # The pages ----------------------------------------------------------------------

    def test_reports_page(self):
        with mock.patch(OPEN_COUNT, return_value=1):
            html = self.render('reports.html', moderator(), content=reports(self.comment_data),
                               pagination=None, site_section='reports')
        self.assert_bootstrap_5_only(html)
        main = html[html.index('<main'):html.index('</main>')]
        self.assertIn('<h1 class="mw-list-title">Reports</h1>', main)
        self.assertIn('Comment #%s' % self.comment_data['id'], main)
        self.assertIn('text-bg-warning">Open</span>', main)
        self.assertIn('mw-reported-comment', main)
        self.assertIn(self.content.comments.items[0].html, main)
        self.assertIn('reported this comment for <strong>Abuse</strong>', main)
        self.assertIn('from Open to <strong>Reviewing</strong>', main)
        self.assertIn('action="/reports/7/respond/"', main)
        self.assertIn('<option value="open" selected>Open</option>', main)

    def test_no_reports(self):
        empty = SimpleNamespace(reports=SimpleNamespace(items=[]))
        with mock.patch(OPEN_COUNT, return_value=0):
            html = self.render('reports.html', moderator(), content=empty, pagination=None)
        self.assertIn('There are no reports.', html)

    def test_bad_request_page(self):
        html = self.render('400.html')
        self.assert_bootstrap_5_only(html)
        self.assertIn('<h1 class="mw-list-title">Bad Request</h1>', html)
