import io
import json
import tempfile
import zipfile
import zlib
from unittest.mock import patch

import pypdf
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice

from . import net, scan
from .models import BlockedAddress, Certificate, Download, DownloadRecord, Message, Post, Visit

PRIVATE = tempfile.mkdtemp()


def make_pdf(js=False, password=None):
    w = pypdf.PdfWriter()
    w.add_blank_page(100, 100)
    if js:
        g = pypdf.generic
        w._root_object[g.NameObject("/OpenAction")] = g.DictionaryObject({g.NameObject("/S"): g.NameObject("/JavaScript"), g.NameObject("/JS"): g.TextStringObject("app.alert(1)")})
    if password:
        w.encrypt(password)
    out = io.BytesIO()
    w.write(out)
    return out.getvalue()


def packed_pdf(inner=b"5 0 <</S/JavaScript/JS(app.alert(1))>>", header=4, indexed=True, kind=b"/ObjStm"):
    """One object inside a compressed stream, with a long dictionary and a predictor."""
    rows = b"".join(b"\x00" + inner[i:i + 8].ljust(8) for i in range(0, len(inner), 8))
    body = zlib.compress(rows)
    objs = {1: b"<</Type/Catalog/Pages 2 0 R/Names 5 0 R>>", 2: b"<</Type/Pages/Kids[]/Count 0>>",
            4: b"<</Type" + kind + b" " * 900 + b"/N 1/First 4/Filter/FlateDecode/DecodeParms<</Predictor 12/Columns 8>>/Length %d>>stream\n" % len(body) + body + b"\nendstream"}
    data, at = b"%PDF-1.7\n", {}
    for n, o in objs.items():
        at[n] = len(data)
        data += b"%d 0 obj" % (header if n == 4 else n) + o + b"\nendobj\n"
    start = len(data)
    table = b"".join(bytes([t]) + a.to_bytes(3, "big") + bytes([i]) for t, a, i in [(0, 0, 0), (1, at[1], 0), (1, at[2], 0), (1, start, 0), (1, at[4], 0), (2, 4, 0) if indexed else (0, 0, 0)])
    return data + b"3 0 obj<</Type/XRef/Size 6/Root 1 0 R/W[1 3 1]/Length %d>>stream\n" % len(table) + table + b"\nendstream\nendobj\nstartxref\n%d\n%%%%EOF" % start
LIMITS = {"LOOKUP_IP": False, "TELEGRAM_TOKEN": "", "VIRUSTOTAL_KEY": "", "CLAMAV_HOST": "", "OLLAMA_URL": "", "PRIVATE_ROOT": PRIVATE, "CORS_ALLOWED_ORIGINS": ["http://localhost:5199"], "SECURE_SSL_REDIRECT": False}


@override_settings(**LIMITS)
class ContentTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_api_matches_bundled_file_and_follows_edits(self):
        call_command("seed_content", stdout=io.StringIO())
        live = self.client.get("/api/content").json()
        bundled = json.loads(open("../src/data/content.json", encoding="utf8").read())
        self.assertEqual(live.keys(), bundled.keys())
        for key in ("profile", "social", "focus", "skills", "certificates", "awards", "documents", "downloads", "posts"):
            self.assertEqual(live[key], bundled[key], key)
        for i in range(8):
            Post.objects.create(title=f"Post {i}", date="2026-12-01", body="x")
        self.assertEqual((len(self.client.get("/api/content").json()["posts"]), self.client.get("/api/content").json()["more"]), (6, True))
        self.assertEqual(len(self.client.get("/api/posts?page=2").json()["posts"]), 2)
        Certificate.objects.create(title="New one", issuer="Issuer", order=1)
        self.assertEqual(self.client.get("/api/content").json()["certificates"][0]["title"], "New one")


