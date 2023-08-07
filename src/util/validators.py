from django.core.validators import RegexValidator


hex_color_validator = RegexValidator(
    r"^[0-9A-F]{6}$",
    "A hex color code must be six uppercase hexadecimal digits (0-9 and A-F).",
)
