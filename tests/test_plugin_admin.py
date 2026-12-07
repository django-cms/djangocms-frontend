from cms.api import add_plugin
from cms.test_utils.testcases import CMSTestCase
from cms.utils.urlutils import admin_reverse
from django.contrib.admin.helpers import Fieldset
from django.urls import NoReverseMatch

from djangocms_frontend.contrib.accordion.cms_plugins import AccordionItemPlugin
from djangocms_frontend.contrib.accordion.forms import AccordionItemForm
from djangocms_frontend.templatetags.frontend import uncollapsed

from .fixtures import TestFixture


class PluginAdminFormTestCase(TestFixture, CMSTestCase):
    def test_uncollapsed_filter(self):
        fieldset = uncollapsed(Fieldset(AccordionItemForm(), name="Advanced", classes=("collapse", "attributes")))

        self.assertEqual(fieldset.classes, "attributes")
        self.assertFalse(fieldset.is_collapsible)

    def test_tabbed_form_uses_django_fieldsets(self):
        plugin = add_plugin(
            placeholder=self.placeholder,
            plugin_type=AccordionItemPlugin.__name__,
            language=self.language,
        )
        plugin.initialize_from_form(AccordionItemForm).save()

        try:
            url = admin_reverse("cms_placeholder_edit_plugin", args=[plugin.pk])
        except NoReverseMatch:  # django CMS 3.x
            url = admin_reverse("cms_page_edit_plugin", args=[plugin.pk])
        with self.login_user_context(self.superuser):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        content = response.content.decode()

        # One tab and one panel per fieldset marked "collapse" (plus the first one)
        self.assertEqual(content.count('role="tab"'), 2)
        self.assertEqual(content.count('role="tabpanel"'), 2)
        # Fields of all fieldsets are rendered by Django's fieldset template...
        self.assertContains(response, 'name="accordion_item_open"')
        self.assertContains(response, 'name="tag_type"')
        # ... which must not collapse the fieldsets that became tabs
        self.assertNotContains(response, "<details")
        self.assertNotRegex(content, r'<fieldset class="[^"]*\bcollapse\b')
