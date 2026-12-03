import io
import tempfile
import unittest
from contextlib import redirect_stdout
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import MagicMock, patch

import email_processor
import imap_client


class FetchUnreadEmailsTests(unittest.TestCase):
    def setUp(self):
        self.mail = MagicMock()
        connection = patch.object(imap_client, "connect_imap", return_value=self.mail)
        connection.start()
        self.addCleanup(connection.stop)
        self.mail.select.return_value = ("OK", [])
        self.mail.response.return_value = ("UIDVALIDITY", [b"555"])

    def test_empty_inbox_is_a_successful_search(self):
        self.mail.uid.return_value = ("OK", [b""])
        self.assertEqual(imap_client.fetch_unread_emails(), [])
        self.mail.select.assert_called_once_with("inbox", readonly=True)
        self.mail.logout.assert_called_once()

    def test_search_failure_is_visible_to_the_caller(self):
        self.mail.uid.return_value = ("NO", [b""])
        with self.assertRaises(RuntimeError):
            imap_client.fetch_unread_emails()
        self.mail.logout.assert_called_once()

    def test_fetch_leaves_reports_unread_and_checks_full_body(self):
        self.mail.uid.side_effect = [("OK", [b"42"]), ("OK", [(b"1 (UID 42 BODY[] {4}", b"body"), b")"])]
        self.assertEqual(imap_client.fetch_unread_emails(), [{"uid": "42", "mailbox_uidvalidity": 555, "raw": b"body"}])
        self.mail.uid.assert_called_with("fetch", b"42", "(UID BODY.PEEK[])")

    def test_failed_fetch_preserves_other_messages_and_their_unread_order(self):
        self.mail.uid.side_effect = [
            ("OK", [b"42 43"]), ("OK", [None]), ("OK", [(b"2 (UID 43 BODY[] {4}", b"body"), b")"]),
        ]
        with patch.object(email_processor, "process_message", return_value={"status": "processed"}):
            result = email_processor.process_emails(commit=False, return_details=True)
        self.assertEqual(result["emails_found"], 2)
        self.assertEqual(result["emails"][0]["status"], "failed")
        self.assertEqual(result["processed_uids"], ["43"])
        self.assertEqual(result["mailbox_uidvalidity"], 555)


    def test_literal_uid_after_body_is_supported(self):
        self.assertEqual(imap_client.extract_verified_body(
            [(b"1 (BODY[] {4}", b"body"), b" UID 42)"], b"42"), b"body")

    def test_unverified_literal_is_never_accepted(self):
        for response in (
            [(b"1 (UID 43 BODY[] {4}", b"body"), b")"],
            [(b"1 (BODY[] {4}", b"body"), b")"],
            [(b"1 (UID 42 BODY[] {5}", b"body"), b")"],
            [(b"1 (UID 42 BODY[HEADER] {4}", b"body"), b")"],
            [(b"1 (UID 42 BODY[] {4}", b"body"), b" UID 43)"],
            [(b"1 (UID 42 BODY[] {4}", b"body")],
            [(b"1 (UID 42 BODY[] {4}", b"body"), b")",
             (b"2 (UID 42 BODY[] {4}", b"data"), b")"],
        ):
            with self.subTest(response=response):
                self.assertIsNone(imap_client.extract_verified_body(response, b"42"))

    def test_wrong_uid_body_does_not_reach_processing(self):
        self.mail.uid.side_effect = [
            ("OK", [b"42"]), ("OK", [(b"1 (UID 43 BODY[] {4}", b"body"), b")"]),
        ]
        with patch.object(email_processor, "process_message") as process:
            result = email_processor.process_emails(commit=False, return_details=True)
        self.assertEqual(result["processed_uids"], [])
        self.assertEqual(result["emails"][0]["status"], "failed")
        process.assert_not_called()


