"""Every Bootstrap 3 template needs a Bootstrap 5 version.

A template that exists in only one tree leaves that page on Bootstrap 3 for
visitors in the preview, and nothing else would tell us.
"""
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

# Templates that deliberately have no Bootstrap 5 version, with the reason.
BS3_ONLY = set()


def _templates(root):
    return {path.relative_to(root).as_posix() for path in Path(root).rglob('*.html')}


class Bs5ParityTests(SimpleTestCase):
    def test_every_bootstrap_3_template_has_a_bootstrap_5_version(self):
        bs5_dir = Path(settings.BS5_TEMPLATE_DIR)
        missing = sorted(_templates(bs5_dir.parent / 'templates') - _templates(bs5_dir) - BS3_ONLY)
        self.assertEqual(missing, [], (
            'These templates exist in core/templates/ but not in core/templates_bs5/: %s. '
            'Add the Bootstrap 5 version, or add the path to BS3_ONLY with a reason.'
        ) % ', '.join(missing))
