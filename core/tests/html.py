import re
from html.parser import HTMLParser

VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}


class Element:
    def __init__(self, tag, attrs, parent=None):
        self.tag = tag
        self.attrs = attrs
        self.parent = parent
        self.children = []

    @property
    def classes(self):
        return set((self.attrs.get('class') or '').split())

    @property
    def text(self):
        parts = []

        def walk(node):
            for child in node.children:
                if isinstance(child, str):
                    parts.append(child)
                else:
                    walk(child)
        walk(self)
        return re.sub(r'\s+', ' ', ''.join(parts)).strip()

    def get(self, name, default=None):
        return self.attrs.get(name, default)

    def __contains__(self, name):
        return name in self.attrs

    def matches(self, tag, classes, attrs, text):
        if tag and self.tag != tag:
            return False
        if not classes <= self.classes:
            return False
        for name, want in attrs.items():
            if want is True:
                if name not in self.attrs:
                    return False
            elif want is False:
                if name in self.attrs:
                    return False
            elif self.attrs.get(name) != str(want):
                return False
        return text is None or text in self.text

    def find_all(self, tag=None, *, cls=(), text=None, **attrs):
        classes = set(cls.split() if isinstance(cls, str) else cls)
        attrs = {name.rstrip('_').replace('_', '-'): value for name, value in attrs.items()}
        found = []

        def walk(node):
            for child in node.children:
                if isinstance(child, Element):
                    if child.matches(tag, classes, attrs, text):
                        found.append(child)
                    walk(child)
        walk(self)
        return found

    def find(self, tag=None, **query):
        found = self.find_all(tag, **query)
        if len(found) != 1:
            raise AssertionError('expected one <%s> matching %r, found %d' % (tag or '*', query, len(found)))
        return found[0]

    def has(self, tag=None, **query):
        return bool(self.find_all(tag, **query))

    def __repr__(self):
        return '<%s %r>' % (self.tag, self.attrs)


class _Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = self.node = Element(None, {})

    def handle_starttag(self, tag, attrs):
        element = Element(tag, {name: '' if value is None else value for name, value in attrs}, self.node)
        self.node.children.append(element)
        if tag not in VOID:
            self.node = element

    def handle_startendtag(self, tag, attrs):
        self.node.children.append(Element(tag, {name: '' if value is None else value for name, value in attrs}, self.node))

    def handle_endtag(self, tag):
        node = self.node
        while node is not self.root and node.tag != tag:
            node = node.parent
        if node is not self.root:
            self.node = node.parent

    def handle_data(self, data):
        self.node.children.append(data)


def parse(html):
    builder = _Builder()
    builder.feed(html)
    builder.close()
    return builder.root
