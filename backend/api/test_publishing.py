from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from allauth.account.models import EmailAddress
from rest_framework.test import APIClient

from .models import GalleryItem, Poem

User = get_user_model()


class PublishingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.member = User.objects.create_user("writer", "writer@example.test", "Full-test-pass-984")
        EmailAddress.objects.create(user=self.member, email=self.member.email, verified=True, primary=True)
        self.api = APIClient()

    def gallery(self, kind):
        response = APIClient().get("/api/gallery/", {"type": kind})
        self.assertEqual(response.status_code, 200)
        return [(item["title"], item["content"], item["author"]) for item in response.data]

    def test_django_admin_forms_publish_to_public_gallery(self):
        admin = User.objects.create_superuser("editor", "editor@example.test", "Staff-test-pass-892")
        self.client.force_login(admin)
        for model, kind in [("poem", "poem"), ("galleryitem", "publication")]:
            url = reverse(f"admin:api_{model}_add")
            self.assertEqual(self.client.get(url).status_code, 200)
            data = {"title": kind, "content": "A new line", "media_type": "text", "author": "Editor"}
            if kind == "publication":
                data.update(item_type=kind, published_date_0="2026-12-01", published_date_1="12:00:00")
            response = self.client.post(url, data)
            self.assertEqual(response.status_code, 302)
            self.assertEqual(self.gallery(kind), [(kind, "A new line", "Editor")])

    def test_member_posts_edit_and_password_confirmed_deletion(self):
        legacy = Poem.objects.create(title="Archive", author="writer", content="Kept")
        browser = APIClient(enforce_csrf_checks=True)
        credentials = {"username": self.member.email, "password": "Full-test-pass-984"}
        self.assertEqual(browser.post("/api/auth/login/", credentials).status_code, 403)
        csrf = browser.get("/api/csrf/").json()["csrfToken"]
        browser.credentials(HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(browser.post("/api/auth/login/", credentials).status_code, 200)
        browser.credentials(HTTP_X_CSRFTOKEN=browser.get("/api/csrf/").json()["csrfToken"])
        self.assertEqual(browser.get("/api/auth/user/").status_code, 200)
        data = {"title": "Member", "author": "Fake", "media_type": "text", "content": "First"}
        poem = browser.post("/api/poems/", data)
        self.assertEqual(poem.status_code, 201)
        self.assertIn(("Member", "First", "writer"), self.gallery("poem"))
        url = f"/api/poems/{poem.data['id']}/"
        self.assertEqual(browser.patch(url, {"content": "Second"}, format="json").status_code, 200)
        self.assertEqual(self.gallery("poem").count(("Member", "Second", "writer")), 1)
        self.assertEqual(browser.post("/api/gallery/", {**data, "item_type": "publication"}).status_code, 201)
        self.assertEqual(self.gallery("publication"), [("Member", "First", "writer")])
        account = "/api/auth/account/"
        self.assertEqual(browser.delete(account, {"password": "wrong"}, format="json").status_code, 400)
        self.assertTrue(User.objects.filter(pk=self.member.pk).exists())
        self.assertEqual(browser.delete(account, credentials, format="json").status_code, 204)
        self.assertFalse(User.objects.filter(pk=self.member.pk).exists())
        self.assertIn(browser.get("/api/auth/user/").status_code, (401, 403))
        self.assertEqual(self.gallery("publication"), [])
        self.assertEqual(self.gallery("poem"), [(legacy.title, "Kept", "writer")])

    def test_author_string_never_grants_access(self):
        item = Poem.objects.create(title="Staff pick", content="A line", author="writer")
        self.api.force_authenticate(self.member)
        self.assertEqual(self.api.delete(f"/api/poems/{item.pk}/").status_code, 403)
        self.assertEqual(self.api.post("/api/gallery/", {
            "item_type": "publication", "media_type": "text", "poem": item.pk,
            "title": "Not mine", "content": "A line",
        }).status_code, 403)

    def test_anonymous_and_invalid_submissions(self):
        self.assertIn(self.api.post("/api/gallery/", {}).status_code, (401, 403))
        self.api.force_authenticate(self.member)
        for url in ("/api/poems/", "/api/gallery/"):
            data = {"title": "Bad file", "media_type": "document", "item_type": "publication",
                    "media_file": SimpleUploadedFile("bad.pdf", b"not a PDF")}
            self.assertEqual(self.api.post(url, data).status_code, 400)
            self.assertEqual(self.api.post(url, {"item_type": "publication", "media_type": "text"}).status_code, 400)
        self.assertFalse(GalleryItem.objects.exists())

    def test_media_posts_reach_both_gallery_tabs(self):
        from io import BytesIO
        from tempfile import TemporaryDirectory
        from PIL import Image

        self.api.force_authenticate(self.member)
        image = BytesIO()
        Image.new("RGB", (3, 3)).save(image, "PNG")
        with TemporaryDirectory() as directory, self.settings(MEDIA_ROOT=directory):
            for url, kind, media, name, content in (
                ("/api/poems/", "poem", "image", "cover.png", image.getvalue()),
                ("/api/gallery/", "publication", "document", "work.txt", b"Printed words"),
            ):
                response = self.api.post(url, {
                    "title": name, "item_type": kind, "media_type": media,
                    "media_file": SimpleUploadedFile(name, content),
                })
                self.assertEqual(response.status_code, 201, response.data)
                row = APIClient().get("/api/gallery/", {"type": kind}).data[0]
                self.assertEqual(row["media_file"], response.data["media_file"])
                with GalleryItem.objects.get(item_type=kind).media_file.open() as uploaded:
                    self.assertEqual(uploaded.read(), content)

    def test_cookie_session_csrf_refresh_and_logout(self):
        client = APIClient(enforce_csrf_checks=True)
        token = client.get("/api/csrf/").json()["csrfToken"]
        client.credentials(HTTP_X_CSRFTOKEN=token)
        credentials = {"username": self.member.username, "password": "Full-test-pass-984"}
        self.assertEqual(client.post("/api/auth/login/", credentials).status_code, 200)
        client.credentials()
        self.assertEqual(client.post("/api/poems/", {"title": "No CSRF", "content": "Test"}).status_code, 403)
        client.credentials(HTTP_X_CSRFTOKEN=client.get("/api/csrf/").json()["csrfToken"])
        self.assertEqual(client.post("/api/auth/token/refresh/", {}, format="json").status_code, 200)
        self.assertEqual(client.get("/api/auth/user/").status_code, 200)
        self.assertEqual(client.post("/api/auth/logout/", {}, format="json").status_code, 200)
        self.assertIn(client.get("/api/auth/user/").status_code, (401, 403))
        self.assertIn(client.post("/api/auth/token/refresh/", {}, format="json").status_code, (400, 401, 403))