@override_settings(**LIMITS)
class MessageTests(TestCase):
    def setUp(self):
        cache.clear()

    form = {"name": "Visitor", "email": "a@example.com", "message": "Hello"}

    def send(self, name=None, data=b"", **extra):
        files = {"file": SimpleUploadedFile(name, data)} if name else {}
        return self.client.post("/api/messages", {**self.form, **files, **extra}, HTTP_ORIGIN="http://localhost:5199")

    def work(self, **checks):
        with patch.object(net, "check_email", return_value="ok"), patch.object(scan, "clamav", return_value=checks.get("av", "clean")), patch("portfolio.alerts.send", return_value=77) as t:
            call_command("worker", once=True)
        return t

    def test_message_is_stored_checked_and_alerted(self):
        self.assertEqual(self.send().status_code, 201)
        alert = self.work()
        self.assertEqual(Message.objects.get().email_check, "ok")
        self.assertIn("Visitor", alert.call_args_list[0][0][0])

    def test_rejects_bad_input(self):
        self.assertEqual(self.send(email="nope").status_code, 400)
        self.assertEqual(self.send("run.exe", b"MZ").status_code, 400)
        self.assertEqual(self.send("cv.pdf", b"MZ not a pdf").status_code, 400)
        self.assertEqual(self.send("big.txt", b"a" * (5 * 1024 * 1024 + 1)).status_code, 413)
        self.assertEqual(Message.objects.count(), 0)

    def test_other_websites_cannot_post(self):
        self.assertEqual(self.client.post("/api/messages", self.form, HTTP_ORIGIN="https://evil.example").status_code, 403)

    def test_hidden_active_content_is_found(self):
        def docx(rels, name="word/_rels/settings.xml.rels"):
            f = io.BytesIO()
            with zipfile.ZipFile(f, "w") as z:
                z.writestr(name, rels)
            return f.getvalue()

        link = "<Relationships><Relationship TargetMode='External' Target='http://x' Type='http://o/{}'/></Relationships>"
        locked = bytearray(docx(link.format("hyperlink")))
        for sign, at in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):  # set the encryption bit
            locked[locked.find(sign) + at] |= 1
        for name, data, want in [
            ("a.pdf", make_pdf(js=True), True), ("b.pdf", packed_pdf(), True), ("c.pdf", make_pdf(), False), ("p.pdf", make_pdf(password="x"), True), ("q.pdf", b"%PDF-1.7 junk", True),
            ("extra.pdf", make_pdf() + b"\n99 0 obj<</S/J#61vaScript>>endobj", True), ("ok.csv", b"name,total,phone\nA,-5,+880 1643-537724\n", False), ("bom.csv", b"\xef\xbb\xbf=1+1", True),
            ("gap.pdf", make_pdf() + b"\n99%x\n0\tobj<</A 1>>endobj", True), ("again.pdf", make_pdf() + b"\n1 0 obj<</Type/Obj#53tm/N 1>>stream\nx\nendstream endobj", True),
            ("plain-pack.pdf", packed_pdf(b"5 0 <</Note(hello)>>"), False), ("renamed.pdf", packed_pdf(b"5 0 <</Note(hello)>>", header=7), True), ("unindexed.pdf", packed_pdf(b"5 0 <</Note(hello)>>", indexed=False), True),
            ("lying.pdf", packed_pdf(b"8 0 <</Note(hello)>>"), True), ("disguised.pdf", packed_pdf(b"5 0 <</Note(hello)>>", kind=b"/Other", indexed=False), True),
            ("far.pdf", make_pdf() + b"\n1 0 obj<<" + b" " * 9000 + b"/Type/ObjStm>>stream\nx\nendstream endobj", True), ("wide.pdf", make_pdf() + b"\n1" + b" " * 500 + b"0 %" + b"c" * 900 + b"\nobj<<>>endobj", True),
            ("sep.csv", b"\xef\xbb\xbfSEP=~\na~=1+1", True), ("num.csv", b"a;b\nx;=1+cmd", True), ("quote.csv", b'a,"' + b" " * 40 + b'@SUM(1)"', True), ("ole.docx", docx(link.replace("TargetMode='External'", "").format("oleObject")), True),
            ("types.docx", docx("<Types><Override ContentType='application/vnd.ms-word.vbaData+xml'/></Types>", "[Content_Types].xml"), True), ("bad.csv", b"name\n =HYPERLINK(1)", True), ("slow.csv", b"\n" * 4_000_000, False),
            ("d.docx", docx(link.format("attachedTemplate")), True), ("e.docx", docx(link.format("hyperlink")), False), ("f.docx", bytes(locked), True), ("g.docx", b"PK\x03\x04junk", True),
        ]:
            self.assertEqual(bool(scan.active_content(name, data)), want, name)

    def test_one_broken_record_does_not_stop_the_queue(self):
        self.send("a.txt", b"hi")
        self.send()
        with patch.object(scan, "active_content", side_effect=MemoryError):
            self.work()
        self.assertEqual(Message.objects.filter(done=False).count(), 0)
        self.assertEqual(Message.objects.exclude(file="").get().verdict, "failed")

    def test_file_stays_locked_while_a_scanner_is_down(self):
        self.send("a.txt", b"hi")
        with patch.object(net, "check_email", return_value="ok"), patch("portfolio.alerts.send", return_value=1), patch.object(scan, "clamav", side_effect=OSError):
            for _ in range(5):
                cache.delete("recheck")
                call_command("worker", once=True)
            self.assertEqual(Message.objects.get().verdict, "waiting")
        cache.delete("recheck")
        self.work()
        self.assertEqual(Message.objects.get().verdict, "clean")

    def test_long_message_still_fits_and_arrives(self):
        from . import alerts

        msg = Message.objects.create(ip="8.8.8.8", name="&" * 120, email="a@example.com", body="<&>" * 1600, filename="&" * 160, verdict="clean")
        card = alerts.message_card(msg)
        self.assertLess(len(card), 4096)
        self.assertTrue(card.count("<blockquote>") == card.count("</blockquote>") == 1)

    def test_same_message_is_stored_once(self):
        self.assertEqual([self.send(key="abc").status_code for _ in range(2)], [201, 200])
        self.assertEqual(Message.objects.count(), 1)

    def test_bot_trap_and_rate_limit(self):
        self.send(website="spam")
        self.assertEqual(Message.objects.count(), 0)
        codes = [self.send().status_code for _ in range(6)]
        self.assertEqual(codes, [201] * 5 + [429])

    def test_file_verdicts(self):
        doc = io.BytesIO()
        with zipfile.ZipFile(doc, "w") as z:
            z.writestr("word/vbaProject.bin", "x")
        for name, data, av, want in [("a.pdf", make_pdf(), "clean", "clean"), ("b.pdf", make_pdf(js=True), "clean", "suspicious"), ("c.docx", doc.getvalue(), "clean", "suspicious"), ("d.txt", b"text", "Eicar-Test", "dangerous"), ("e.txt", b"text", "not checked", "unverified")]:
            Message.objects.all().delete()
            self.assertEqual(self.send(name, data).status_code, 201, name)
            self.work(av=av)
            self.assertEqual(Message.objects.get().verdict, want, name)


