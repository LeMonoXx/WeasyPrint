"""Test the fonts features."""

import gc
import io
import tempfile
from pathlib import Path

from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.varLib import build

from weasyprint import CSS
from weasyprint.pdf.fonts import Font
from weasyprint.text.ffi import ffi, gobject, pango
from weasyprint.text.fonts import FontConfiguration

from .testing_utils import BASE_URL, assert_no_logs, render_pages


@assert_no_logs
def test_font_face():
    page, = render_pages('''
      <style>
        body { font-family: weasyprint }
      </style>
      <span>abc</span>''')
    html, = page.children
    body, = html.children
    line, = body.children
    assert line.width == 3 * 16


def test_font_face_harfbuzz_face_lifetime():
    font_config = FontConfiguration()
    CSS(string='''
      @font-face {
        font-family: bug;
        src: url(weasyprint.otf);
      }
    ''',
    base_url=BASE_URL, font_config=font_config)
    context = ffi.gc(
        pango.pango_font_map_create_context(font_config.font_map),
        gobject.g_object_unref)
    font_description = ffi.gc(
        pango.pango_font_description_new(), pango.pango_font_description_free)
    pango.pango_font_description_set_family(font_description, ffi.new('char[]', b'bug'))
    pango_font = ffi.gc(
        pango.pango_font_map_load_font(font_config.font_map, context, font_description),
        gobject.g_object_unref)
    font = Font(pango_font, font_description, 10)
    del context, font_description, pango_font, font_config
    gc.collect()
    font.clean({1: 'a', 2: 'b'}, hinting=False)


@assert_no_logs
def test_kerning_default():
    # Kerning and ligatures are on by default
    page, = render_pages('''
      <style>
        body { font-family: weasyprint }
      </style>
      <span>kk</span><span>liga</span>''')
    html, = page.children
    body, = html.children
    line, = body.children
    span1, span2 = line.children
    assert span1.width == 1.5 * 16
    assert span2.width == 1.5 * 16


@assert_no_logs
def test_ligatures_word_space():
    # Regression test for #1469.
    # Kerning and ligatures are on for text with increased word spacing.
    page, = render_pages('''
      <style>
        body { font-family: weasyprint; word-spacing: 1em; width: 10em }
      </style>
      aa liga aa''')
    html, = page.children
    body, = html.children
    assert len(body.children) == 1


@assert_no_logs
def test_kerning_deactivate():
    # Deactivate kerning
    page, = render_pages('''
      <style>
        @font-face {
          src: url(weasyprint.otf);
          font-family: no-kern;
          font-feature-settings: 'kern' 0;
        }
        @font-face {
          src: url(weasyprint.otf);
          font-family: kern;
        }
        span:nth-child(1) { font-family: kern }
        span:nth-child(2) { font-family: no-kern }
      </style>
      <span>kk</span><span>kk</span>''')
    html, = page.children
    body, = html.children
    line, = body.children
    span1, span2 = line.children
    assert span1.width == 1.5 * 16
    assert span2.width == 2 * 16


@assert_no_logs
def test_kerning_ligature_deactivate():
    # Deactivate kerning and ligatures
    page, = render_pages('''
      <style>
        @font-face {
          src: url(weasyprint.otf);
          font-family: no-kern-liga;
          font-feature-settings: 'kern' off;
          font-variant: no-common-ligatures;
        }
        @font-face {
          src: url(weasyprint.otf);
          font-family: kern-liga;
        }
        span:nth-child(1) { font-family: kern-liga }
        span:nth-child(2) { font-family: no-kern-liga }
      </style>
      <span>kk liga</span><span>kk liga</span>''')
    html, = page.children
    body, = html.children
    line, = body.children
    span1, span2 = line.children
    assert span1.width == (1.5 + 1 + 1.5) * 16
    assert span2.width == (2 + 1 + 4) * 16


@assert_no_logs
def test_font_face_descriptors():
    page, = render_pages(
        '''
        <style>
          @font-face {
            src: url(weasyprint.otf);
            font-family: weasyprint-variant;
            font-variant: sub
                          discretionary-ligatures
                          oldstyle-nums
                          slashed-zero;
          }
          span { font-family: weasyprint-variant }
        </style>'''
        '<span>kk</span>'
        '<span>subs</span>'
        '<span>dlig</span>'
        '<span>onum</span>'
        '<span>zero</span>')
    html, = page.children
    body, = html.children
    line, = body.children
    kern, subs, dlig, onum, zero = line.children
    assert kern.width == 1.5 * 16
    assert subs.width == 1.5 * 16
    assert dlig.width == 1.5 * 16
    assert onum.width == 1.5 * 16
    assert zero.width == 1.5 * 16


