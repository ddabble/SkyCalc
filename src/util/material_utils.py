def convert_rgb_to_hex(rgb: str) -> str:
    """
    Converts a string like ``"255,3,160"`` to a string like ``"FF03A0"``.
    """
    r_hex, g_hex, b_hex = [
        hex(int(c)).removeprefix('0x').ljust(2, '0')
        for c in rgb.split(',')
    ]
    return f"{r_hex}{g_hex}{b_hex}"
