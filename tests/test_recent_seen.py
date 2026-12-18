"""Regression: reading a daily report before ingestion must not hide it."""
import tempfile
import unittest
from datetime import datetime
from email.utils import format_datetime
from unittest.mock import Mock, patch

import config
from main import recover_recent_seen, special_folders


class RecentSeenTests(unittest.TestCase):
    def test_recover_once_without_store(self):
        now = datetime.now(config.TIMEZONE)
        raw = (f"From: naoresponda@serpro.gov.br\r\nSubject: Provisionamentos\r\n"
               f"Date: {format_datetime(now)}\r\n\r\n<html><body>Teste</body></html>").encode()
        mail = Mock()
        mail.capabilities = ('X-GM-EXT-1',)
        mail.select.return_value = ("OK", [])
        mail.response.return_value = ("UIDVALIDITY", [b"123"])

        def uid(command, key, query, *args):
            if command == "search":
                if query == "X-GM-RAW":
                    self.assertIn("in:inbox from:naoresponda@serpro.gov.br after:", args[0])
                    return "OK", [b"8 9"]
                self.assertNotIn("SEEN", query)
                self.assertIn('FROM "serpro.gov.br"', query)
                self.assertIn("SINCE", query)
                return "OK", [b"8"]
            self.assertEqual(command, "fetch")
            self.assertIn("BODY.PEEK", query)
            header = b"1 (UID " + key + b" BODY[] {" + str(len(raw)).encode() + b"}"
            return "OK", [(header, raw), b")"]

        mail.uid.side_effect = uid
        with tempfile.TemporaryDirectory() as root, \
                patch("imap_client.connect_imap", return_value=mail), \
                patch("config.BACKUP_FOLDER", root), \
                patch("email_processor.BACKUP_FOLDER", root), \
                patch("email_processor.record_source_uid"):
            for expected in (1, 0):
                result = dict(emails=[], emails_found=0, processed_uids=[])
                recover_recent_seen(result)
                self.assertEqual(result["emails_found"], expected)
                self.assertEqual(result["processed_uids"], [])
                if expected:
                    self.assertEqual(result["emails"][0]["status"], "processed")
                    self.assertEqual(result["emails"][0]["uid"], "9")
            mail.select.assert_called_with("inbox", readonly=True)
            with self.assertRaises(RuntimeError):
                recover_recent_seen(dict(mailbox_uidvalidity=124, emails=[]))

    def test_localized_folders(self):
        mail = Mock()
        mail.list.return_value = ("OK", [
            rb'(\HasNoChildren \All) "/" "[Gmail]/Todos os e-mails"',
            rb'(\Junk) "/" "[Gmail]/Spam"',
            rb'(\Trash) "/" "[Gmail]/Lixeira"',
            rb'(\HasNoChildren) "/" "Outros"'])
        self.assertEqual(special_folders(mail), {
            "all": b'"[Gmail]/Todos os e-mails"', "junk": b'"[Gmail]/Spam"',
            "trash": b'"[Gmail]/Lixeira"'})
