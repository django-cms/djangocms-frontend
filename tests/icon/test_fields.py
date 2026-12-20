import json

from django.core.exceptions import ValidationError
from django.test import TestCase

from djangocms_frontend.contrib.icon.fields import IconPickerField, IconPickerWidget, get_icon_html
from djangocms_frontend.contrib.icon.forms import IconForm
from djangocms_frontend.contrib.icon.templatetags.icon_tags import icon as icon_tag

from .test_models import icon_config

XSS_HTML = '<svg onload="alert(1)">'
XSS_CLASS = '" onmouseover="alert(2)'


class IconPickerFieldTestCase(TestCase):
    def test_valid_icon_is_accepted_and_preview_rebuilt(self):
        field = IconPickerField()
        cleaned = field.clean(json.dumps(icon_config["icon"]))
        self.assertEqual(cleaned["iconClass"], "zi zi-airplane")
        self.assertEqual(cleaned["library"], "zondicons")
        self.assertEqual(cleaned["iconHtml"], '<i class="zi zi-airplane"></i>')
        self.assertEqual(cleaned["iconMarkup"], "&lt;i class=&quot;zi zi-airplane&quot;&gt;&lt;/i&gt;")

    def test_icon_html_payload_is_discarded(self):
        field = IconPickerField()
        cleaned = field.clean(json.dumps({**icon_config["icon"], "iconHtml": XSS_HTML, "iconMarkup": XSS_HTML}))
        self.assertNotIn("svg", cleaned["iconHtml"])
        self.assertNotIn("svg", cleaned["iconMarkup"])
        self.assertEqual(cleaned["iconHtml"], '<i class="zi zi-airplane"></i>')

    def test_unknown_keys_are_dropped(self):
        field = IconPickerField()
        cleaned = field.clean(json.dumps({**icon_config["icon"], "onload": "alert(1)"}))
        self.assertNotIn("onload", cleaned)

    def test_icon_class_payload_is_rejected(self):
        field = IconPickerField()
        with self.assertRaises(ValidationError):
            field.clean(json.dumps({**icon_config["icon"], "iconClass": XSS_CLASS}))

    def test_icon_text_is_kept_as_plain_text(self):
        field = IconPickerField()
        cleaned = field.clean(json.dumps({**icon_config["icon"], "iconText": "<b>home</b>"}))
        self.assertEqual(cleaned["iconText"], "<b>home</b>")
        self.assertEqual(cleaned["iconHtml"], '<i class="zi zi-airplane">&lt;b&gt;home&lt;/b&gt;</i>')

    def test_non_string_values_are_rejected(self):
        field = IconPickerField()
        with self.assertRaises(ValidationError):
            field.clean(json.dumps({**icon_config["icon"], "iconText": ["x"]}))
        with self.assertRaises(ValidationError):
            field.clean(json.dumps(["zi", "zi-airplane"]))

    def test_library_payload_is_rejected(self):
        field = IconPickerField()
        for key in ("library", "libraryId", "libraryName"):
            with self.subTest(key=key), self.assertRaises(ValidationError):
                field.clean(json.dumps({**icon_config["icon"], key: 'x"); alert(1); ("'}))

    def test_legacy_class_string_is_converted(self):
        field = IconPickerField()
        cleaned = field.clean(json.dumps("fa fa-star"))
        self.assertEqual(cleaned["iconClass"], "fa fa-star")
        self.assertEqual(cleaned["library"], "")
        self.assertEqual(cleaned["iconHtml"], '<i class="fa fa-star"></i>')
        with self.assertRaises(ValidationError):
            field.clean(json.dumps(XSS_CLASS))

    def test_empty_value(self):
        field = IconPickerField(required=False)
        self.assertIsNone(field.clean(""))
        self.assertIsNone(field.clean("null"))
        self.assertIsNone(field.clean("[]"))
        self.assertIsNone(field.clean("{}"))

    def test_required_rejects_empty_containers(self):
        field = IconPickerField()
        for value in ("[]", "{}", "null"):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                field.clean(value)


class IconPickerWidgetTestCase(TestCase):
    def render(self, value):
        return IconPickerWidget().render("icon", value, attrs={"id": "id_icon"})

    def test_preview_is_built_from_class_not_stored_html(self):
        html = self.render(json.dumps({**icon_config["icon"], "iconHtml": XSS_HTML}))
        self.assertNotIn(XSS_HTML, html)
        self.assertIn('<i class="zi zi-airplane"></i>', html)

    def test_preview_escapes_class_and_text(self):
        html = self.render(json.dumps({"iconClass": XSS_CLASS, "iconText": "<b>x</b>", "library": "font-awesome"}))
        self.assertNotIn('onmouseover="alert', html)
        self.assertNotIn("<b>x</b>", html)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", html)

    def test_preview_legacy_string(self):
        html = self.render(json.dumps("fa fa-star"))
        self.assertIn('<i class="fa fa-star"></i>', html)

    def test_preview_invalid_json(self):
        html = self.render("not json")
        self.assertIn('<div class="icon-box"></div>', html)
        self.assertIn('<div class="empty-box">', html)
        self.assertNotIn("not json", html.split("<input", 1)[0])

    def test_library_is_js_escaped(self):
        html = self.render(json.dumps({**icon_config["icon"], "library": 'x"); alert(1); ("'}))
        self.assertNotIn('"); alert(1); ("', html.split("<script>", 1)[1])


class IconFormTestCase(TestCase):
    form_data = {"tag_type": "i", "icon_size": "", "padding_devices": ["xs"], "margin_devices": ["xs"]}

    def test_form_sanitizes_icon(self):
        form = IconForm(data={**self.form_data, "icon": json.dumps({**icon_config["icon"], "iconHtml": XSS_HTML})})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["config"]["icon"]["iconHtml"], '<i class="zi zi-airplane"></i>')

    def test_form_rejects_class_payload(self):
        form = IconForm(data={**self.form_data, "icon": json.dumps({**icon_config["icon"], "iconClass": XSS_CLASS})})
        self.assertFalse(form.is_valid())
        self.assertIn("icon", form.errors)


class GetIconHtmlTestCase(TestCase):
    def test_escapes_values(self):
        html = get_icon_html({"iconClass": XSS_CLASS, "iconText": "<b>x</b>"})
        self.assertEqual(html, '<i class="&quot; onmouseover=&quot;alert(2)">&lt;b&gt;x&lt;/b&gt;</i>')

    def test_template_tag_escapes_values(self):
        html = icon_tag({}, {"iconClass": XSS_CLASS, "iconText": "<b>x</b>"})
        self.assertNotIn('onmouseover="alert', html)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", html)

    def test_empty(self):
        self.assertEqual(get_icon_html(None), "")
        self.assertEqual(get_icon_html({}), "")
        self.assertEqual(get_icon_html(""), "")
