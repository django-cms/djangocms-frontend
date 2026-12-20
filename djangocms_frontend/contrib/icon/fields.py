import json
import re

from django.core.exceptions import ValidationError
from django.forms.fields import JSONField, TextInput
from django.templatetags.static import static
from django.utils.html import escape, format_html
from django.utils.translation import gettext_lazy as _

from djangocms_frontend.contrib.icon.conf import ICON_LIBRARIES, VENDOR_PATH

#: CSS class and library names as emitted by the supported icon libraries: letters, digits, ``-`` and ``_``
ICON_CLASS_RE = re.compile(r"^[\w\s-]*$")

#: Keys the universal icon picker stores for a selected icon
ICON_KEYS = ("libraryId", "libraryName", "iconHtml", "iconMarkup", "iconClass", "iconText", "library")


def get_icon_html(icon):
    """Build the markup of an icon from its validated ``iconClass`` and ``iconText``.

    ``iconHtml`` as stored by the picker is never trusted: the markup is always rebuilt
    from the class names and text, both of which are escaped.
    """
    if isinstance(icon, str):
        # Probably djangocms_icon classes
        return format_html('<i class="{}"></i>', icon) if icon else ""
    if isinstance(icon, dict):
        icon_class = icon.get("iconClass") or ""
        icon_text = icon.get("iconText") or ""
        if icon_class or icon_text:
            return format_html('<i class="{}">{}</i>', icon_class, icon_text)
    return ""


class IconPickerWidget(TextInput):  # pragma: no cover
    class Media:
        js = (f"{VENDOR_PATH}/js/universal-icon-picker.min.js",)

    template_name = "djangocms_frontend/admin/widgets/icon_picker.html"

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        if isinstance(value, str):
            try:
                json_obj = json.loads(value) or {}
            except ValueError:
                json_obj = {}
        else:
            json_obj = value or {}
        context["widget"]["preview"] = get_icon_html(json_obj)
        context["widget"]["library"] = json_obj.get("library", "") if isinstance(json_obj, dict) else ""
        context["icon_libraries"] = [
            (
                key,
                key.title(),
                static(f"{VENDOR_PATH}/icons-libraries/{value[0]}"),
                value[1] if "/" in value[1] else static(f"{VENDOR_PATH}/stylesheets/{value[1]}"),
            )
            for key, value in ICON_LIBRARIES.items()
        ]
        return context


class IconPickerField(JSONField):
    default_error_messages = {
        "invalid_icon": _("Enter a valid icon."),
    }

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", IconPickerWidget)
        super().__init__(*args, **kwargs)

    def _validate_class(self, value):
        if not isinstance(value, str) or not ICON_CLASS_RE.match(value):
            raise ValidationError(self.error_messages["invalid_icon"], code="invalid_icon")
        return value.strip()

    def clean(self, value):
        """Only accept icon data the picker can produce and rebuild its HTML preview.

        The picker stores a JSON object with the icon's class names, text and library.
        Class and library names are restricted to CSS class characters, all other values
        are plain strings and the ``iconHtml`` preview is rebuilt from the validated values
        so no attacker-supplied markup is ever stored. Legacy djangocms-icon class strings
        are converted to the same object shape.
        """
        value = super().clean(value)
        if value in self.empty_values:
            return None
        if isinstance(value, str):
            # Legacy djangocms_icon class string
            value = {"iconClass": value}
        if not isinstance(value, dict):
            raise ValidationError(self.error_messages["invalid_icon"], code="invalid_icon")
        icon = {}
        for key in ICON_KEYS:
            if key in ("iconHtml", "iconMarkup"):
                continue
            item = value.get(key, "")
            if item is None:
                item = ""
            if not isinstance(item, str):
                raise ValidationError(self.error_messages["invalid_icon"], code="invalid_icon")
            icon[key] = item
        for key in ("iconClass", "library", "libraryId", "libraryName"):
            icon[key] = self._validate_class(icon[key])
        icon["iconHtml"] = str(get_icon_html(icon))
        icon["iconMarkup"] = escape(icon["iconHtml"])
        return icon
