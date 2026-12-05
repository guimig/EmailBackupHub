import unittest
from html.parser import HTMLParser

from passive_table_pilot import CSP, Unsupported, parse_tables, project


class Inspection(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.attrs = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attrs.extend((tag, k, v) for k, v in attrs)


class PassiveProjectionTests(unittest.TestCase):
    def test_exact_table_model_and_money(self):
        source = ('<html><head><title>Relatorio</title></head><body>'
                  '<p>Competencia externa</p><table style="color:red"><tr>'
                  '<th colspan=2>Valor</th></tr><tr><td rowspan=2>R$ 1.234,56</td>'
                  '<td><b>-7,00</b><br> &amp; 0,00</td></tr>'
                  '<tr><td></td></tr></table></body></html>').encode()
        rendered, counts = project(source)
        self.assertEqual(parse_tables(source.decode())[0], parse_tables(rendered)[0])
        self.assertEqual(counts["tables"], 1)
        self.assertEqual(counts["rows"], 3)
        self.assertEqual(counts["cells"], 4)
        self.assertGreater(counts["outside_cell_nonwhitespace_chars"], 0)
        self.assertIn("R$ 1.234,56", rendered)
        self.assertIn("-7,00\n &amp; 0,00", rendered)
        self.assertNotIn("Competencia externa", rendered)
        self.assertNotIn("color:red", rendered)

    def test_source_attributes_and_markup_not_forwarded(self):
        source = (b'<table><tr><td style="background:url(https://invalid.example/x)">'
                  b'<a href="javascript:alert(1)">text</a><img src="//invalid.example/x">'
                  b'&lt;script&gt;alert(1)&lt;/script&gt;</td></tr></table>')
        rendered, _ = project(source)
        p = Inspection()
        p.feed(rendered)
        self.assertFalse({"script", "img", "a", "iframe", "form"}.intersection(p.tags))
        self.assertFalse({"src", "href", "style", "srcdoc"}.intersection(k for _, k, _ in p.attrs))
        self.assertIn(("meta", "content", CSP), p.attrs)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", rendered)
        self.assertNotIn("invalid.example", rendered)

    def test_active_or_ambiguous_source_refused(self):
        for fragment in ('<script>alert(1)</script>', '<svg/>', '<iframe srcdoc="x"></iframe>',
                         '<a onclick="x()">x</a>', '<meta http-equiv="refresh" content="0;url=/">'):
            with self.subTest(fragment=fragment), self.assertRaisesRegex(Unsupported, "active_or_ambiguous"):
                project(("<table><tr><td>" + fragment + "</td></tr></table>").encode())

    def test_nested_unclosed_and_group_relative_span_refused(self):
        for source in (b"<table><tr><td><table></table></td></tr></table>",
                       b"<table><tr><td>unclosed",
                       b"<table><tr><td rowspan=0>ambiguous</td></tr></table>",
                       b"<table><tr><td colspan=2 colspan=3>x</td></tr></table>",
                       b"<table><tr><th>x</td></tr></table>",
                       b"<p>no tables</p>"):
            with self.subTest(source=source), self.assertRaises(Unsupported):
                project(source)

    def test_implicit_closures_are_counted_not_silent(self):
        rendered, counts = project(b"<table><tr><td>1<td>2<tr><td>3</table>")
        self.assertEqual(counts["implicit_cell_closures"], 3)
        self.assertEqual(counts["implicit_row_closures"], 2)
        self.assertEqual(counts["cells"], 3)
        self.assertEqual(parse_tables(rendered)[1]["implicit_cell_closures"], 0)

    def test_split_identifier_rejected_after_text_reconstruction(self):
        with self.assertRaisesRegex(Unsupported, "known_identifier"):
            project(b"<table><tr><td>SI<span>APE</span> 1234567</td></tr></table>")

    def test_no_source_writes_and_no_null_text(self):
        with self.assertRaisesRegex(Unsupported, "null_character"):
            project(b"<table><tr><td>\x00</td></tr></table>")
        rendered, _ = project(b"<table><tr><td>&#x3c;td&#x3e;</td></tr></table>")
        self.assertIn("&lt;td&gt;", rendered)


if __name__ == "__main__":
    unittest.main()
