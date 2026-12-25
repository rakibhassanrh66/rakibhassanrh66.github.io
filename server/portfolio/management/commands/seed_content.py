import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.dateparse import parse_date

from portfolio import models as m

FILES = [settings.BASE_DIR / "content.json", settings.BASE_DIR.parent / "src/data/content.json"]


class Command(BaseCommand):
    help = "Fills an empty database from the site's content.json. With --replace, swaps the site texts for the file's."

    def add_arguments(self, parser):
        parser.add_argument("--replace", action="store_true", help="Replaces profile, work, journey, projects, skills and awards. Keeps certificates, posts, files, documents and messages.")

    def handle(self, **options):
        self.fill(**options)
        profile = m.Profile.objects.first()
        if profile and not m.CVItem.objects.exists():
            data = json.loads((settings.BASE_DIR / "portfolio/cv/seed.json").read_text("utf8"))
            m.Profile.objects.filter(pk=profile.pk).update(**data["profile"])
            for i, row in enumerate(data["items"]):
                m.CVItem.objects.create(profile=profile, order=(i + 1) * 10, **row)
            m.Document.objects.filter(link="/Rakib_Hassan_CV.pdf").update(link="https://rakib.srown.com/Rakib_Hassan_CV.pdf")
            m.Document.objects.filter(link="/Rakib_Hassan_Resume.pdf").update(link="https://rakib.srown.com/Rakib_Hassan_Resume.pdf")
            self.stdout.write("CV entries added.")

    @transaction.atomic
    def fill(self, replace, **options):
        keep = ()
        data = json.loads(next(p for p in FILES if p.exists()).read_text("utf8"))
        if replace:
            keep = ("certificates", "posts", "documents")
            m.Profile.objects.update(**{k: v for k, v in data["profile"].items() if k != "details"})  # the CV hangs on this row, so it stays
            for model in (m.SocialLink, m.Focus, m.Stop, m.Project, m.SkillGroup, m.Award):
                model.objects.all().delete()
        elif m.Profile.objects.exists():
            self.stdout.write("Content already exists. Nothing changed.")
            return
        if not m.Profile.objects.exists():
            m.Profile.objects.create(**{k: v for k, v in data["profile"].items() if k != "details"})
        lists = {"social": m.SocialLink, "focus": m.Focus, "journey": m.Stop, "projects": m.Project, "skills": m.SkillGroup, "certificates": m.Certificate, "awards": m.Award, "posts": m.Post}
        for key, model in lists.items():
            if key in keep:
                continue
            for i, row in enumerate(data[key]):
                row = {k: v for k, v in row.items() if k != "id"}
                if key == "posts":
                    row["date"] = parse_date(row["date"])
                model.objects.create(order=(i + 1) * 10, **row)
        for i, d in enumerate([] if "documents" in keep else data["documents"]):
            m.Document.objects.create(order=(i + 1) * 10, label=d["label"], link=d["url"])
        self.stdout.write("Content added.")
