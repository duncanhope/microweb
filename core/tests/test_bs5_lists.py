import json
import os
from pathlib import Path
from types import SimpleNamespace

from django.conf import settings
from django.template import engines
from django.test import RequestFactory, SimpleTestCase

from core.api.resources import Microcosm
from core.tests.helpers import make_site, make_user
from core.tests.html import parse
from core.views import build_pagination_links

DATA = Path(__file__).resolve().parent / 'data'

FAMILY = [
    'microcosms.html', 'microcosm.html',
    'block_microcosm.html', 'block_conversation.html', 'block_event.html',
    'block_row_stats.html', 'block_row_forum.html', 'block_post_buttons.html',
    'pagination.html', 'breadcrumbs.html',
    'forms/mark-read.html', 'forms/subscribe.html', 'forms/metabar-moderation.html',
]


def site():
    return make_site(site_id=5, meta=SimpleNamespace(stats={
        'totalProfiles': 71254, 'onlineProfiles': 328, 'totalConversations': 245478,
        'totalEvents': 1000, 'totalComments': 8049899}))


def ids(rows):
    return [li.get('id') for li in rows.find_all('li') if li.get('id', '').startswith('microcosm')]


def rows_of(doc):
    return next(li for li in doc.find_all('li') if li.get('id', '').startswith('microcosm')).parent


