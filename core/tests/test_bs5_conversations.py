import json
import os
import re
from pathlib import Path

from django.conf import settings
from django.template import engines
from django.test import RequestFactory, SimpleTestCase

from core.api.resources import Comment, Conversation
from core.forms.forms import CommentForm, ConversationCreate, ConversationEdit
from core.tests.helpers import make_site, make_user
from core.tests.html import parse
from core.views import build_pagination_links

REPO = Path(settings.PROJECT_ROOT).parent
DATA = Path(__file__).resolve().parent / 'data'
SCRIPTS = REPO / 'core' / 'static' / 'js' / 'bs5'

FAMILY = [
    'conversation.html', 'comment.html', 'block_comments.html', 'block_comment_single.html',
    'forms/block_comment_box.html', 'forms/create_comment.html', 'forms/conversation.html',
    'modal_formatting_help.html', 'forms/content-moderation.html',
]
FAMILY_SCRIPTS = ['simpleEditor.js', 'comments.js', 'attachments.js', 'mentions.js']


def comment_items(doc):
    return [li for li in doc.find_all('li') if li.get('id', '').startswith('comment')]


class Bs5ConversationsTests(SimpleTestCase):

    def setUp(self):
        with open(DATA / 'conversation_with_paginated_comments.json') as f:
            data = json.load(f)['data']
        items = data['comments']['items']
        items[1]['inReplyTo'] = items[0]['id']
        items[1]['meta']['links'].append({'rel': 'inReplyToAuthor', 'href': '/api/v1/profiles/5', 'title': 'Frodo'})
        items[2]['attachments'] = 2
        self.content = Conversation.from_api_response(data)
        self.pagination = build_pagination_links(data['comments']['links'], self.content.comments)
        self.permissions(siteOwner=False, update=False, owner=False, moderator=False)

    def permissions(self, **values):
        for key, value in values.items():
            setattr(self.content.meta.permissions, key, value)

    def render(self, name, user=None, **extra):
        request = RequestFactory().get('/conversations/1/')
        context = {
            'site': make_site(), 'user': user, 'content': self.content, 'item_type': 'conversation',
            'pagination': self.pagination, 'attachments': {},
            'comment_form': CommentForm(initial={'itemId': 1, 'itemType': 'conversation'}),
        }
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
        comment = self.content.comments.items[1]
        for name in FAMILY:
            for user in (None, make_user()):
                with self.subTest(template=name, member=bool(user)):
                    html = self.render(name, user=user, comment=comment, comments=[comment],
                                       form=ConversationCreate(), forloop={'counter': 1})
                    self.assert_bootstrap_5_only(html)

    def test_scripts_are_modules_without_jquery(self):
        for name in FAMILY_SCRIPTS:
            with self.subTest(script=name):
                source = (SCRIPTS / name).read_text()
                code = re.sub(r'(?m)^\s*//.*$', '', source)
                self.assertIsNone(re.search(r'\$\(|\$\.|jQuery', code))
                self.assertRegex(source, r'(?m)^(import|export) ')

    def test_guest_conversation(self):
        doc = parse(self.render('conversation.html'))
        self.assertEqual(len(comment_items(doc)), 25)
        title = doc.find('h1', itemprop='name').find('a', id='title', href='/conversations/1/')
        self.assertEqual(title.text, 'Generated')
        self.assertTrue(doc.has('button', data_bs_toggle='modal', data_bs_target='#modal-signin', text='Post a reply'))
        self.assertTrue(doc.has('button', text='Sign in to post a reply'))
        self.assertFalse(doc.has('textarea'))
        self.assertFalse(doc.has(data_mw_reply=True))
        self.assertFalse(doc.has('script', src='/static/js/bs5/comments.js'))
        self.assertFalse(doc.has(id='formatting-help-modal'))
        self.assertFalse(doc.has(data_mw_subscribe=True))
        search = doc.find('form', role='search', aria_label='This conversation')
        search.find('input', name='q', placeholder='Search conversation', aria_label='Search this conversation')
        avatars = doc.find_all('img', itemprop='image')
        self.assertEqual(len([img for img in avatars if img.get('loading') == 'lazy']), 22)
        self.assertEqual(len([img for img in avatars if 'loading' not in img]), 3)

    def test_member_conversation(self):
        doc = parse(self.render('conversation.html', user=make_user()))
        doc.find('script', type='module', src='/static/js/bs5/comments.js')
        doc.find(id='formatting-help-modal')
        doc.find('a', id='post-a-reply-handle', href='#reply')
        self.assertFalse(doc.has(id='edit-conversation'))
        reply = doc.find(data_mw_reply_default=True)
        form = reply.find('form', action='/comments/create/', method='POST', enctype='multipart/form-data',
                          novalidate=True)
        form.find('input', type='hidden', name='itemId', value='1')
        form.find('input', type='hidden', name='itemType', value='conversation')
        form.find('input', type='hidden', name='inReplyTo', value='0')
        form.find('textarea', name='markdown', maxlength='50000', required=True,
                  placeholder='Enter your text here...', aria_label='Your comment')
        form.find('input', type='file', name='attachments', multiple=True)
        self.assertEqual(len(reply.find_all('button', data_mw_format=True)), 7)
        doc.find(data_mw_subscribe=True, data_url='/watchers/', data_item_type='conversation', data_item_id='1')
        self.assertEqual(doc.find('form', action='/ignore/', method='POST').find('button', type='submit').text,
                         'Ignore')
        doc.find('button', data_mw_reply=True, data_action='/comments/create/', data_ref='2', aria_expanded='false')

    def test_member_who_may_edit(self):
        self.permissions(update=True)
        doc = parse(self.render('conversation.html', user=make_user()))
        doc.find('a', id='edit-conversation', href='/conversations/1/edit/')

    def test_closed_conversation_has_no_reply_box(self):
        self.content.meta.flags['open'] = False
        doc = parse(self.render('conversation.html', user=make_user()))
        self.assertFalse(doc.has(data_mw_reply_default=True))
        self.assertFalse(doc.has(data_action='/comments/create/'), 'no Reply on a closed conversation')

    def test_pagination_top_and_bottom(self):
        elements = parse(self.render('conversation.html')).find_all()
        pagination = [i for i, el in enumerate(elements) if el.get('name') == 'paginationByOffset']
        comments = [i for i, el in enumerate(elements) if el.tag == 'li' and el.get('id', '').startswith('comment')]
        self.assertEqual(len(pagination), 2)
        self.assertLess(pagination[0], comments[0])
        self.assertGreater(pagination[1], comments[-1])

    def comment_html(self, index, user=None, **extra):
        comment = self.content.comments.items[index]
        return self.render('block_comment_single.html', user=user, comment=comment,
                           forloop={'counter': index + 1}, **extra)

    def test_comment_for_a_guest(self):
        doc = parse(self.comment_html(1))
        doc.find('li', id='comment2')
        doc.find('strong', itemprop='name', text='Frodo')
        self.assertEqual(doc.find(itemprop='text').text, 'Here is comment number 1')
        self.assertEqual(doc.find('a', href='/comments/2/', itemprop='discussionUrl').text, '#2')
        doc.find('a', href='/comments/1/incontext/', itemprop='url', text='in reply to')
        doc.find('a', href='/profiles/5/', text='@Frodo')
        self.assertFalse(doc.has(cls='mw-comment-actions'))
        self.assertFalse(doc.has(data_mw_reply=True))

    def test_comment_actions(self):
        doc = parse(self.comment_html(0, user=make_user()))
        reply = doc.find('button', type='button', data_mw_reply=True, data_action='/comments/create/', data_ref='1')
        self.assertEqual(reply.text, 'Reply')
        self.assertFalse(doc.has('button', text='Delete'))
        self.assertFalse(doc.has(data_comment_id=True))

        own = make_user()
        own.id = 5
        doc = parse(self.comment_html(0, user=own))
        self.assertFalse(doc.has(data_action='/comments/create/'))
        edit = doc.find('button', data_mw_reply=True, data_action='/comments/1/edit/', data_source='/comments/1/',
                        data_comment_id='1', data_num_attachments='0')
        self.assertEqual(edit.text, 'Edit')

        self.permissions(siteOwner=True)
        doc = parse(self.comment_html(0, user=make_user()))
        delete = doc.find('form', action='/comments/1/delete/', method='POST')
        self.assertEqual(delete.find('button', type='submit').text, 'Delete')

    def test_single_comment_permalink(self):
        doc = parse(self.comment_html(0, hide_permalink=True))
        doc.find('a', href='/comments/1/').find(role='img', aria_label='Link to this comment')

    def test_attachments(self):
        files = {'total': 7, 'items': [
            {'file_ext': 'png', 'file_name': 'a.png', 'meta': {'links': [{'href': '/api/v1/files/a'}]}},
            {'file_ext': 'pdf', 'file_name': 'b.pdf', 'meta': {'links': [{'href': '/api/v1/files/b'}]}},
        ]}
        html = self.comment_html(2, attachments={'3': files})
        doc = parse(html)
        doc.find('strong', text='7 Attachments')
        self.assertLess(html.index('b.pdf'), html.index('a.png'))
        thumb = doc.find('a', href='https://lfgss.microcosm.app/api/v1/files/a')
        thumb.find('img', src='https://lfgss.microcosm.app/api/v1/files/a', alt='a.png')

    def test_component_box_has_no_form(self):
        doc = parse(engines['bs5'].from_string('{% load commentBox %}{% commentBox as_component=True name="firstcomment" %}')
                    .render({'user': make_user(), 'site': make_site()}))
        self.assertFalse(doc.has('form'))
        editor = doc.find('textarea', id='mw-editor-firstcomment', name='firstcomment', maxlength='5000')
        self.assertNotIn('required', editor)
        doc.find(data_mw_attachments=True)
        self.assertFalse(doc.has(text='Post reply'))

        doc = parse(engines['bs5'].from_string('{% load commentBox %}{% commentBox as_component=True no_attachments=True %}')
                    .render({'user': make_user(), 'site': make_site()}))
        self.assertFalse(doc.has(data_mw_attachments=True))
        self.assertFalse(doc.has('input', type='file'))

    def test_guest_box(self):
        doc = parse(self.render('forms/block_comment_box.html'))
        self.assertEqual(doc.find('fieldset', disabled=True).find('legend').text, 'Formatting')
        doc.find('button', onclick='authSignin();', text='Sign in to post a reply')

    def single_comment(self):
        with open(DATA / 'conversation_with_paginated_comments.json') as f:
            data = json.load(f)['data']['comments']['items'][0]
        data['meta']['links'].append({'rel': 'up', 'href': '/api/v1/conversations/1', 'title': 'Generated'})
        data['meta']['links'].append({'rel': 'commentPage', 'href': '/api/v1/conversations/1?offset=0'})
        return Comment.from_api_response(data)

    def test_single_comment_page(self):
        comment = self.single_comment()
        doc = parse(self.render('comment.html', content=comment))
        self.assertEqual(doc.find('h1').find('a', href='/conversations/1/').text, 'Generated')
        authors = doc.find_all('a', href='/profiles/5/', text='@Frodo')
        self.assertTrue(any('You are reading a single comment by @Frodo' in a.parent.text for a in authors))
        doc.find('ul', cls='mw-comments-highlighted')
        self.assertFalse(doc.has('template'))

        doc = parse(self.render('comment.html', content=comment, user=make_user()))
        doc.find(data_mw_comments=True, data_mw_open_highlighted=True)
        doc.find('template', data_mw_reply_template=True)
        doc.find('script', src='/static/js/bs5/comments.js')
        doc.find(id='formatting-help-modal')

    def test_create_comment_fallback_page(self):
        html = self.render('forms/create_comment.html', content=self.single_comment(), user=make_user(),
                           error='Sorry, one of your files was over 5MB. Please try again.')
        self.assertIn('Sorry, one of your files was over 5MB. Please try again.', html)
        html = self.render('forms/create_comment.html', content='', user=make_user(), form=CommentForm({}))
        self.assertIn('bs5.min.css', html)
        self.assertEqual(comment_items(parse(html)), [])

    def test_post_a_conversation_form(self):
        doc = parse(self.render('forms/conversation.html', user=make_user(), form=ConversationCreate()))
        form = doc.find('form', id='conversationForm', method='POST', enctype='multipart/form-data',
                        novalidate=True, data_mw_validate=True)
        title = form.find('input', name='title', maxlength='150', required=True, value='')
        self.assertNotIn('is-invalid', title.classes)
        form.find(cls='invalid-feedback', text='Please add a subject')
        form.find('label', for_='mw-editor-firstcomment', text='What is it you want to say?')
        form.find('textarea', id='mw-editor-firstcomment', name='firstcomment')
        form.find('button', type='submit', text='Post conversation')
        doc.find('script', src='/static/js/bs5/comments.js')
        self.assertFalse(doc.has(name='editReason'))

    def test_edit_conversation_form_with_errors(self):
        form = ConversationEdit({'title': '', 'id': 1, 'microcosmId': 1})
        form.is_valid()
        doc = parse(self.render('forms/conversation.html', user=make_user(), form=form, state_edit=True))
        doc.find('input', id='title', name='title', cls='is-invalid')
        doc.find(id='editReason', name='editReason', cls='is-invalid')
        doc.find('button', type='submit', text='Edit conversation')
        self.assertFalse(doc.has(name='firstcomment'))

    def test_formatting_help_modal(self):
        doc = parse(self.render('modal_formatting_help.html'))
        modal = doc.find('div', id='formatting-help-modal', cls='modal', role='dialog', tabindex='-1',
                         aria_labelledby='formatting-help-title')
        self.assertEqual(modal.find(id='formatting-help-title').text, 'Formatting Help')
        modal.find('button', data_bs_dismiss='modal', aria_label='Close')