@override_settings(**LIMITS)
class CVTests(TestCase):
    def setUp(self):
        cache.clear()
        call_command("seed_content", stdout=io.StringIO())

    def text(self, kind):
        r = self.client.get(f"/api/{kind}.pdf")
        return int(r["X-Pages"]), " ".join(p.extract_text() for p in pypdf.PdfReader(io.BytesIO(r.content)).pages)

    def test_documents_follow_the_panel(self):
        from .models import CVItem, Profile

        self.assertEqual((self.text("cv")[0], self.text("resume")[0]), (3, 1))
        Profile.objects.get().details.create(label="Nationality", value="Bangladeshi", on_resume=True, on_site=True)
        CVItem.objects.create(profile=Profile.objects.get(), section="certificate", title="Splunk <Core> & more", place="Splunk", in_resume=True)
        p = Profile.objects.get()
        p.phone = "+880 100"
        p.save()
        for kind in ("cv", "resume"):
            for word in ("+880 100", "Nationality", "Splunk <Core> & more"):
                self.assertIn(word, self.text(kind)[1])
        profile = self.client.get("/api/content").json()["profile"]
        self.assertEqual((profile["phone"], profile["details"][0]["label"]), ("+880 100", "Nationality"))

    def test_preview_is_private(self):
        self.assertEqual(self.client.get("/panel/cv/cv/1").status_code, 302)
        self.assertEqual(self.client.get("/panel/photo").status_code, 302)