@assert_no_logs
def test_woff_simple():
    page, = render_pages(
      '''
      <style>
        @font-face {
          src: url(weasyprint.otf);
          font-family: weasyprint-otf;
        }
        @font-face {
          src: url(weasyprint.woff);
          font-family: weasyprint-woff;
        }
        @font-face {
          src: url(weasyprint.woff);
          font-family: weasyprint-woff-cached;
        }
        span:nth-child(1) { font-family: weasyprint-otf }
        span:nth-child(2) { font-family: weasyprint-woff }
        span:nth-child(3) { font-family: weasyprint-woff-cached }
        span:nth-child(4) { font-family: sans }
      </style>'''
      '<span>woff font</span>'
      '<span>woff font</span>'
      '<span>woff font</span>'
      '<span>woff font</span>')
    html, = page.children
    body, = html.children
    line, = body.children
    span1, span2, span3, span4 = line.children
    # otf font matches woff font
    assert span1.width == span2.width
    # otf font matches woff font loaded from cache
    assert span1.width == span3.width
    # the default font does not match the loaded fonts
    assert span1.width != span4.width


def _variable_probe():
    """A variable font whose A grows from 400 units at wght 200 to 700 at wght 700."""
    def master(path, advance):
        builder = FontBuilder(1000, isTTF=True)
        builder.setupGlyphOrder(['.notdef', 'A'])
        builder.setupCharacterMap({0x41: 'A'})
        empty = TTGlyphPen(None).glyph()
        pen = TTGlyphPen(None)
        pen.moveTo((0, 0))
        pen.lineTo((advance, 0))
        pen.lineTo((advance, 700))
        pen.lineTo((0, 700))
        pen.closePath()
        builder.setupGlyf({'.notdef': empty, 'A': pen.glyph()})
        builder.setupHorizontalMetrics({'.notdef': (500, 0), 'A': (advance, 0)})
        builder.setupHorizontalHeader(ascent=800, descent=-200)
        builder.setupNameTable({'familyName': 'Probe', 'styleName': 'Regular'})
        builder.setupOS2()
        builder.setupPost()
        builder.save(path)

    folder = Path(tempfile.mkdtemp())
    light, heavy = folder / 'light.ttf', folder / 'heavy.ttf'
    master(light, 400)
    master(heavy, 700)
    designspace = DesignSpaceDocument()
    axis = designspace.newAxisDescriptor()
    axis.tag = 'wght'
    axis.name = 'Weight'
    axis.minimum = 200
    axis.default = 200
    axis.maximum = 900
    designspace.addAxis(axis)
    for path, weight in ((light, 200), (heavy, 700)):
        source = designspace.newSourceDescriptor()
        source.path = str(path)
        source.familyName = 'Probe'
        source.styleName = 'Regular'
        source.location = {'Weight': weight}
        designspace.addSource(source)
    variable = build(designspace)[0]
    content = io.BytesIO()
    variable.save(content)
    return content.getvalue()


def _face(file_content, weight):
    font = Font.__new__(Font)
    font.bitmap = False
    font.tables = ['fvar', 'glyf', 'hmtx']
    font.file_content = file_content
    font.index = 0
    font.variations = {}
    font.weight = weight
    font.font_size = 12
    font.style = 0
    font.upem = 1000
    font.family = 'Probe'
    font._variable_width_cache = None
    return font


def test_variable_font_design_width_follows_weight():
    """Dictionary widths follow the instantiated advance, not the default one."""
    file_content = _variable_probe()
    regular = _face(file_content, 400)
    bold = _face(file_content, 700)
    # wght 200 is 400 units, wght 700 is 700. wght 400 interpolates to 520.
    assert regular.design_width(1) == 520
    assert bold.design_width(1) == 700
    assert regular.design_width(50) is None

    static = Font.__new__(Font)
    static.bitmap = False
    static.tables = ['glyf']
    assert static.design_width(1) is None
