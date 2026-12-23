from django.conf import settings
from django.test import TestCase
from django.urls import reverse


class SeoEndpointsAndMetaTests(TestCase):
    def test_robots_txt_allows_public_and_points_to_sitemap(self):
        response = self.client.get(reverse("robots-txt"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/plain; charset=utf-8")
        self.assertContains(response, "User-agent: *")
        self.assertContains(response, "Disallow: /api/")
        self.assertContains(response, f"Sitemap: {settings.PUBLIC_APP_ORIGIN.rstrip('/')}/sitemap.xml")

    def test_sitemap_xml_lists_public_routes_only(self):
        response = self.client.get(reverse("sitemap-xml"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/xml; charset=utf-8")
        origin = settings.PUBLIC_APP_ORIGIN.rstrip("/")
        for route in ("login", "register", "public-demo", "english-guest-demo", "spanish-guest-demo", "italian-guest-demo", "privacy", "terms", "pricing", "sources"):
            self.assertContains(response, f"<loc>{origin}{reverse(route)}</loc>")
        self.assertNotContains(response, "/account/")
        self.assertNotContains(response, "/api/")

    def test_public_pages_include_seo_meta_and_canonical_tags(self):
        origin = settings.PUBLIC_APP_ORIGIN.rstrip("/")
        for route in ("login", "public-demo", "terms", "pricing"):
            with self.subTest(route=route):
                path = reverse(route)
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, '<meta name="description" content="')
                self.assertContains(response, f'<link rel="canonical" href="{origin}{path}">')
                self.assertContains(response, '<meta property="og:title" content="LingoFlow">')
                self.assertContains(response, '<meta name="twitter:card" content="summary">')

    def test_terms_and_pricing_render_across_locales(self):
        for lang, marker in (("ru", "Vasili Kamisarau"), ("pl", "Regulamin"), ("en", "Directive 2011/83/EU")):
            with self.subTest(lang=lang):
                self.client.cookies["django_language"] = lang
                terms = self.client.get(reverse("terms"))
                pricing = self.client.get(reverse("pricing"))
                self.assertEqual(terms.status_code, 200)
                self.assertEqual(pricing.status_code, 200)
                self.assertContains(terms, marker)
                self.assertContains(pricing, "Free")
                self.assertContains(pricing, "Pro")
