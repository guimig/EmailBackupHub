import imaplib
import re
from config import IMAP_SERVER, IMAP_PORT, EMAIL_ADDRESS, EMAIL_PASSWORD, EMAIL_SENDER


def connect_imap():
    if not EMAIL_ADDRESS or not EMAIL_PASSWORD:
        raise RuntimeError("GMAIL_EMAIL e GMAIL_PASSWORD devem estar definidos.")

    mail = imaplib.IMAP4_SSL(IMAP_SERVER, IMAP_PORT, timeout=60)
    try:
        mail.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
    except Exception:
        mail.shutdown()
        raise
    return mail


def mailbox_uidvalidity(mail):
    """Return the selected mailbox's IMAP UID namespace; never log it."""
    response_type, values = mail.response("UIDVALIDITY")
    if response_type != "UIDVALIDITY" or not isinstance(values, (list, tuple)) or len(values) != 1:
        raise RuntimeError("IMAP mailbox identity unavailable")
    value = values[0]
    if not isinstance(value, bytes) or not re.fullmatch(rb"[0-9]{1,10}", value):
        raise RuntimeError("IMAP mailbox identity invalid")
    number = int(value)
    if not 1 <= number <= 4294967295:
        raise RuntimeError("IMAP mailbox identity invalid")
    return number


def extract_verified_body(items, uid):
    """Require one complete BODY[] literal bound to the requested UID."""
    if not isinstance(items, (list, tuple)):
        return None
    candidates = []
    for index, item in enumerate(items):
        if not isinstance(item, tuple) or len(item) != 2:
            continue
        header, body = item
        if not isinstance(header, bytes) or not isinstance(body, bytes):
            continue
        literal = re.search(rb"\bBODY\[\]\s+\{([0-9]{1,20})\}$", header, re.IGNORECASE)
        if not literal or int(literal.group(1)) != len(body) or not body:
            continue
        suffix = items[index + 1] if index + 1 < len(items) else None
        if not isinstance(suffix, bytes) or not re.fullmatch(rb"\s*(?:UID\s+[0-9]+\s*)?\)", suffix, re.IGNORECASE):
            continue
        identities = re.findall(rb"\bUID\s+([0-9]+)\b", header + b" " + suffix, re.IGNORECASE)
        if len(identities) == 1 and identities[0] == uid:
            candidates.append(body)
    return candidates[0] if len(candidates) == 1 else None


def fetch_unread_emails():
    mail = connect_imap()
    try:
        status, _ = mail.select("inbox", readonly=True)
        if status != "OK":
            raise RuntimeError("O IMAP não conseguiu abrir a caixa de entrada.")

        identity = mailbox_uidvalidity(mail)
        status, messages = mail.uid("search", None, f'(UNSEEN FROM "{EMAIL_SENDER}")')
        if status != "OK" or not messages or not isinstance(messages[0], bytes):
            raise RuntimeError("O IMAP não retornou um resultado válido para a busca.")

        emails = []
        for email_uid in messages[0].split():
            status, msg_data = mail.uid("fetch", email_uid, "(UID BODY.PEEK[])")
            uid = email_uid.decode("ascii")
            if status != "OK":
                emails.append({"uid": uid, "mailbox_uidvalidity": identity, "fetch_error": "O IMAP recusou a leitura do relatório."})
                continue
            raw = extract_verified_body(msg_data, email_uid)
            if raw:
                emails.append({"uid": uid, "mailbox_uidvalidity": identity, "raw": raw})
            else:
                emails.append({"uid": uid, "mailbox_uidvalidity": identity, "fetch_error": "O IMAP não retornou um corpo completo com UID confirmado."})
        return emails
    finally:
        try:
            mail.logout()
        except (OSError, imaplib.IMAP4.error):
            pass


def seen_flag_confirmed(mail, uid):
    """STORE OK alone does not prove a UID still exists or carries Seen."""
    status, items = mail.uid("fetch", uid, "(UID FLAGS)")
    if status != "OK" or not isinstance(items, (list, tuple)):
        return False
    expected = int(uid)
    for item in items:
        if not isinstance(item, bytes):
            continue
        match = re.search(rb"\bUID\s+([0-9]+)\b", item, flags=re.IGNORECASE)
        if match and int(match.group(1)) == expected:
            flags = imaplib.ParseFlags(item)
            if any(flag.lower() == b"\\seen" for flag in flags):
                return True
    return False


def mark_emails_as_seen(email_uids, expected_uidvalidity=None):
    # Acknowledgement happens only after publication. Return counts, never UIDs.
    uids = list(dict.fromkeys(str(uid) for uid in (email_uids or [])))
    result = {"requested": len(uids), "confirmed": 0, "failed": 0}
    if not uids:
        return result
    if type(expected_uidvalidity) is not int or not 1 <= expected_uidvalidity <= 4294967295:
        return {**result, "failed": len(uids)}

    mail = None
    try:
        mail = connect_imap()
        status, _ = mail.select("inbox")
        if status != "OK":
            raise RuntimeError("IMAP acknowledgement mailbox unavailable")
        if mailbox_uidvalidity(mail) != expected_uidvalidity:
            raise RuntimeError("IMAP mailbox identity changed")
        for uid in uids:
            if not re.fullmatch(r"[0-9]{1,10}", uid) or not 1 <= int(uid) <= 4294967295:
                continue
            try:
                status, _ = mail.uid("store", uid, "+FLAGS", "(\\Seen)")
                if status == "OK" and seen_flag_confirmed(mail, uid):
                    result["confirmed"] += 1
            except (OSError, imaplib.IMAP4.error):
                # A later independent acknowledgement can still succeed.
                continue
    except Exception:
        # No mailbox identifiers or exception text enter the public log.
        print("Confirmacao IMAP incompleta: identidade ou caixa nao verificada.")
    finally:
        if mail:
            try:
                mail.logout()
            except Exception:
                pass
    result["failed"] = result["requested"] - result["confirmed"]
    return result