class AcknowledgementAndPrivacyTests(unittest.TestCase):
    def test_acknowledgement_is_counted_without_printing_uids(self):
        mail = MagicMock()
        mail.select.return_value = ("OK", [])
        mail.response.return_value = ("UIDVALIDITY", [b"555"])
        mail.uid.side_effect = [("OK", []), ("OK", [b"1 (UID 123456 FLAGS (\\Seen))"]), ("NO", [])]
        log = io.StringIO()
        with patch.object(imap_client, "connect_imap", return_value=mail), redirect_stdout(log):
            result = imap_client.mark_emails_as_seen(["123456", "987654", "123456"], 555)
        self.assertEqual(result, {"requested":2,"confirmed":1,"failed":1})
        self.assertNotIn("123456", log.getvalue())
        self.assertNotIn("987654", log.getvalue())
        mail.logout.assert_called_once()

    def test_acknowledgement_does_not_store_if_mailbox_unavailable(self):
        mail = MagicMock()
        mail.select.return_value = ("NO", [])
        with patch.object(imap_client, "connect_imap", return_value=mail):
            result = imap_client.mark_emails_as_seen(["123456"], 555)
        self.assertEqual(result, {"requested":1,"confirmed":0,"failed":1})
        mail.uid.assert_not_called()

    def test_changed_or_missing_uidvalidity_prevents_store(self):
        for response in (("UIDVALIDITY", [b"556"]), ("UIDVALIDITY", [None]), ("UIDVALIDITY", [b"0"])):
            with self.subTest(response=response):
                mail = MagicMock()
                mail.select.return_value = ("OK", [])
                mail.response.return_value = response
                with patch.object(imap_client, "connect_imap", return_value=mail):
                    result = imap_client.mark_emails_as_seen(["123456"], 555)
                self.assertEqual(result, {"requested":1,"confirmed":0,"failed":1})
                mail.uid.assert_not_called()

    def test_missing_expected_identity_does_not_connect(self):
        with patch.object(imap_client, "connect_imap") as connect:
            self.assertEqual(imap_client.mark_emails_as_seen(["1"]), {"requested":1,"confirmed":0,"failed":1})
            connect.assert_not_called()

    def test_store_ok_without_exact_uid_seen_is_not_confirmation(self):
        for replies in ([None], [b"1 (UID 123457 FLAGS (\\Seen))"],
                        [b"1 (UID 123456 FLAGS (\\Answered))"]):
            with self.subTest(replies=replies):
                mail = MagicMock()
                mail.select.return_value = ("OK", [])
                mail.response.return_value = ("UIDVALIDITY", [b"555"])
                mail.uid.side_effect = [("OK", []), ("OK", replies)]
                with patch.object(imap_client, "connect_imap", return_value=mail):
                    result = imap_client.mark_emails_as_seen(["123456"], 555)
                self.assertEqual(result, {"requested":1,"confirmed":0,"failed":1})

    def test_fetch_fails_closed_without_mailbox_identity(self):
        mail = MagicMock()
        mail.select.return_value = ("OK", [])
        mail.response.return_value = ("UIDVALIDITY", [None])
        with patch.object(imap_client, "connect_imap", return_value=mail):
            with self.assertRaises(RuntimeError):
                imap_client.fetch_unread_emails()
        mail.uid.assert_not_called()

    def test_mixed_identity_rejected_before_message_processing(self):
        messages = [{"uid":"1","mailbox_uidvalidity":555}, {"uid":"2","mailbox_uidvalidity":556}]
        with patch.object(email_processor, "fetch_unread_emails", return_value=messages), \
                patch.object(email_processor, "process_message") as process:
            with self.assertRaises(RuntimeError):
                email_processor.process_emails(commit=False, return_details=True)
            process.assert_not_called()

    def message(self, subject):
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["Date"] = "Mon, 23 Nov 2026 10:00:00 -0300"
        msg["From"] = "report@example.org"
        msg.set_content("Saldo: 1,00")
        return msg

    def test_recognized_identifier_in_subject_never_creates_public_path(self):
        cpf = "529.982.247-25"
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(email_processor, "BACKUP_FOLDER", temp):
                result = email_processor.process_message(self.message("CPF "+cpf), "1", return_detail=True)
            self.assertEqual(result["status"], "failed")
            self.assertEqual(result["reason"], "subject_identifier_requires_review")
            self.assertIsNone(result["slug"])
            self.assertEqual(list(Path(temp).iterdir()), [])

    def test_residual_known_identifier_after_body_processing_is_not_stored(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(email_processor, "BACKUP_FOLDER", temp), \
                    patch.object(email_processor, "get_email_body", return_value="<td>CPF &#53;29.982.247-25</td>"):
                result = email_processor.process_message(self.message("Relatorio teste"), "1", return_detail=True)
            self.assertEqual(result["status"], "failed")
            self.assertEqual(result["reason"], "body_identifier_requires_review")
            self.assertEqual(list(Path(temp).iterdir()), [])
