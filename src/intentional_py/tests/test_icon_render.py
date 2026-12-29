import struct
import zlib

from intentional_py.gui import icon_render


def test_render_rgba_has_one_pixel_per_position_with_a_transparent_corner():
    size = 32
    pixels = icon_render.render_rgba(size, (31, 106, 165))

    assert len(pixels) == size * size * 4
    assert pixels[3] == 0  # top-left corner is outside the bubble


def test_accent_changes_the_badge_but_not_the_size():
    blue = icon_render.render_rgba(32, (31, 106, 165))
    red = icon_render.render_rgba(32, (220, 38, 38))

    assert len(blue) == len(red)
    assert blue != red


def test_render_png_is_a_valid_png_of_the_requested_size():
    png = icon_render.render_png(16, (31, 106, 165))

    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    width, height = struct.unpack(">II", png[16:24])
    assert (width, height) == (16, 16)
    idat_length = struct.unpack(">I", png[33:37])[0]
    raw = zlib.decompress(png[41 : 41 + idat_length])
    assert len(raw) == 16 * (1 + 16 * 4)  # one filter byte per row
