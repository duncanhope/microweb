from django.template import engines
from django.test import RequestFactory
from django.test import SimpleTestCase

from core.templatetags.site_branding import rgb_triple
from core.tests.helpers import make_site, make_user

PAGE = '{% extends "base.html" %}{% block content %}<p>page content</p>{% endblock %}' \
       '{% block sidebar %}<p>sidebar content</p>{% endblock %}'


class Bs5BaseTests(SimpleTestCase):
    """core/templates_bs5/base.html for guests and members."""

    def render(self, user=None, color_mode=None, **site):
        request = RequestFactory().get('/about/terms/')
        if color_mode:
            request.color_mode = color_mode
        template = engines['bs5'].from_string(PAGE)
        return template.render({'site': make_site(**site), 'user': user}, request)

    def assert_no_bootstrap_3_or_jquery(self, html):
        self.assertNotIn('data-toggle=', html)
        self.assertNotIn('data-target=', html)
        self.assertNotIn('data-dismiss=', html)
        self.assertNotIn('sprite-', html)
        self.assertNotIn('$(', html)

    def test_guest(self):
        html = self.render()
        self.assert_no_bootstrap_3_or_jquery(html)
        self.assertIn('data-bs-theme="light"', html)
        self.assertIn('page content', html)
        self.assertIn('sidebar content', html)
        self.assertIn('Browsing as <strong>guest</strong>', html)
        self.assertIn('id="modal-signin"', html)
        self.assertIn('class="btn-close', html)
        self.assertIn('lock-passwordless.min.js', html)
        self.assertIn("addEventListener('hidden.bs.modal'", html)
        self.assertNotIn('function authSignout', html)
        self.assertIn('data-bs-toggle="offcanvas" data-bs-target="#mw-menu"', html)
        self.assertIn('data-bs-toggle="offcanvas" data-bs-target="#mw-metabar"', html)
        self.assertIn('<script type="module" src="/static/js/bs5/base.js">', html)

    def test_member(self):
        html = self.render(user=make_user(unread=3))
        self.assert_no_bootstrap_3_or_jquery(html)
        self.assertNotIn('id="modal-signin"', html)
        self.assertNotIn('lock-passwordless', html)
        self.assertIn('function authSignout', html)
        self.assertIn('duncs', html)
        self.assertIn('/profiles/54446/edit/', html)
        self.assertIn('<span class="badge text-bg-warning">3 <svg', html)
        self.assertIn('aria-label="Sign out"', html)

    def test_member_without_unread_messages_has_no_badge(self):
        html = self.render(user=make_user(unread=0))
        self.assertNotIn('badge', html)
        self.assertIn('bi-envelope', html)

    def test_site_link_colour_reaches_bootstrap_variables(self):
        html = self.render(link_color='#4898AC')
        light = html.split(':root, [data-bs-theme=light] {')[1].split('}')[0]
        self.assertIn('--bs-link-color-rgb: 72, 152, 172;', light)
        self.assertIn('--bs-link-hover-color-rgb: 72, 152, 172;', light)
        self.assertIn('--bs-link-color: rgb(72, 152, 172);', light)

    def test_dark_link_colour_is_adjusted_to_aa(self):
        html = self.render(link_color='#21201b')
        self.assertIn('--bs-link-color-rgb: 33, 32, 27;', html.split('[data-bs-theme=dark]')[0])
        dark = html.split('[data-bs-theme=dark] {')[1].split('}')[0]
        # AA on the dark body and on the dark metabar over lfgss's #424143 surround.
        self.assertIn('--bs-link-color-rgb: 146, 146, 143;', dark)
        self.assertIn('--bs-link-color: rgb(146, 146, 143);', dark)
        self.assertIn('--bs-link-hover-color-rgb: 168, 168, 165;', dark)

    def test_surround_is_the_same_in_every_color_mode(self):
        html = self.render(background_url='https://example.com/bg.jpg')
        surround = html.split('<style id="site-style">')[1].split(':root, [data-bs-theme=light]')[0]
        self.assertIn('--mw-site-bg-color: #424143;', surround)
        self.assertIn("--mw-site-bg-image: url('https://example.com/bg.jpg');", surround)
        self.assertEqual(html.count('--mw-site-bg-color'), 1)

    def test_color_mode_renders_on_html(self):
        for mode, theme in (('light', 'light'), ('dark', 'dark'), ('auto', 'light'), (None, 'light')):
            with self.subTest(mode=mode):
                html = self.render(color_mode=mode)
                self.assertIn('<html lang="en" data-bs-theme="%s" data-mw-color-mode="%s">'
                              % (theme, mode or 'auto'), html)
                # Auto is switched by the head script before first paint.
                self.assertIn("matchMedia('(prefers-color-scheme: dark)')", html)
                self.assertLess(html.index('prefers-color-scheme'), html.index('bs5.min.css'))

    def test_color_scheme_meta_follows_the_color_mode(self):
        for mode, scheme in (('light', 'light'), ('dark', 'dark'), ('auto', 'light dark'), (None, 'light dark')):
            with self.subTest(mode=mode):
                html = self.render(color_mode=mode)
                self.assertIn('<meta name="color-scheme" content="%s">' % scheme, html)
                # Before the head script, which narrows it to the mode it resolves.
                self.assertLess(html.index('name="color-scheme"'), html.index('prefers-color-scheme'))
                self.assertIn('scheme.content = root.dataset.bsTheme;', html)

    def test_no_jquery_is_loaded(self):
        for user in (None, make_user()):
            with self.subTest(member=bool(user)):
                self.assertNotIn('jquery', self.render(user=user).lower())

    def test_search_landmark_is_named(self):
        self.assertIn('role="search" aria-label="Site"', self.render())

    def test_site_menu_toggle_is_a_button(self):
        html = self.render(menu=[{'href': '/a/', 'text': 'A'}, {'href': '/b/', 'text': 'B'}])
        self.assertIn('<button type="button" class="nav-link dropdown-toggle" data-bs-toggle="dropdown"', html)
        self.assertNotIn('href="#"', html)

    def test_drawer_and_modal_are_dialogs_before_bootstrap_opens_them(self):
        html = self.render()
        self.assertIn('id="mw-menu" aria-labelledby', html.split('class="offcanvas offcanvas-start mw-drawer" role="dialog"')[1][:60])
        self.assertIn('<div id="modal-signin" class="modal fade" role="dialog"', html)

    def test_color_mode_without_the_middleware_reads_the_cookie(self):
        # Error pages can render for requests ContextMiddleware turned away.
        request = RequestFactory().get('/', HTTP_COOKIE='color_mode=dark')
        html = engines['bs5'].from_string(PAGE).render({'site': make_site()}, request)
        self.assertIn('data-bs-theme="dark" data-mw-color-mode="dark"', html)

    def test_color_mode_toggle_shows_the_current_choice(self):
        for mode, name, glyph in (('light', 'Light', 'bi-sun-fill'), ('dark', 'Dark', 'bi-moon-stars-fill'),
                                  ('auto', 'Auto', 'bi-circle-half')):
            with self.subTest(mode=mode):
                html = self.render(color_mode=mode)
                toggle = html.split('id="mw-color-mode"')[1].split('</button>')[0]
                self.assertIn('aria-label="Colour mode (%s)"' % name, toggle)
                self.assertIn(glyph, toggle)
                self.assertIn('data-mw-color-mode-value="%s" aria-pressed="true"' % mode, html)
                self.assertEqual(html.count('aria-pressed="true"'), 1)
                self.assertEqual(html.count('aria-pressed="false"'), 2)

    def test_color_mode_toggle_for_guests_and_members(self):
        self.assertIn('id="mw-color-mode"', self.render())
        self.assertIn('id="mw-color-mode"', self.render(user=make_user()))

    def test_unusable_link_colour_keeps_bootstrap_default(self):
        html = self.render(link_color='')
        self.assertNotIn('--bs-link-color', html)

    def test_background_colour_and_position_modes(self):
        html = self.render()
        self.assertIn('--mw-site-bg-color: #424143;', html)
        self.assertNotIn('--mw-site-bg-image', html)
        self.assertIn('<body>', html)
        image = 'https://example.com/bg.jpg'
        for position, css_class in (('tile', 'mw-bg-tile'), ('cover', 'mw-bg-cover'), ('tall', 'mw-bg-tall'),
                                    ('wide', 'mw-bg-wide'), ('center', 'mw-bg-top'), ('left', 'mw-bg-top')):
            with self.subTest(position=position):
                html = self.render(background_url=image, background_position=position)
                self.assertIn('<body class="%s">' % css_class, html)
                self.assertIn("--mw-site-bg-image: url('%s');" % image, html)
                self.assertIn('--mw-site-bg-position: %s;' % position, html)