@override_settings(**LIMITS)
class DownloadTests(TestCase):
    def test_file_is_shared_counted_and_recorded(self):
        item = Download.objects.create(title="Tool", file=SimpleUploadedFile("tool.zip", b"PK data"))
        r = self.client.get(f"/get/{item.pk}")
        self.assertEqual(b"".join(r.streaming_content), b"PK data")
        self.assertIn('attachment; filename="tool.zip"', r["Content-Disposition"])
        self.client.get(f"/get/{item.pk}")
        item.refresh_from_db()
        self.assertEqual((item.count, item.size, item.sha256), (1, 7, scan.fingerprint(b"PK data")))
        call_command("worker", once=True)
        self.assertTrue(DownloadRecord.objects.get().done)

    def test_hidden_file_is_not_served(self):
        item = Download.objects.create(title="Draft", file=SimpleUploadedFile("a.txt", b"x"), visible=False)
        self.assertEqual(self.client.get(f"/get/{item.pk}").status_code, 404)


@override_settings(**LIMITS)
class TelegramTests(TestCase):
    def test_token_is_encrypted_and_only_the_right_chat_is_linked(self):
        from . import alerts
        from .models import Telegram

        t = Telegram.load()
        t.set_token("123:secret")
        t.code = "abc"
        t.save()
        self.assertNotIn("secret", Telegram.load().token)
        self.assertEqual(Telegram.load().get_token(), "123:secret")
        sent = []

        def fake(token, method, **p):
            if method == "getUpdates":
                msg = lambda i, chat, text: {"update_id": i, "message": {"chat": {"id": chat, "type": "private"}, "text": text}}
                return [msg(1, 666, "/start wrong"), msg(2, 42, "/start abc"), msg(3, 666, "/inbox"), msg(4, 42, "/status")]
            if "chat_id" in p:
                sent.append(p["chat_id"])
            return {"message_id": 1}

        with patch.object(alerts, "call", side_effect=fake):
            alerts.poll()
        t = Telegram.load()
        self.assertEqual((t.chat, t.code, t.offset), ("42", "", 5))
        self.assertEqual(set(sent), {"42"})
        self.assertEqual(len(sent), 2)

    def test_reply_buttons_and_hook(self):
        from . import alerts, mail
        from .models import Reply, Telegram

        t = Telegram.load()
        t.set_token("123:secret")
        t.set_mail_key("mailkey")
        t.chat, t.hook, t.mail_from = "42", "hooksecret", "me@example.com"
        t.save()
        self.assertNotIn("mailkey", Telegram.load().mail_key)
        call_command("seed_content", stdout=io.StringIO())
        msg = Message.objects.create(ip="8.8.8.8", name="<b>Eve</b>", email="a@example.com", body="hi <script>", telegram_id=900)
        self.assertNotIn("<script>", alerts.message_card(msg))
        self.assertIn("&lt;b&gt;Eve", alerts.message_card(msg))
        chat = {"id": 42, "type": "private"}
        push = lambda update, key="hooksecret": self.client.post("/api/telegram", json.dumps(update), content_type="application/json", HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=key).status_code
        tap = lambda data, who=42: push({"callback_query": {"id": "1", "from": {"id": who}, "data": data, "message": {"message_id": 5}}})
        with patch.object(alerts, "call", return_value={"message_id": 901}), patch.object(mail.requests, "post") as post:
            post.return_value.ok = True
            self.assertEqual(push({"message": {"chat": chat, "text": "/status"}}, "wrong"), 403)
            tap("block:9.9.9.9", who=666)
            self.assertFalse(BlockedAddress.objects.exists())
            tap("block:9.9.9.9")
            self.assertTrue(BlockedAddress.objects.filter(ip="9.9.9.9").exists())
            tap("unblock:9.9.9.9")
            self.assertFalse(BlockedAddress.objects.exists())
            tap("mute:probes")
            self.assertFalse(Telegram.load().probes)
            for c in alerts.COMMANDS:
                self.assertEqual(push({"message": {"chat": chat, "text": f"/{c}"}}), 200)
            Message.objects.filter(pk=msg.pk).update(telegram_id=900)
            push({"message": {"chat": chat, "text": "Thank you, Eve", "reply_to_message": {"message_id": 900}}})
            self.assertEqual(post.call_args.kwargs["json"]["to"], ["a@example.com"])
        self.assertEqual(Reply.objects.get().body, "Thank you, Eve")
        self.assertTrue(Message.objects.get().read)


