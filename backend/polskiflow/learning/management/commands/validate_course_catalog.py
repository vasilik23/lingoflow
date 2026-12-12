from pathlib import Path

from django.contrib.staticfiles import finders
from django.core.management.base import BaseCommand, CommandError

from polskiflow.course_catalog_sources import load_existing_catalog
from polskiflow.domain.unified_catalog import CatalogError, load_catalog_package


class Command(BaseCommand):
    help = "Validate a course catalog and its audio references without writing any data."

    def add_arguments(self, parser):
        source = parser.add_mutually_exclusive_group(required=True)
        source.add_argument("--course", choices=("pl", "es", "it-pilot"))
        source.add_argument("--package", type=Path)

    def handle(self, *args, **options):
        try:
            catalog = (load_existing_catalog(options["course"]) if options["course"]
                       else load_catalog_package(options["package"]))
        except CatalogError as error:
            raise CommandError(str(error)) from error
        levels = catalog.as_dict()["levels"]
        activities = [activity for level in levels for topic in level["topics"] for activity in topic["activities"]]
        for asset in sorted({asset for item in activities for asset in item.get("audio", {}).values()}):
            if not finders.find(asset):
                raise CommandError(f"{catalog.course_id}: audio asset not found: {asset}")
        self.stdout.write(self.style.SUCCESS(f"{catalog.course_id}: {len(levels)} levels, {len(activities)} activities"))