class RgbTripleTests(SimpleTestCase):

    def test_six_digit_hex(self):
        self.assertEqual(rgb_triple('#4082c3'), '64, 130, 195')
        self.assertEqual(rgb_triple('#4898AC'), '72, 152, 172')

    def test_three_digit_hex_and_no_hash(self):
        self.assertEqual(rgb_triple('#48a'), '68, 136, 170')
        self.assertEqual(rgb_triple('ffffff'), '255, 255, 255')

    def test_anything_else_is_empty(self):
        for value in (None, '', 'blue', '#12345', 'rgb(1, 2, 3)', '#4082c3; color: red'):
            with self.subTest(value=value):
                self.assertEqual(rgb_triple(value), '')


class IsoDatetimeTests(SimpleTestCase):

    def test_to_the_second(self):
        import datetime
        from core.templatetags.iso_datetime import iso_datetime
        utc = datetime.timezone.utc
        self.assertEqual(iso_datetime(datetime.datetime(2026, 12, 20, 12, 14, 28, 84967, tzinfo=utc)),
                         '2026-12-20T12:14:28+00:00')
        self.assertEqual(iso_datetime(datetime.datetime(2026, 9, 20, 9, 0)), '2026-09-20T09:00:00')
        self.assertEqual(iso_datetime(datetime.date(2026, 9, 20)), '2026-09-20')
        self.assertEqual(iso_datetime(None), '')