@override_settings(**LIMITS)
class SecurityTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_superuser("owner", "o@example.com", "a-long-test-passphrase")

    def login(self):
        r = self.client.post("/account/login/", {"login_view-current_step": "auth", "auth-username": "owner", "auth-password": "a-long-test-passphrase"})
        device = TOTPDevice.objects.filter(user=self.user).first()
        if device:
            code = f"{totp(device.bin_key):06d}"
            r = self.client.post("/account/login/", {"login_view-current_step": "token", "token-otp_token": code})
        return r

    def test_password_alone_does_not_open_the_panel(self):
        self.login()
        self.assertNotEqual(self.client.get("/panel/").status_code, 200)
        self.assertRedirects(self.client.get("/enter/"), "/account/two_factor/setup/")
        self.assertContains(self.client.get("/account/two_factor/setup/"), "Two-Factor")

    def test_password_with_code_opens_the_panel(self):
        TOTPDevice.objects.create(user=self.user, name="default", confirmed=True)
        self.login()
        for url in ("/panel/", "/panel/portfolio/message/", "/panel/portfolio/visit/", "/panel/portfolio/certificate/add/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        msg = Message.objects.create(ip="8.8.8.8", name="n", email="a@example.com", body="b", filename="x.txt", file=SimpleUploadedFile("x.txt", b"hi"), verdict="dangerous")
        url = f"/panel/portfolio/message/{msg.pk}/file/"
        self.assertEqual(self.client.get(url).status_code, 404)
        Message.objects.update(verdict="clean")
        self.assertIn("attachment", self.client.get(url)["Content-Disposition"])

    def test_blocking_needs_its_own_permission(self):
        from django.contrib.auth.models import Permission

        Visit.objects.create(ip="8.8.8.8", path="/")
        Visit.objects.create(ip="127.0.0.1", path="/")
        self.user.is_superuser = False
        self.user.save()
        self.user.user_permissions.set(Permission.objects.filter(codename__in=["view_visit", "change_visit"]))
        TOTPDevice.objects.create(user=self.user, name="default", confirmed=True)
        self.login()
        act = lambda: self.client.post("/panel/portfolio/visit/", {"action": "block", "_selected_action": [v.pk for v in Visit.objects.all()]})
        act()
        self.assertEqual(BlockedAddress.objects.count(), 0)
        self.user.is_superuser = True
        self.user.save()
        act()
        self.assertEqual([b.ip for b in BlockedAddress.objects.all()], ["8.8.8.8"])

    def test_uploaded_page_cannot_run_on_the_panel_address(self):
        root = tempfile.mkdtemp()
        open(f"{root}/x.html", "w").close()
        with override_settings(MEDIA_ROOT=root):
            r = self.client.get("/media/x.html")
        self.assertEqual(r["Content-Disposition"], "attachment")
        self.assertIn("sandbox", r["Content-Security-Policy"])

    def test_dashboard_follows_permissions(self):
        from django.contrib.auth.models import Permission

        Message.objects.create(ip="8.8.8.8", name="SecretSender", email="a@example.com", body="private words")
        Visit.objects.create(ip="8.8.8.8", path="/", country="Germany")
        self.user.is_superuser = False
        self.user.save()
        TOTPDevice.objects.create(user=self.user, name="default", confirmed=True)
        self.login()
        page = self.client.get("/panel/")
        self.assertEqual(page.status_code, 200)
        for hidden in ("SecretSender", "private words", "Germany", "Unread messages", "Visits, ", "Share a file"):
            self.assertNotContains(page, hidden)
        self.user.user_permissions.add(Permission.objects.get(codename="view_message"))
        page = self.client.get("/panel/")
        self.assertContains(page, "SecretSender")
        self.assertNotContains(page, "Germany")
        self.user.is_superuser = True
        self.user.save()
        page = self.client.get("/panel/")
        for shown in ("SecretSender", "Germany", "Share a file", "Background worker"):
            self.assertContains(page, shown)

    def test_staff_without_message_permission_cannot_download(self):
        self.user.is_superuser = False
        self.user.save()
        TOTPDevice.objects.create(user=self.user, name="default", confirmed=True)
        self.login()
        self.assertEqual(self.client.get("/panel/").status_code, 200)
        msg = Message.objects.create(ip="8.8.8.8", name="n", email="a@example.com", body="b", file=SimpleUploadedFile("x.txt", b"hi"), verdict="clean")
        self.assertEqual(self.client.get(f"/panel/portfolio/message/{msg.pk}/file/").status_code, 403)

    def test_attachment_is_closed_to_the_public(self):
        msg = Message.objects.create(ip="8.8.8.8", name="n", email="a@example.com", body="b", file=SimpleUploadedFile("x.txt", b"hi"), verdict="clean")
        self.assertEqual(self.client.get(f"/panel/portfolio/message/{msg.pk}/file/").status_code, 302)
        self.assertEqual(self.client.get(f"/media/{msg.file.name}").status_code, 404)

    def test_email_works_as_the_login_name(self):
        for name, ok in (("O@Example.com", True), ("other@example.com", False)):
            self.client.logout()
            self.client.post("/account/login/", {"login_view-current_step": "auth", "auth-username": name, "auth-password": "a-long-test-passphrase"})
            self.assertEqual("_auth_user_id" in self.client.session, ok, name)

    def test_lockout_after_five_failures(self):
        bad = {"login_view-current_step": "auth", "auth-username": "owner", "auth-password": "wrong"}
        codes = [self.client.post("/account/login/", bad).status_code for _ in range(6)]
        self.assertEqual(codes[-1], 429)

    def test_probe_is_recorded_and_blocked_address_is_refused(self):
        self.assertEqual(self.client.get("/wp-login.php").status_code, 404)
        self.assertTrue(Visit.objects.get().probe)
        BlockedAddress.objects.create(ip="127.0.0.1")
        self.assertEqual(self.client.get("/api/content").status_code, 403)

    @override_settings(EDGE_KEY="k", ALLOWED_HOSTS=["rakib.srown.com"])
    def test_only_the_worker_can_reach_the_server(self):
        body = json.dumps({"path": "/"})
        good = {"HTTP_X_EDGE_KEY": "k", "HTTP_X_EDGE_IP": "9.9.9.9", "HTTP_X_EDGE_HOST": "rakib.srown.com"}
        send = lambda **h: self.client.post("/api/visit", body, content_type="text/plain", **h).status_code
        self.assertEqual(send(), 403)
        self.assertEqual(send(**{**good, "HTTP_X_EDGE_KEY": "wrong"}), 403)
        self.assertEqual(send(**good), 204)
        self.assertEqual(Visit.objects.get().ip, "9.9.9.9")

    def test_authenticator_shows_the_site_name(self):
        from two_factor.views import core

        from .site import name_in_authenticator

        with override_settings(DEBUG=False, SITES=["https://rakib.srown.com"]):
            name_in_authenticator()
        self.assertEqual(core.get_current_site(None).name, "rakib.srown.com")

    def test_forwarded_header_is_ignored_without_a_proxy(self):
        body = json.dumps({"path": "/", "downlink": 10})
        self.client.post("/api/visit", body, content_type="text/plain", HTTP_X_FORWARDED_FOR="1.2.3.4")
        self.assertEqual(Visit.objects.get().ip, "127.0.0.1")
