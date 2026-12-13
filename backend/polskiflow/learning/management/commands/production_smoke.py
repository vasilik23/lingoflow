"""Run the read-only production synthetic smoke from an operator shell."""

import os
from contextlib import nullcontext

from django.core.management.base import BaseCommand, CommandError

from polskiflow.domain.synthetic_smoke import SmokeFailure, run_synthetic_smoke
from polskiflow.domain.smoke_session import fresh_smoke_session
from polskiflow.domain.web_entry_smoke import run_web_entry_smoke


class Command(BaseCommand):
    help = "Check public probes and the authenticated mobile cold-start path without writes"

    def add_arguments(self, parser):
        parser.add_argument("base_url", help="Production or Preview HTTPS origin")
        parser.add_argument(
            "--token-env",
            default="POLSKIFLOW_SMOKE_ACCESS_TOKEN",
            help="Environment variable containing a short-lived learner access token",
        )
        parser.add_argument("--fresh-session", action="store_true",
                            help="Use an ephemeral dedicated production learner session")
        parser.add_argument("--timeout", type=float, default=10)
        parser.add_argument(
            "--public-only",
            action="store_true",
            help="Check public contracts without a learner token",
        )

        parser.add_argument("--web-entry", action="store_true",
                            help="Also check public web entry for all three production courses")

    def handle(self, *args, **options):
        public_only = options["public_only"]
        fresh = options["fresh_session"]
        if options["web_entry"] and not public_only:
            raise CommandError("web-entry requires public-only")
        if fresh and public_only:
            raise CommandError("fresh-session and public-only cannot be combined")
        token = os.environ.get(options["token_env"], "") if not public_only and not fresh else ""
        if not public_only and not fresh and not token:
            raise CommandError(f"Missing access token in {options['token_env']}")
        try:
            session = fresh_smoke_session(options["base_url"]) if fresh else nullcontext(token)
            with session as access_token:
                results = run_synthetic_smoke(
                    options["base_url"], access_token, timeout=options["timeout"],
                    include_private=not public_only,
                )
                if options["web_entry"]:
                    results += run_web_entry_smoke(options["base_url"], timeout=options["timeout"])
        except SmokeFailure as error:
            raise CommandError(str(error)) from error
        for result in results:
            self.stdout.write(f"PASS {result.name} status={result.status} request_id={result.request_id}")
        self.stdout.write(self.style.SUCCESS(f"Synthetic smoke passed ({len(results)} checks)"))