class Bs5ListsTests(SimpleTestCase):

    def setUp(self):
        with open(DATA / 'microcosm_with_items.json') as f:
            data = json.load(f)['data']
        self.content = Microcosm.from_api_response(data)
        self.pagination = build_pagination_links(data['items']['links'], self.content.items)

    def render(self, name, user=None, permissions=None, **extra):
        if permissions:
            for key, value in permissions.items():
                setattr(self.content.meta.permissions, key, value)
        request = RequestFactory().get('/microcosms/7/')
        context = {'site': site(), 'user': user, 'content': self.content, 'item_type': 'microcosm',
                   'pagination': self.pagination}
        context.update(extra)
        return engines['bs5'].get_template(name).render(context, request)

    def assert_bootstrap_5_only(self, html):
        self.assertNotIn('data-toggle=', html)
        self.assertNotIn('data-target=', html)
        self.assertNotIn('data-dismiss=', html)
        self.assertNotIn('sprite-', html)
        self.assertNotIn('$(', html)

    def test_every_family_template_is_served_from_the_bs5_tree(self):
        for name in FAMILY:
            with self.subTest(template=name):
                origin = engines['bs5'].get_template(name).origin.name
                self.assertEqual(os.path.dirname(os.path.relpath(origin, settings.BS5_TEMPLATE_DIR)),
                                 os.path.dirname(name))

    def test_every_family_template_renders_without_bootstrap_3_or_jquery(self):
        item = self.content.items.items[1]
        for name in FAMILY:
            for user in (None, make_user()):
                with self.subTest(template=name, member=bool(user)):
                    html = self.render(name, user=user, item=item.item, microcosm=self.content.items.items[0],
                                       showForum=True)
                    self.assert_bootstrap_5_only(html)
                    if not name.startswith('microcosm'):
                        self.assertNotIn('onclick', html, 'family partials carry no inline script')

    def test_listing_rows(self):
        doc = parse(self.render('microcosm.html'))
        rows = rows_of(doc)
        self.assertEqual(ids(rows), ['microcosm8', 'microcosm100', 'microcosm101', 'microcosm200'])
        self.assertTrue(rows.has('svg', role='img', aria_label='Closed conversation'))
        self.assertEqual(len([badge for badge in rows.find_all('span') if badge.text == 'NEW']), 2)
        pinned = [heading.find('a').text for heading in rows.find_all('h2') if '(pinned)' in heading.text]
        self.assertEqual(pinned, ['Pinned and closed'])
        tuesday = rows.find('a', href='/microcosms/9/')
        self.assertEqual(tuesday.text, 'Tuesday Club')
        self.assertEqual(tuesday.find('img').get('src'), 'https://test.microcosm.app/api/v1/files/tue.png')
        wednesday = rows.find('a', href='/microcosms/10/')
        self.assertEqual(wednesday.text, 'Wednesday Club')
        self.assertFalse(wednesday.has('img'))
        stat = rows.find('span', data_stat='1234')
        self.assertEqual(stat.text, '1,234')
        self.assertEqual(stat.parent.text, '1,234 conversations')
        recent = rows.find('a', href='/conversations/300/')
        self.assertEqual(recent.get('title'), 'A very long conversation title that the row truncates')
        self.assertEqual(recent.text, 'A very long conversation titl…')
        start = rows.find('time', itemprop='startDate', cls='plain')
        self.assertEqual((start.get('datetime'), start.text), ('2026-09-20T09:00:00', 'Sep 20th'))
        self.assertTrue(rows.has('span', title="Regent's Park, London", text="Regent's Park, London"))
        self.assertTrue(rows.has('svg', role='img', aria_label='Event'))
        self.assertTrue(rows.has('a', href='/comments/9002/incontext/', text='replied'))

    def test_pagination_jump_form(self):
        doc = parse(self.render('pagination.html'))
        jump = doc.find('form', name='paginationByOffset', method='GET', data_initial='1', data_limit='25',
                        data_max='3')
        self.assertTrue(jump.has('input', inputmode='numeric'))
        self.assertTrue(jump.has('input', type='hidden', name='offset'))
        self.assertIn('of 3', jump.text)
        current = doc.find('li', aria_current='page')
        self.assertIn('active', current.classes)
        self.assertEqual((current.find('a').get('href'), current.text), ('/microcosms/7/', '1'))
        self.assertTrue(doc.has('a', href='/microcosms/7/?offset=25', rel='next', text='2'))
        self.assertTrue(doc.has('a', href='/microcosms/7/?offset=50', text='Last'))

    def test_pagination_hidden_for_one_page(self):
        self.assertEqual(self.render('pagination.html', pagination={'total_pages': 1}).strip(), '')

    def test_guest_sidebar_opens_the_signin_modal(self):
        doc = parse(self.render('microcosm.html'))
        self.assertEqual(len(doc.find_all('button', data_bs_toggle='modal', data_bs_target='#modal-signin')), 2)
        self.assertTrue(doc.has(id='modal-signin', cls='modal'))
        self.assertFalse(doc.has(data_mw_subscribe=True))
        self.assertFalse(doc.has('form', action='/profiles/read/'))
        self.assertIn('Who has access to this forum?', doc.text)

    def test_member_controls(self):
        doc = parse(self.render('microcosm.html', user=make_user()))
        self.assertTrue(doc.has('a', href='/microcosms/7/create/conversation/', text='Post a conversation'))
        self.assertTrue(doc.has('a', href='/microcosms/7/create/event/', text='Post an event'))
        self.assertFalse(doc.has('a', href='/microcosms/7/create/microcosm/'))
        self.assertTrue(doc.has(data_mw_subscribe=True, data_url='/watchers/', data_item_type='microcosm',
                                data_item_id='7', data_update_type='8', data_subscribed='false', data_state='off'))
        form = doc.find('form', action='/profiles/read/', method='POST')
        self.assertTrue(form.has('input', name='item_id', value='7'))
        self.assertTrue(form.has('input', name='return_path', value='/microcosms/7/'))
        self.assertTrue(form.has('button', type='submit', text='Mark everything read'))
        self.assertTrue(doc.find('form', action='/ignore/').has('button', type='submit', text='Ignore'))
        self.assertFalse(doc.has('form', action='/moderate/'))
        self.assertFalse(doc.has('a', href='/microcosms/7/edit/'))

    def test_admin_controls(self):
        doc = parse(self.render('microcosm.html', user=make_user(), permissions={'admin': True}))
        self.assertTrue(doc.has('a', href='/microcosms/7/create/microcosm/', text='Create a forum'))
        moderation = doc.find('form', action='/moderate/', method='POST')
        action = moderation.find('select', name='action', aria_label='Moderation action')
        self.assertTrue(action.has('option', value='move', text='Move'))
        self.assertTrue(moderation.has('button', type='submit'))
        self.assertTrue(doc.has('a', href='/microcosms/7/edit/', text='Edit Forum'))

    def test_closed_forum(self):
        self.content.meta.flags['open'] = False
        doc = parse(self.render('microcosm.html', user=make_user()))
        self.assertIn('This forum is closed and is not accepting new posts.', doc.text)
        self.assertFalse(doc.has('a', href='/microcosms/7/create/conversation/'))

    def test_home_metabar(self):
        html = self.render('microcosms.html', user=make_user())
        self.assert_bootstrap_5_only(html)
        doc = parse(html)
        people = doc.find('li', text='71,254')
        self.assertEqual(people.find('a').get('href'), '/profiles/?top=true')
        self.assertEqual(people.text, 'People 71,254')
        self.assertTrue(doc.has('a', text='upcoming events'))
        self.assertTrue(doc.has('button', type='submit', text='Mark everything read'))
        self.assertFalse(doc.has('a', href='/microcosms/7/create/conversation/'))

    def test_home_admin_buttons(self):
        doc = parse(self.render('microcosms.html', user=make_user(), permissions={'admin': True}))
        self.assertTrue(doc.has('a', href='/microcosms/7/create/conversation/'))
        self.assertTrue(doc.has('a', href='/microcosms/7/create/microcosm/'))
        self.assertTrue(doc.has('a', text='Manage site permissions'))

    def test_headings_do_not_skip_a_level(self):
        home = parse(self.render('microcosms.html'))
        self.assertEqual(home.find('h1').text, 'LFGSS')
        forum = parse(self.render('microcosm.html'))
        self.assertEqual(forum.find('h1').text, 'Rides')
        for doc in (home, forum):
            rows = rows_of(doc)
            self.assertFalse(rows.has('h3'))
            self.assertEqual(len(rows.find_all('h2')), len(ids(rows)))

    def test_forum_search_landmark_is_named(self):
        self.assertTrue(parse(self.render('microcosm.html')).has('form', role='search', aria_label='This forum'))

    def test_top_and_bottom_pagination_have_different_names(self):
        doc = parse(self.render('microcosm.html'))
        doc.find('nav', aria_label='Pages')
        doc.find('nav', aria_label='Pages (bottom)')

    def test_forum_icon_link_is_hidden_beside_the_title_link(self):
        doc = parse(self.render('microcosm.html'))
        icon = doc.find('a', title='Forum')
        self.assertEqual((icon.get('tabindex'), icon.get('aria-hidden')), ('-1', 'true'))
        self.assertTrue(doc.has('a', href=icon.get('href'), text='Evening Rides', aria_hidden=False))

    def test_row_times_are_valid_datetimes(self):
        stamps = [time.get('datetime') for time in parse(self.render('microcosm.html')).find_all('time')]
        self.assertTrue(stamps)
        for stamp in stamps:
            self.assertRegex(stamp, r'^\d{4}-\d\d-\d\d(T\d\d:\d\d:\d\d([+-]\d\d:\d\d)?)?$')

    def test_breadcrumbs(self):
        nav = parse(self.render('breadcrumbs.html', skipself=False)).find('nav', aria_label='Breadcrumb')
        self.assertEqual([(a.get('href'), a.text) for a in nav.find_all('a')],
                         [('/', 'Home'), ('/microcosms/7/', 'Rides')])
