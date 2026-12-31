#!/usr/bin/env python3
"""Zero-dependency static site builder. Reads data/site.json, writes dist/.
Run: python3 build.py   (Cloudflare Pages: build command `python3 build.py`, output dir `dist`)."""
import json, html, shutil, pathlib, re, os

ROOT = pathlib.Path(__file__).parent
D = json.loads((ROOT / "data" / "site.json").read_text())
OUT = ROOT / "dist"
S = D["sources"]
M = D["meta"]
e = html.escape


NAV_LEFT = [
    ("matches.html", "Matches"),
    ("knockouts.html", "Knockouts"),
    ("cities.html", "Host Cities"),
]
NAV_RIGHT = [
    ("budget.html", "Budget"),
    ("tickets.html", "Tickets"),
    ("getting-there.html", "Getting There"),
    ("entry.html", "Entry & ETA"),
    ("faq.html", "FAQ"),
]
GUIDES = [
    ("sydney.html", "Sydney guide"),
    ("weather-packing.html", "Weather & packing"),
    ("phones-esim.html", "Phones & eSIMs"),
    ("travel-insurance.html", "Travel insurance"),
    ("watch.html", "Watch at home"),
    ("australia-eta-for-canadian-and-us-passport-holders.html", "ETA article"),
    ("fan-trip-budget-for-australia-2027.html", "Budget article"),
    ("flights-to-australia-from-toronto-vancouver-and-us-hubs.html", "Flights article"),
    ("weather-and-packing-for-australia-in-october-and-november.html", "Packing article"),
]
SITE_URL = os.environ.get("SITE_URL", M.get("site_url_default", "https://unclesamrugby.com")).rstrip("/")
PAGES = []
HOME_JSONLD = {
    "@context": "https://schema.org",
    "@graph": [
        {
            "@type": "Organization",
            "@id": "https://unclesamrugby.com/#organization",
            "name": "Uncle Sam Rugby",
            "url": "https://unclesamrugby.com/",
            "email": "hello@unclesamrugby.com",
            "description": "Independent fan trip-planning guide and weekly newsletter for USA and Canadian rugby supporters travelling to Australia for the 2027 men's international rugby tournament.",
        },
        {
            "@type": "WebSite",
            "@id": "https://unclesamrugby.com/#website",
            "url": "https://unclesamrugby.com/",
            "name": "Uncle Sam Rugby",
            "description": "2027 Australia fan trip-planning guide for USA and Canadian rugby supporters.",
            "publisher": {
                "@id": "https://unclesamrugby.com/#organization"
            },
        },
    ],
}
ROBOTS_TXT = """# OpenAEO-compliant robots.txt: explicitly allows AI search, browsing, and grounding crawlers
User-agent: *
Allow: /

User-agent: OAI-SearchBot
Allow: /

User-agent: ChatGPT-User
Allow: /

User-agent: GPTBot
Allow: /

User-agent: Claude-SearchBot
Allow: /

User-agent: Claude-User
Allow: /

User-agent: ClaudeBot
Allow: /

User-agent: PerplexityBot
Allow: /

User-agent: Perplexity-User
Allow: /

User-agent: Googlebot
Allow: /

User-agent: Google-Extended
Allow: /

User-agent: Bingbot
Allow: /

User-agent: Applebot-Extended
Allow: /

Sitemap: {sitemap}
"""

JUICE_FONTS = """<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Arimo:wght@400;700&family=Lora:ital,wght@0,500;0,600;0,700;1,400;1,600&display=swap" rel="stylesheet">"""

JUICE_INIT_SCRIPT = """<script>
  if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    document.documentElement.classList.add('js-ready');
  }
</script>"""

JUICE_BODY_SCRIPT = """<script>
  (function () {
    try {
      var reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      if (reduced) return;

      var revealEls = document.querySelectorAll('[data-reveal]');
      if ('IntersectionObserver' in window) {
        var io = new IntersectionObserver(function (entries) {
          entries.forEach(function (entry) {
            if (entry.isIntersecting) {
              entry.target.classList.add('is-visible');
              io.unobserve(entry.target);
            }
          });
        }, { threshold: 0.12, rootMargin: '0px 0px -24px 0px' });
        revealEls.forEach(function (el) { io.observe(el); });
      } else {
        revealEls.forEach(function (el) { el.classList.add('is-visible'); });
      }

      var heroPhoto = document.querySelector('.hero-photo');
      var heroWrap = document.querySelector('.hero-photo-wrap');
      var newsBg = document.querySelector('.newsletter-bg');
      var newsBand = document.querySelector('.newsletter-band');

      if (heroPhoto) {
        requestAnimationFrame(function () {
          heroPhoto.classList.remove('pre-enter');
        });
      }

      var ticking = false;
      function updateParallax() {
        ticking = false;
        var vh = window.innerHeight || 800;
        if (heroWrap && heroPhoto) {
          var rect = heroWrap.getBoundingClientRect();
          if (rect.bottom > 0 && rect.top < vh) {
            var progress = (vh - rect.top) / (vh + rect.height);
            var offset = (progress - 0.5) * 60;
            heroPhoto.style.transform = 'translate3d(0, ' + offset.toFixed(2) + 'px, 0)';
          }
        }
        if (newsBand && newsBg) {
          var nRect = newsBand.getBoundingClientRect();
          if (nRect.bottom > 0 && nRect.top < vh) {
            var nProgress = (vh - nRect.top) / (vh + nRect.height);
            var nOffset = (nProgress - 0.5) * 40;
            newsBg.style.transform = 'translate3d(0, ' + nOffset.toFixed(2) + 'px, 0)';
          }
        }
      }

      window.addEventListener('scroll', function () {
        if (!ticking) {
          ticking = true;
          requestAnimationFrame(updateParallax);
        }
      }, { passive: true });
    } catch (err) {
      document.documentElement.classList.remove('js-ready');
    }
  })();
</script>"""

JUICE_NEWSLETTER_BAND = "<!-- Newsletter Band -->\n    <section id=\"newsletter\" class=\"newsletter-band\" aria-label=\"Weekly newsletter signup\">\n      <img\n        class=\"newsletter-bg\"\n        data-img=\"1\"\n        src=\"https://images.tryjuice.ai/assets/gen_xlQ5umpbeQ61l6yjnh6wE4Fh/1.jpg\"\n        alt=\"Packed Sydney stadium under a sweeping roof in warm evening match light, with a green pitch and crowds in the stands.\"\n        width=\"1440\"\n        height=\"620\"\n      >\n      <div class=\"newsletter-scrim\" aria-hidden=\"true\"></div>\n      <div class=\"newsletter-inner\">\n        <p class=\"newsletter-statement\">Get the latest match updates, ticket releases and trip planning tips delivered straight to your inbox.</p>\n        <form class=\"newsletter-form\" action=\"https://app.kit.com/forms/10258688/subscriptions\" method=\"post\">\n          <div class=\"email-field-wrap\">\n            <label for=\"newsletterEmail\" class=\"sr-only\" style=\"position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0);\">Email address</label>\n            <input\n              type=\"email\"\n              id=\"newsletterEmail\"\n              name=\"email_address\"\n              class=\"email-input\"\n              placeholder=\"Enter your email\"\n              autocomplete=\"email\"\n              required\n            >\n          </div>\n          <button type=\"submit\" class=\"subscribe-btn\">\n            <span>Subscribe</span>\n            <svg class=\"icon-arrow-r\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.75\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\">\n              <line x1=\"5\" y1=\"12\" x2=\"19\" y2=\"12\"></line>\n              <polyline points=\"12 5 19 12 12 19\"></polyline>\n            </svg>\n          </button>\n        </form>\n        <p class=\"newsletter-fine\">Weekly newsletter for USA and Canadian supporters. Unsubscribe anytime.</p>\n      </div>\n    </section>"

JUICE_HOME_MAIN = "<main>\n    <!-- Hero -->\n    <section class=\"hero\">\n      <div class=\"container\">\n        <div class=\"hero-headline-mask\">\n          <h1 class=\"hero-headline\">Rugby is coming to Australia.</h1>\n        </div>\n        <p class=\"hero-lede\">An independent fan trip-planning guide for USA and Canadian supporters heading south for the 2027 Men&rsquo;s International Rugby Tournament.</p>\n      </div>\n      <div class=\"hero-photo-wrap\">\n        <img\n          class=\"hero-photo pre-enter\"\n          src=\"https://images.tryjuice.ai/assets/gen_EXOPKx384x_28HgvTvJV8PGR/0.jpg\"\n          alt=\"Wide editorial landscape photograph of Sydney Harbour on a bright, crisp sunny day with a clear blue sky, sparkling harbour water, the Sydney Harbour Bridge and the Sydney Opera House in sharp natural coastal daylight.\"\n          width=\"1440\"\n          height=\"740\"\n        >\n      </div>\n    </section>\n\n    <!-- Chapter 01: The Event -->\n    <section id=\"matches\" class=\"chapter chapter-event\">\n      <div class=\"chapter-rule-wrap\">\n        <div class=\"chapter-rule\" data-reveal></div>\n      </div>\n      <div class=\"container\">\n        <div class=\"chapter-row\" data-reveal>\n          <span class=\"chapter-num\">01</span>\n          <h2 class=\"chapter-title\">The Event</h2>\n        </div>\n\n        <div class=\"chapter-body-offset\">\n          <p class=\"section-heading\">1 October to 13 November 2027.<br>Seven cities, eight stadiums, 24 teams, 52 matches.</p>\n          <p class=\"chapter-intro\">Pool play takes USA and Canadian supporters across Australia, from Melbourne and Perth to Brisbane, Adelaide and Townsville. The USA opens against France at Docklands Stadium, while Canada starts in Brisbane against Argentina.</p>\n        </div>\n\n        <!-- USA (Pool E) -->\n        <div class=\"match-block\">\n          <div class=\"block-label\">USA (Pool E)</div>\n          <div class=\"match-calendar\">\n            <div class=\"match-col\">\n              <article class=\"match-row\">\n                <div class=\"match-date\"><span>Sat</span><span>02 Oct</span></div>\n                <div class=\"match-main\">\n                  <h3 class=\"match-city\">Melbourne</h3>\n                  <p class=\"match-fixture\">France v USA</p>\n                  <p class=\"match-venue\"><span>Docklands Stadium</span><span>Melbourne, Australia</span></p>\n                </div>\n                <div class=\"match-time\">17:45<span class=\"match-tz\">AEST</span></div>\n              </article>\n\n              <article class=\"match-row\">\n                <div class=\"match-date\"><span>Sat</span><span>09 Oct</span></div>\n                <div class=\"match-main\">\n                  <h3 class=\"match-city\">Perth</h3>\n                  <p class=\"match-fixture\">USA v Samoa</p>\n                  <p class=\"match-venue\"><span>Perth Stadium</span><span>Perth, Australia</span></p>\n                </div>\n                <div class=\"match-time\">12:15<span class=\"match-tz\">AWST</span></div>\n              </article>\n            </div>\n\n            <div class=\"match-col\">\n              <article class=\"match-row\">\n                <div class=\"match-date\"><span>Fri</span><span>15 Oct</span></div>\n                <div class=\"match-main\">\n                  <h3 class=\"match-city\">Adelaide</h3>\n                  <p class=\"match-fixture\">Japan v USA</p>\n                  <p class=\"match-venue\"><span>Adelaide Oval</span><span>Adelaide, Australia</span></p>\n                </div>\n                <div class=\"match-time\">20:00<span class=\"match-tz\">ACDT</span></div>\n              </article>\n            </div>\n          </div>\n        </div>\n\n        <!-- Canada (Pool C) -->\n        <div class=\"match-block\">\n          <div class=\"block-label\">Canada (Pool C)</div>\n          <div class=\"match-calendar\">\n            <div class=\"match-col\">\n              <article class=\"match-row\">\n                <div class=\"match-date\"><span>Mon</span><span>04 Oct</span></div>\n                <div class=\"match-main\">\n                  <h3 class=\"match-city\">Brisbane</h3>\n                  <p class=\"match-fixture\">Argentina v Canada</p>\n                  <p class=\"match-venue\"><span>Brisbane Stadium</span><span>Brisbane, Australia</span></p>\n                </div>\n                <div class=\"match-time\">18:45<span class=\"match-tz\">AEST</span></div>\n              </article>\n\n              <article class=\"match-row\">\n                <div class=\"match-date\"><span>Sun</span><span>10 Oct</span></div>\n                <div class=\"match-main\">\n                  <h3 class=\"match-city\">Adelaide</h3>\n                  <p class=\"match-fixture\">Fiji v Canada</p>\n                  <p class=\"match-venue\"><span>Adelaide Oval</span><span>Adelaide, Australia</span></p>\n                </div>\n                <div class=\"match-time\">12:15<span class=\"match-tz\">ACDT</span></div>\n              </article>\n            </div>\n\n            <div class=\"match-col\">\n              <article class=\"match-row\">\n                <div class=\"match-date\"><span>Sat</span><span>16 Oct</span></div>\n                <div class=\"match-main\">\n                  <h3 class=\"match-city\">Townsville</h3>\n                  <p class=\"match-fixture\">Spain v Canada</p>\n                  <p class=\"match-venue\"><span>North Queensland Stadium</span><span>Townsville, Australia</span></p>\n                </div>\n                <div class=\"match-time\">20:15<span class=\"match-tz\">AEST</span></div>\n              </article>\n            </div>\n          </div>\n        </div>\n      </div>\n    </section>\n\n    <!-- Chapter 02: What it costs -->\n    <section id=\"budget\" class=\"chapter\">\n      <div class=\"chapter-rule-wrap\">\n        <div class=\"chapter-rule\" data-reveal></div>\n      </div>\n      <div class=\"container\">\n        <div class=\"chapter-row\" data-reveal>\n          <span class=\"chapter-num\">02</span>\n          <h2 class=\"chapter-title\">What it costs</h2>\n        </div>\n\n        <div class=\"chapter-body-offset\">\n          <p class=\"section-heading\">Here&rsquo;s what the trip<br>could cost.</p>\n          <p class=\"chapter-intro\">Verified baseline costs for travelling to Australia in October 2027, using official ticket channels only.</p>\n        </div>\n\n        <div class=\"cost-block\">\n          <div class=\"block-label\">Verified baselines</div>\n          <div class=\"cost-grid\">\n            <div class=\"cost-cell row-1\" data-reveal>\n              <div class=\"cost-figure\">AUD $1,573+</div>\n              <p class=\"cost-note\">Official 3-night ticket + hotel fan packages via Southern World, per person (twin share).</p>\n            </div>\n            <div class=\"cost-cell row-1\" data-reveal>\n              <div class=\"cost-figure\">AUD $40+</div>\n              <p class=\"cost-note\">Adult match tickets per game (child tickets from AUD $20), no booking fees, official channels only.</p>\n            </div>\n            <div class=\"cost-cell row-1\" data-reveal>\n              <div class=\"cost-figure\">AUD $20</div>\n              <p class=\"cost-note\">Australian ETA visa (subclass 601) via the official Australian ETA app.</p>\n            </div>\n\n            <div class=\"cost-cell row-2\" data-reveal>\n              <div class=\"cost-figure\">TBD</div>\n              <p class=\"cost-note\">October 2027 airfares are TBD until airline schedules open.</p>\n            </div>\n            <div class=\"cost-cell row-2\" data-reveal>\n              <div class=\"cost-figure\">TBD</div>\n              <p class=\"cost-note\">Standalone hotel rates for October 2027 are TBD until schedules open.</p>\n            </div>\n            <div class=\"cost-cell row-2\" data-reveal>\n              <div class=\"cost-figure\">TBD</div>\n              <p class=\"cost-note\">Domestic flights between host cities vary by route and booking timing.</p>\n            </div>\n          </div>\n        </div>\n      </div>\n    </section>\n\n    <!-- Chapter 03: Plan your trip -->\n    <section id=\"plan\" class=\"chapter\">\n      <div class=\"chapter-rule-wrap\">\n        <div class=\"chapter-rule\" data-reveal></div>\n      </div>\n      <div class=\"container\">\n        <div class=\"chapter-row\" data-reveal>\n          <span class=\"chapter-num\">03</span>\n          <h2 class=\"chapter-title\">Plan your trip</h2>\n        </div>\n\n        <p class=\"plan-statement\">Everything you need to plan your trip to Australia for rugby in 2027: tickets, visas, flights, hotels, tours and coastal stopovers.</p>\n\n        <div class=\"plan-grid\">\n          <div class=\"plan-col\">\n            <article id=\"tickets\" class=\"plan-card\" data-reveal style=\"--card-delay: 0ms;\">\n              <div class=\"card-body\">\n                <h3 class=\"card-title\">Tickets & Hospitality</h3>\n                <p class=\"card-copy\">Browse official match tickets, group travel and hospitality experiences through authorised ticketing channels only, with no resale.</p>\n              </div>\n              <a class=\"card-link\" href=\"tickets.html\">\n                <span>Explore ticketing options</span>\n                <svg class=\"icon-arrow-ne\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.75\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\">\n                  <line x1=\"7\" y1=\"17\" x2=\"17\" y2=\"7\"></line>\n                  <polyline points=\"7 7 17 7 17 17\"></polyline>\n                </svg>\n              </a>\n            </article>\n\n            <article class=\"plan-card\" data-reveal style=\"--card-delay: 160ms;\">\n              <div class=\"card-body\">\n                <h3 class=\"card-title\">Tours & Experiences</h3>\n                <p class=\"card-copy\">Discover guided tours, coastal day trips and local activities across Australia&rsquo;s rugby host cities with GetYourGuide Australia tours.</p>\n              </div>\n              <a class=\"card-link\" href=\"https://www.getyourguide.com/australia-l169011/?partner_id=UDJQAYD&amp;cmp=unclesamrugby\" target=\"_blank\" rel=\"noopener noreferrer sponsored\">\n                <span>Browse GetYourGuide Australia tours</span>\n                <svg class=\"icon-arrow-ne\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.75\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\">\n                  <line x1=\"7\" y1=\"17\" x2=\"17\" y2=\"7\"></line>\n                  <polyline points=\"7 7 17 7 17 17\"></polyline>\n                </svg>\n              </a>\n            </article>\n\n            <article class=\"plan-card\" data-reveal style=\"--card-delay: 320ms;\">\n              <div class=\"card-body\">\n                <h3 class=\"card-title\">Hotels & Accommodation</h3>\n                <p class=\"card-copy\">Compare host-city hotels and accommodation on Booking.com, from budget-friendly stays to match-day options across Australia.</p>\n              </div>\n              <a class=\"card-link\" href=\"https://www.booking.com/country/au.html\" target=\"_blank\" rel=\"noopener noreferrer sponsored\">\n                <span>Find Booking.com host-city hotels</span>\n                <svg class=\"icon-arrow-ne\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.75\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\">\n                  <line x1=\"7\" y1=\"17\" x2=\"17\" y2=\"7\"></line>\n                  <polyline points=\"7 7 17 7 17 17\"></polyline>\n                </svg>\n              </a>\n            </article>\n          </div>\n\n          <div class=\"plan-col\">\n            <article class=\"plan-card\" data-reveal style=\"--card-delay: 80ms;\">\n              <div class=\"card-body\">\n                <h3 class=\"card-title\">Flights & Travel</h3>\n                <p class=\"card-copy\">Search flights to Australia and between host cities on Google Flights to build your multi-city rugby itinerary once schedules open.</p>\n              </div>\n              <a class=\"card-link\" href=\"https://www.google.com/travel/flights/region/flights-to-australia.html\" target=\"_blank\" rel=\"noopener noreferrer\">\n                <span>Search Google Flights</span>\n                <svg class=\"icon-arrow-ne\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.75\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\">\n                  <line x1=\"7\" y1=\"17\" x2=\"17\" y2=\"7\"></line>\n                  <polyline points=\"7 7 17 7 17 17\"></polyline>\n                </svg>\n              </a>\n            </article>\n\n            <article id=\"entry-eta\" class=\"plan-card\" data-reveal style=\"--card-delay: 240ms;\">\n              <div class=\"card-body\">\n                <h3 class=\"card-title\">Visa & Entry</h3>\n                <p class=\"card-copy\">Learn about the Australian ETA visa (subclass 601), passport requirements and step-by-step entry guidance for USA and Canadian fans.</p>\n              </div>\n              <a class=\"card-link\" href=\"entry.html\">\n                <span>Check visa requirements</span>\n                <svg class=\"icon-arrow-ne\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.75\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\">\n                  <line x1=\"7\" y1=\"17\" x2=\"17\" y2=\"7\"></line>\n                  <polyline points=\"7 7 17 7 17 17\"></polyline>\n                </svg>\n              </a>\n            </article>\n\n            <article id=\"getting-there\" class=\"plan-card\" data-reveal style=\"--card-delay: 400ms;\">\n              <div class=\"card-body\">\n                <h3 class=\"card-title\">Getting There</h3>\n                <p class=\"card-copy\">Compare host cities, stadium locations and travel routes to plan where to attend your pool matches across Australia.</p>\n              </div>\n              <a class=\"card-link\" href=\"cities.html\">\n                <span>Explore host cities</span>\n                <svg class=\"icon-arrow-ne\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.75\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\">\n                  <line x1=\"7\" y1=\"17\" x2=\"17\" y2=\"7\"></line>\n                  <polyline points=\"7 7 17 7 17 17\"></polyline>\n                </svg>\n              </a>\n            </article>\n          </div>\n        </div>\n\n        <p class=\"plan-disclosure\">Disclosure: GetYourGuide links above are affiliate links. If you book through them, Uncle Sam Rugby may earn a small commission at no extra cost to you. Booking.com links are plain links without affiliate tracking. Match tickets should always be purchased through official channels only.</p>\n      </div>\n    </section>\n\n    <!-- Newsletter Band -->\n    <section id=\"newsletter\" class=\"newsletter-band\" aria-label=\"Weekly newsletter signup\">\n      <img\n        class=\"newsletter-bg\"\n        data-img=\"1\"\n        src=\"https://images.tryjuice.ai/assets/gen_xlQ5umpbeQ61l6yjnh6wE4Fh/1.jpg\"\n        alt=\"Packed Sydney stadium under a sweeping roof in warm evening match light, with a green pitch and crowds in the stands.\"\n        width=\"1440\"\n        height=\"620\"\n      >\n      <div class=\"newsletter-scrim\" aria-hidden=\"true\"></div>\n      <div class=\"newsletter-inner\">\n        <p class=\"newsletter-statement\">Get the latest match updates, ticket releases and trip planning tips delivered straight to your inbox.</p>\n        <form class=\"newsletter-form\" action=\"https://app.kit.com/forms/10258688/subscriptions\" method=\"post\">\n          <div class=\"email-field-wrap\">\n            <label for=\"newsletterEmail\" class=\"sr-only\" style=\"position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0);\">Email address</label>\n            <input\n              type=\"email\"\n              id=\"newsletterEmail\"\n              name=\"email_address\"\n              class=\"email-input\"\n              placeholder=\"Enter your email\"\n              autocomplete=\"email\"\n              required\n            >\n          </div>\n          <button type=\"submit\" class=\"subscribe-btn\">\n            <span>Subscribe</span>\n            <svg class=\"icon-arrow-r\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.75\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\">\n              <line x1=\"5\" y1=\"12\" x2=\"19\" y2=\"12\"></line>\n              <polyline points=\"12 5 19 12 12 19\"></polyline>\n            </svg>\n          </button>\n        </form>\n        <p class=\"newsletter-fine\">Weekly newsletter for USA and Canadian supporters. Unsubscribe anytime.</p>\n      </div>\n    </section>\n  </main>"

class Cites:
    """Collects sources used on a page and returns numbered superscript links."""
    def __init__(self): self.order = []
    def __call__(self, ids):
        out = []
        for i in ids:
            if i not in self.order: self.order.append(i)
            n = self.order.index(i) + 1
            out.append(f'<a href="#src-{n}" title="{e(S[i]["title"])}">[{n}]</a>')
        return f'<sup class="cite">{"".join(out)}</sup>' if out else ' <span class="tbd">TBD</span>'
    def block(self):
        if not self.order: return ""
        items = "".join(f'<li id="src-{n}"><a href="{e(S[i]["url"])}" rel="noopener" target="_blank">{e(S[i]["title"])}</a></li>'
                        for n, i in enumerate(self.order, 1))
        return f'<section class="sources"><h2>Sources</h2><p>Checked {e(M["last_verified"])}. Anything we couldn\'t verify is marked <span class="tbd">TBD</span>.</p><ol>{items}</ol></section>'

def tbd(text):
    return re.sub(r"\bTBD\b", '<span class="tbd">TBD</span>', e(text))

SIGNUP = ""

def render_nav(fname):
    left = "".join(f'<li><a class="nav-link" href="{h}"{" aria-current=\"page\"" if h == fname else ""}>{e(t)}</a></li>' for h, t in NAV_LEFT)
    right = "".join(f'<li><a class="nav-link" href="{h}"{" aria-current=\"page\"" if h == fname else ""}>{e(t)}</a></li>' for h, t in NAV_RIGHT)
    return f"""<header>
  <nav class="site-nav" aria-label="Primary navigation">
    <div class="nav-groups">
      <ul class="nav-group">{left}</ul>
      <ul class="nav-group">{right}</ul>
    </div>
    <a class="wordmark" href="index.html">Uncle Sam Rugby</a>
  </nav>
</header>"""

def render_footer(is_home=False):
    guides_row = ""
    if not is_home:
        glinks = "".join(f'<a href="{h}">{e(t)}</a>' for h, t in GUIDES)
        guides_row = f'<div class="footer-guides"><span>More guides:</span>{glinks}</div>'
    return f"""<footer class="site-footer">
  <div class="footer-inner">
    <address class="footer-address">
      <div>Uncle Sam Rugby, Independent fan guide</div>
      <div>Contact: <a href="mailto:hello@unclesamrugby.com">hello@unclesamrugby.com</a></div>
    </address>
    <div class="footer-bottom">
      <p class="footer-copy">&copy; 2026 Uncle Sam Rugby. Uncle Sam Rugby is an independent fan guide not affiliated with tournament organisers, World Rugby, Rugby Australia, USA Rugby or Rugby Canada. All trademarks belong to their respective owners.</p>
      <div class="footer-links">
        <a href="about.html">About</a>
        <a href="privacy.html">Privacy</a>
        <a href="affiliate-disclosure.html">Affiliate Disclosure</a>
      </div>
    </div>
    {guides_row}
  </div>
</footer>"""

PB_FLYWHEEL = '\n<!-- PB-FLYWHEEL START -->\n<section class="pb-flywheel pb-flywheel-travel" id="pb-flywheel" aria-label="European and International Travel Toolkit">\n<style>\n.pb-flywheel{--pf-bg:#f2ede0;--pf-card:#f9f6ee;--pf-border:#cfc8b8;--pf-ink:#161f1b;--pf-body:#4f544d;--pf-accent:#1e4d3e;--pf-radius:8px;background:var(--pf-bg);color:var(--pf-body);padding:56px 20px;border-top:1px solid var(--pf-border);font:inherit;text-align:left}\n.pb-flywheel *{box-sizing:border-box}\n.pb-flywheel-inner{max-width:1120px;margin:0 auto}\n.pb-flywheel-kicker{margin:0 0 8px;font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--pf-accent);font-weight:600}\n.pb-flywheel-title{margin:0 0 10px;font-size:clamp(22px,3vw,30px);line-height:1.2;color:var(--pf-ink);font-weight:600}\n.pb-flywheel-lede{margin:0 0 26px;font-size:15px;line-height:1.55;max-width:680px;color:var(--pf-body)}\n.pb-flywheel-grid{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px}\n.pb-flywheel-card{display:flex;flex-direction:column;gap:6px;height:100%;padding:18px 18px 16px;background:var(--pf-card);border:1px solid var(--pf-border);border-radius:var(--pf-radius);color:var(--pf-body);text-decoration:none;transition:border-color .15s ease,transform .15s ease}\n.pb-flywheel-card:hover,.pb-flywheel-card:focus-visible{border-color:var(--pf-accent);transform:translateY(-2px)}\n.pb-flywheel-card strong{font-size:16px;line-height:1.3;color:var(--pf-ink);font-weight:600}\n.pb-flywheel-card span{font-size:14px;line-height:1.5}\n.pb-flywheel-card em{margin-top:auto;padding-top:8px;font-style:normal;font-size:13px;font-weight:600;color:var(--pf-accent)}\n.pb-flywheel-card.pb-flywheel-dfy{border-color:var(--pf-accent)}\n</style>\n<div class="pb-flywheel-inner">\n<p class="pb-flywheel-kicker">Travel planning</p>\n<h2 class="pb-flywheel-title">European &amp; International Travel Toolkit</h2>\n<p class="pb-flywheel-lede">Independent planning tools that pair well with this guide: stay limits, money and connectivity costs, driving rules and trip planning.</p>\n<ul class="pb-flywheel-grid">\n<li><a class="pb-flywheel-card" href="https://clearswitch-calc.pages.dev/?utm_source=unclesamrugby&amp;utm_medium=crosspromo&amp;utm_campaign=pb_ring"><strong>ClearSwitch</strong><span>FX and eSIM travel cost calculator: cut card fees and roaming costs.</span><em>Open ClearSwitch &rarr;</em></a></li>\n<li><a class="pb-flywheel-card" href="https://schengen-rules-calc.pages.dev/?utm_source=unclesamrugby&amp;utm_medium=crosspromo&amp;utm_campaign=pb_ring"><strong>SchengenCalc</strong><span>90/180-day EU stay calculator: check how many Schengen days you have left.</span><em>Open SchengenCalc &rarr;</em></a></li>\n<li><a class="pb-flywheel-card" href="https://lezguide.com/en/?utm_source=unclesamrugby&amp;utm_medium=crosspromo&amp;utm_campaign=pb_ring"><strong>LEZguide</strong><span>European low-emission driving zones and car hire rules, city by city.</span><em>Open LEZguide &rarr;</em></a></li>\n<li><a class="pb-flywheel-card" href="https://blueg8.github.io/base-and-away/?utm_source=unclesamrugby&amp;utm_medium=crosspromo&amp;utm_campaign=pb_ring"><strong>Base &amp; Away</strong><span>Local guides to the best things to do in Mallorca and Dubai, plus rugby away weekends.</span><em>Open Base &amp; Away &rarr;</em></a></li>\n</ul>\n</div>\n</section>\n<!-- PB-FLYWHEEL END -->\n'

PB_CLICK_BEACON = '<!-- PB-CLICK-BEACON START -->\n<script>\n(function(){var S="unclesamrugby",E="https://pepeburton-leads.gcgrok.workers.dev/api/e";\nvar M={"clearstackkits.pages.dev":"clearstackkits","signalaudit.pages.dev":"signalaudit","registrybrief.pages.dev":"registrybrief","eustackindex.pages.dev":"eustackindex","regpulse-7g6.pages.dev":"regpulse","gridline-ops.pages.dev":"gridlineops","gridline-vat-validator.pages.dev":"vatvalidator","gridline-castbrief.pages.dev":"castbrief","guardrailjobs.pages.dev":"guardrailjobs","grantledger-diz.pages.dev":"grantledger","bidbeacon-dsw.pages.dev":"bidbeacon","rivallens.pages.dev":"rivallens","storesentry-crt.pages.dev":"storesentry","lezguide.com":"lezguide","schengen-rules-calc.pages.dev":"schengencalc","clearswitch-calc.pages.dev":"clearswitch","unclesamrugby.com":"unclesamrugby","blueg8.github.io":"base_and_away"};\nvar A=/(^|\\.)(getyourguide\\.[a-z.]+|awin1\\.com|booking\\.com|discovercars\\.com|wise\\.com|safetywing\\.com|airalo\\.com)$/;\ndocument.addEventListener("click",function(e){try{var t=e.target,a=t.closest&&t.closest("a[href]"),y,g;\nif(!a){var b=t.closest&&t.closest(".js-open-checkout");if(!b)return;y="checkout";g=(b.getAttribute("data-pack-id")||"checkout").toLowerCase().replace(/[^a-z0-9._-]/g,"-").slice(0,40);}\nelse{var u=new URL(a.href,location.href),h=u.hostname.toLowerCase().replace(/^www\\./,"");\nif(h==="buy.stripe.com"||/(^|\\.)gumroad\\.com$/.test(h)){y="checkout";g=h==="buy.stripe.com"?"stripe":"gumroad";}\nelse if(A.test(h)){y="affiliate";g=h.slice(0,40);}\nelse if(u.searchParams.get("utm_medium")==="crosspromo"&&M[h]){y="crosspromo";g=M[h];}else return;}\nvar p={site:S,type:y,target:g},s=(new URLSearchParams(location.search).get("utm_source")||"").toLowerCase();\nif(/^[a-z0-9._-]{1,40}$/.test(s))p.utm_source=s;\nif(navigator.sendBeacon)navigator.sendBeacon(E,new Blob([JSON.stringify(p)],{type:"text/plain"}));}catch(x){}},true);})();\n</script>\n<!-- PB-CLICK-BEACON END -->\n'

def page(fname, title, body, cites, desc="", jsonld=None, sitemap=True, is_home=False):
    if sitemap: PAGES.append(fname)
    url = SITE_URL + "/" + ("" if fname == "index.html" else fname)
    ld_json = json.dumps(jsonld).replace("</", "<\\/") if jsonld else ""
    ld = f'<script type="application/ld+json">{ld_json}</script>' if jsonld else ""
    page_title = "Uncle Sam Rugby | 2027 Australia Fan Trip-Planning Guide" if is_home else f"{e(title)} | {e(M['brand'])}"
    if is_home:
        main_html = body
        sources_html = ""
        newsletter_html = ""
    else:
        main_html = body.replace("<main>", '<main class="inner-main">', 1)
        cblock = cites.block() if cites else ""
        sources_html = f'<div class="wrap sources-wrap">{cblock}</div>' if cblock else ""
        newsletter_html = JUICE_NEWSLETTER_BAND
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="google-site-verification" content="prv_a7R5LxruG2TsKqtdJ1j1msWFTZrHtQZ8N5GbobI" />
  <title>{page_title}</title>
  <meta name="description" content="{e(desc or M["tagline"])}">
  <link rel="canonical" href="{e(url)}">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="{e(M["brand"])}">
  <meta property="og:title" content="{page_title}">
  <meta property="og:description" content="{e(desc or M["tagline"])}">
  <meta property="og:url" content="{e(url)}">
  <meta property="og:image" content="{e(SITE_URL)}/og.png">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="icon" href="favicon.svg" type="image/svg+xml">
  {JUICE_FONTS}
  <link rel="stylesheet" href="style.css">
  {ld}
</head>
<body>
  {JUICE_INIT_SCRIPT}
  {render_nav(fname)}
  {main_html}
  {PB_FLYWHEEL if is_home else ""}
  {sources_html}
  {newsletter_html}
  {render_footer(is_home=is_home)}
  {JUICE_BODY_SCRIPT}
{PB_CLICK_BEACON}</body>
</html>
"""
    (OUT / fname).write_text(doc)

def match_rows(c, team=None):
    rows = ""
    for m in D["matches"]:
        if team and m["team"] != team: continue
        city = next(x for x in D["cities"] if x["id"] == m["city"])
        note = f'<div class="note">⚠ {e(m["note"])}</div>' if m["note"] else ""
        rows += (f'<tr><td><strong>{e(m["fixture"])}</strong><br><span class="note">Pool {e(m["pool"])}</span></td>'
                 f'<td>{e(m["day_local"])}</td><td>{e(m["kickoff_local"])} {e(m["tz_local"])}</td>'
                 f'<td>{e(m["et"])}<br>{e(m["pt"])}{note}</td>'
                 f'<td>{e(m["venue"])}<br><a href="cities.html#{city["id"]}">{e(city["name"])}</a></td><td>{c(m["sources"])}</td></tr>')
    return rows

def build():
    if OUT.exists(): shutil.rmtree(OUT)
    OUT.mkdir()
    for f in (ROOT / "static").iterdir(): shutil.copy(f, OUT / f.name)
    T = D["tournament"]

    # HOME (1:1 Juice design port)
    page(
        "index.html",
        "2027 Australia Fan Trip-Planning Guide",
        JUICE_HOME_MAIN,
        None,
        "Independent fan trip-planning guide and weekly newsletter for USA and Canadian rugby fans heading to Australia, October 1 to November 13, 2027.",
        jsonld=HOME_JSONLD,
        is_home=True,
    )

    # MATCHES
    c = Cites()
    ko = "".join(f'<tr><td>{e(k["slot"])}</td><td>{e(k["day_local"])}</td><td>{e(k["kickoff_local"])} local</td><td>{e(k["venue"])}</td><td>{e(k["applies_to"])}</td></tr>' for k in D["knockout_paths"])
    hdr = "<tr><th>Match</th><th>Date (local)</th><th>Kickoff (local)</th><th>Home time (ET / PT)</th><th>Venue</th><th>Src</th></tr>"
    body = f"""<main><div class="wrap">
<h1 class="page">Canada & USA match tracker</h1>
<p class="sub">Pool-stage fixtures, venues and kickoff times. Local kickoffs are official and confirmed.{c(["schedule"])} {e(M["timezone_note"])}</p>
<h2>🇨🇦 Canada: Pool C</h2>
<div class="tablewrap"><table>{hdr}{match_rows(c,"Canada")}</table></div>
<h2>🇺🇸 USA: Pool E</h2>
<div class="tablewrap"><table>{hdr}{match_rows(c,"USA")}</table></div>
<h2>If they advance: possible Round of 16 slots</h2>
<p class="sub">Opponents and which slot each team lands in are <span class="tbd">TBD</span> until the pools finish.{c(["schedule"])}</p>
<div class="tablewrap"><table><tr><th>Slot</th><th>Date</th><th>Kickoff</th><th>Venue</th><th>Could involve</th></tr>{ko}</table></div>
<p class="note">{tbd(D["knockout_note"])}{c(["schedule"])}</p>
<div class="callout">Get fixture or time changes by email: <a href="#newsletter">join the weekly newsletter</a>.</div>
</div></main>"""
    page("matches.html", "Canada & USA match tracker", body, c, "Canada and USA pool fixtures in Australia 2027 with local, ET and PT kickoff times.")

    # TICKETS
    c = Cites()
    ph = "".join(f'<tr><td><strong>{e(p["phase"])}</strong></td><td>{tbd(p["when"])}</td><td><span class="flag {p["status"]}">{e(p["status"])}</span></td><td>{c(p["sources"])}</td></tr>' for p in D["ticket_phases"])
    facts = "".join(f'<li>{e(f["text"])}{c(f["sources"])}</li>' for f in D["ticket_facts"])
    pk = "".join(f'<tr><td>{e(p["match"])}</td><td>{e(p["city"])}</td><td>{e(p["dates"])}</td><td>{e(p["from_price"])}</td><td>{e(p["seller"])}{c(p["sources"])}</td></tr>' for p in D["packages"])
    body = f"""<main><div class="wrap">
<h1 class="page">Tickets & packages</h1>
<p class="sub">Official channels only. We never sell tickets or link to resale sites.</p>
<div class="callout">Buy tickets only from the <a href="https://tickets.rugbyworldcup.com" rel="noopener" target="_blank">official ticketing website</a>, the official hospitality and travel provider, or an official travel agent. Tickets from unauthorised sources are invalid, and entry will be denied.{c(["ticket_faq"])}</div>
<h2>Sale phases</h2>
<div class="tablewrap"><table><tr><th>Phase</th><th>When</th><th>Status</th><th>Src</th></tr>{ph}</table></div>
<h2>Key ticket facts</h2><ul class="facts">{facts}</ul>
<h2>Official ticket + hotel packages</h2>
<p>Ticket-inclusive packages are sold by the tournament's <a href="{e(S["packages"]["url"])}" rel="noopener" target="_blank">official hospitality and travel provider</a>{c(["packages"])} and by <a href="{e(S["agents"]["url"])}" rel="noopener" target="_blank">appointed official travel agents</a>.{c(["agents"])} On the official agent list, Southern World appears as the agent for the USA. It describes itself as the official "Rest of World" travel agent and has a US sales office.{c(["agents","southern"])}</p>
<div class="tablewrap"><table><tr><th>Match</th><th>City</th><th>Package dates</th><th>Price</th><th>Seller</th></tr>{pk}</table></div>
<h2>Knockout-stage packages (official travel agent)</h2>
<div class="tablewrap"><table><tr><th>Matches</th><th>City</th><th>Package dates</th><th>Price</th><th>Seller</th></tr>{"".join(f'<tr><td>{e(p["match"])}</td><td>{e(p["city"])}</td><td>{e(p["dates"])}</td><td>{e(p["from_price"])}</td><td>{e(p["seller"])}{c(p["sources"])}</td></tr>' for p in D.get("knockout_packages", []))}</table></div>
<h2>Official hospitality: Canada & USA matches</h2>
<div class="tablewrap"><table><tr><th>Match</th><th>Official hospitality "from" price</th></tr>{"".join(f'<tr><td>{e(m["fixture"])}</td><td>{tbd(m["hospitality_from"])}{c(["hosp"])}</td></tr>' for m in D["matches"] if m.get("hospitality_from"))}</table></div>
<p class="note">{e(D["packages_note"])}</p>
</div></main>"""
    page("tickets.html", "Tickets & official packages", body, c)

    # GETTING THERE
    c = Cites()
    F = D["flights"]
    blocks = "".join('<div class="card"><h3>' + e(o["name"]) + '</h3><ul>' + "".join(f'<li>{tbd(p["text"])}{c(p["sources"])}</li>' for p in o["points"]) + '</ul></div>' for o in F["origins"])
    body = f"""<main><div class="wrap">
<h1 class="page">Getting there</h1>
<p class="sub">{tbd(F["intro"])}</p>
<div class="grid">{blocks}</div>
<h2>Inside Australia</h2><p>{tbd(F["domestic"])}{c(["schedule"])}</p>
<p class="note">Qantas notes that some international flights remain subject to government and regulatory approval.{c(["qantas"])}</p>
{trip_planning_links(include_tours=False, include_hotels=False, include_flights=True)}
</div></main>"""
    page("getting-there.html", "Getting there: flights from Canada & the USA", body, c)

    # CITIES
    c = Cites()
    secs = ""
    for ct in D["cities"]:
        ms = [m for m in D["matches"] if m["city"] == ct["id"]]
        ml = "".join(f'<li><strong>{e(m["fixture"])}</strong>: {e(m["day_local"])}, {e(m["kickoff_local"])} {e(m["tz_local"])} ({e(m["et"])})</li>' for m in ms)
        pk = [p for p in D["packages"] if p["city"] == ct["name"]]
        pl = "".join(f'<li>{e(p["match"])}: {e(p["from_price"])} ({e(p["seller"])}){c(p["sources"])}</li>' for p in pk)
        secs += f"""<section class="card" id="{ct["id"]}" >
<h2 >{e(ct["name"])} <span class="note">| {e(ct["local_name"])}, {e(ct["state"])}</span></h2>
<p><strong>Venue:</strong> {e(ct["venue"])}{c(ct["sources"])} · <strong>Time zone:</strong> {e(ct["tz"])}</p>
<p><strong>Canada / USA matches here:</strong></p><ul>{ml}</ul>
<p>{e(ct["notes"])}{c(ct["sources"])}</p>
{f'<p><strong>Official package "from" prices:</strong></p><ul>{pl}</ul>' if pl else ''}
{"".join(f'<p class="note">Official hospitality, {e(m["fixture"])}: {tbd(m["hospitality_from"])}{c(["hosp"])}</p>' for m in ms if m.get("hospitality_from"))}
<p><strong>Plan:</strong> <a href="{e(S[ct["tourism_src"]]["url"])}" rel="noopener" target="_blank">Tourism Australia city guide</a>{c([ct["tourism_src"]])} · <a href="{e(S[ct["airport_src"]]["url"])}" rel="noopener" target="_blank">Airport</a>{c([ct["airport_src"]])}</p>
{trip_planning_links(ct["id"], heading="h3", include_flights=False)}
<p class="note">Getting to the stadium and fan zones: <span class="tbd">TBD</span>.</p>
</section>"""
    body = f"""<main><div class="wrap">
<h1 class="page">Host-city mini guides</h1>
<p class="sub">The five cities where Canada and the USA play their pool matches.</p>
{secs}</div></main>"""
    page("cities.html", "Host-city mini guides", body, c)

    # ENTRY
    c = Cites()
    li = "".join(f'<li>{tbd(x["text"])}{c(x["sources"])}</li>' for x in D["entry"])
    body = f"""<main><div class="wrap">
<h1 class="page">Entry requirements: Australia's ETA</h1>
<p class="sub">For Canadian and US passport holders visiting for tourism. Always confirm with the official source before you travel; this page isn't legal or immigration advice.</p>
<div class="callout"><strong>Official source:</strong> <a href="{e(S["eta"]["url"])}" rel="noopener" target="_blank">Australian Department of Home Affairs: Electronic Travel Authority (subclass 601)</a>{c(["eta"])}</div>
<ul class="facts">{li}</ul>
<h2>Government travel advice</h2>
<ul><li><a href="{e(S["gc"]["url"])}" rel="noopener" target="_blank">Canada: travel.gc.ca, Australia</a>{c(["gc"])}</li>
<li><a href="{e(S["state"]["url"])}" rel="noopener" target="_blank">USA: travel.state.gov, Australia</a>{c(["state"])}</li></ul>
</div></main>"""
    page("entry.html", "Entry requirements (Australian ETA)", body, c)

    # WATCH
    W = D["watch"]; c = Cites()
    items = "".join(f'<li>{e(x["text"])}{c(x["sources"])}</li>' for x in W.get("items", []))
    body = f"""<main><div class="wrap">
<h1 class="page">Where to watch at home: USA & Canada</h1>
<p class="sub">Broadcasters for the 2027 men's World Cup in Australia. Status: <span class="flag open">{e(W["status"])}</span></p>
<ul class="facts">{items}</ul>
<p>{e(W["text"])}</p>
<p>Most matches kick off overnight or early morning in North America. See the <a href="matches.html">match tracker</a> and the <a href="knockouts.html">knockout schedule</a> for ET/PT times.</p>
{SIGNUP}</div></main>"""
    page("watch.html", "Where to watch in the USA & Canada (TV and streaming)", body, c, "Who shows the 2027 men's World Cup in Australia in the USA (CBS / Paramount+) and Canada (TSN), with ET/PT kickoff times.")

    # AFFILIATE DISCLOSURE
    body = f"""<main><div class="wrap">
<h1 class="page">Affiliate disclosure</h1>
<p>{e(M["brand"])} is a free, independent site. To cover costs, some links on this site and in our newsletter may be <strong>affiliate links</strong>. If you click one and make a purchase or booking, we may earn a commission <strong>at no extra cost to you</strong>.</p>
<ul><li>Affiliate links are marked where they appear.</li>
<li>Commissions never change which official sources we cite, and they don't affect fixture, ticket or entry information.</li>
<li>We never earn money from ticket resale, and we never link to resale sites.</li>
<li>Any sponsored newsletter placement is labelled "Sponsored".</li></ul>
<p>{e(M["brand"])} is an independent fan guide. GetYourGuide links on this site are affiliate links. If you click one and make a booking, we may earn a commission at no extra cost to you. Booking.com and Google Flights links are plain links without affiliate tracking, so we earn nothing from them. We label affiliate links clearly.</p>
<p>Questions: <a href="mailto:hello@unclesamrugby.com">hello@unclesamrugby.com</a>.</p>
</div></main>"""
    page("affiliate-disclosure.html", "Affiliate disclosure", body, None)

    # PRIVACY
    body = f"""<main><div class="wrap">
<h1 class="page">Privacy</h1>
<p>Last updated {e(M["last_verified"])}. This is the privacy policy for Uncle Sam Rugby, written in plain language.</p>
<h2>What we collect</h2>
<ul><li><strong>Newsletter:</strong> if you sign up, your email address is stored by our email provider, Kit (kit.com), and used only to send the {e(M["brand"])} newsletter. You can unsubscribe with one click from any email.</li>
<li><strong>Hosting:</strong> the site is served by {e(M.get("host","a static web host"))}. The host may process standard request data (such as IP address) for security and delivery.</li>
<li><strong>Analytics:</strong> anonymous, cookieless outbound click counting only (no cookies, no personal data, and no third-party ad trackers).</li>
<li><strong>Cookies:</strong> this site sets no cookies of its own. Affiliate partners' sites may set cookies after you click through to them.</li></ul>
<h2>What we don't do</h2><ul><li>We don't sell or rent your email address.</li></ul>
<h2>Your rights</h2><p>Canadian (PIPEDA) and US readers can ask to access or delete their data. Contact: <a href="mailto:hello@unclesamrugby.com">hello@unclesamrugby.com</a>.</p>
</div></main>"""
    page("privacy.html", "Privacy", body, None)

    # ABOUT
    body = """<main><div class="wrap">
<h1 class="page">About Uncle Sam Rugby</h1>
<p>G'day, and welcome! Uncle Sam Rugby is an independent fan guide and weekly newsletter for USA and Canadian rugby fans traveling to the 2027 men's tournament in Australia (October 1 to November 13, 2027). We help you plan your own trip, from following your team's matches to deciding what to do between games.</p>
<h2>A fan guide, not a tour operator</h2>
<p>We're not a tour operator or a travel agent, and we don't sell trips or tickets. We never take payments or bookings. You make any bookings and payments directly with the providers you choose.</p>
<p>Uncle Sam Rugby is not affiliated with World Rugby, the tournament organizers, or the Uncle Sam sportswear brand (unclesam.de).</p>
<h2>Tickets</h2>
<p>Buy your tickets only through official channels. We link exclusively to official channels, which are listed on our <a href="tickets.html">Tickets</a> page.</p>
<h2>How we check our facts</h2>
<p>We check match, ticket, and travel information against sources such as the tournament's official websites, national rugby unions, airlines, and government agencies, and we cite our sources on our guides. If a detail hasn't been announced or we haven't been able to confirm it, we mark it on the page instead of guessing, often with "TBD" or a note that it isn't verified yet. Details can change, so double-check with the official source before you book or travel. Spotted something wrong? Email us so we can review it.</p>
<h2>Affiliate links</h2>
<p>Our GetYourGuide links are affiliate links. If you click one and make a booking, we may earn a commission at no extra cost to you. Our Booking.com and Google Flights links are plain links without affiliate tracking, and we earn nothing from them. Commissions don't affect the sources we cite or the match, ticket, and travel information we publish. Read our <a href="affiliate-disclosure.html">Affiliate Disclosure</a> for details.</p>
<h2>Privacy</h2>
<p>Our analytics are anonymous, cookieless outbound click counting only: no cookies, no personal data, and no third-party ad trackers. Our <a href="privacy.html">Privacy</a> page also explains what happens when you sign up for the newsletter.</p>
<h2>Contact us</h2>
<p>Got a question, a correction, or a tip for fellow fans? We'd love to hear from you at <a href="mailto:hello@unclesamrugby.com">hello@unclesamrugby.com</a>. We hope you have a great trip!</p>
</div></main>"""
    about_ld = {'@context': 'https://schema.org', '@graph': [{'@type': 'Organization', '@id': 'https://unclesamrugby.com/#organization', 'name': 'Uncle Sam Rugby', 'url': 'https://unclesamrugby.com/', 'email': 'hello@unclesamrugby.com', 'description': "Independent fan trip-planning guide and weekly newsletter for USA and Canadian rugby fans traveling to the 2027 men's tournament in Australia.", 'disambiguatingDescription': 'Uncle Sam Rugby is an independent fan guide. It is not a tour operator or travel agent and is not affiliated with World Rugby, the tournament organizers, or the Uncle Sam sportswear brand (unclesam.de).', 'sameAs': ['https://x.com/UncleSamRugby']}, {'@type': 'WebSite', '@id': 'https://unclesamrugby.com/#website', 'url': 'https://unclesamrugby.com/', 'name': 'Uncle Sam Rugby', 'publisher': {'@id': 'https://unclesamrugby.com/#organization'}}]}
    page("about.html", "About", body, None, "Uncle Sam Rugby is an independent fan trip-planning guide for USA and Canadian fans traveling to Australia for the 2027 men's tournament.", jsonld=about_ld)

    build_extra()
    print("Built", len(list(OUT.glob("*.html"))), "pages into", OUT)

HOST_CITY_ORDER = ("sydney", "melbourne", "brisbane", "perth", "adelaide", "townsville")

def aff(key, label):
    """Affiliate placeholder. Renders a marked link only when site.json affiliates[key].url is filled; otherwise an HTML comment."""
    a = D.get("affiliates", {}).get(key, {})
    if a.get("url"):
        rel = "sponsored noopener" if D.get("affiliates", {}).get("affiliate_active") else "noopener"
        mark = ' <span class="note">(affiliate link)</span>' if D.get("affiliates", {}).get("affiliate_active") else ""
        return f'<p class="affiliate"><a href="{e(a["url"])}" rel="{rel}" target="_blank">{e(label)}</a>{mark}</p>'
    return f"<!-- AFFILIATE PLACEHOLDER: {e(key)} ({e(a.get('program',''))}) not joined yet -->"

def _partner_rel():
    return "sponsored noopener" if D.get("affiliates", {}).get("affiliate_active") else "noopener"

GYG_HOST = "https://www.getyourguide.com/"

def _is_gyg(url):
    return url.startswith(GYG_HOST)

def _partner_link(item):
    url = (item or {}).get("url") or ""
    label = (item or {}).get("label") or url
    if not url:
        return ""
    if _is_gyg(url):
        return (f'<a href="{e(url)}" rel="sponsored noopener" target="_blank">{e(label)}</a>'
                ' <span class="note">(affiliate link)</span>')
    return f'<a href="{e(url)}" rel="{_partner_rel()}" target="_blank">{e(label)}</a>'

def trip_planning_links(city_id=None, heading="h2", include_tours=True, include_hotels=True, include_flights=True):
    """Render the centralized trip-planning / book-and-compare block from data/site.json."""
    affs = D.get("affiliates") or {}
    tours = ((affs.get("tours") or {}).get("cities") or {})
    hotels = ((affs.get("hotels") or {}).get("cities") or {})
    flights = (affs.get("flights") or {}).get("searches") or []
    city_ids = (city_id,) if city_id else HOST_CITY_ORDER
    items = []
    if include_hotels:
        for cid in city_ids:
            link = _partner_link(hotels.get(cid))
            if link:
                items.append(f"<li>Stay: {link}</li>")
    if include_tours:
        for cid in city_ids:
            link = _partner_link(tours.get(cid))
            if link:
                items.append(f"<li>Tours: {link}</li>")
    if include_flights:
        for search in flights:
            link = _partner_link(search)
            if link:
                items.append(f"<li>Flights: {link}</li>")
    if not items:
        return ""
    if affs.get("affiliate_active"):
        disclosure = affs.get("disclosure") or (
            "Some links on this page are affiliate links. If you book through them, we may earn a commission at no extra cost to you."
        )
        note = f'<p class="note affiliate-disclosure">{e(disclosure)}</p>'
    elif include_tours and any(_is_gyg((tours.get(cid) or {}).get("url") or "") for cid in city_ids):
        note = ('<p class="note">GetYourGuide links are affiliate links: we may earn a commission at no extra cost to you. '
                'Other links here are plain links without affiliate tracking.</p>')
    else:
        independent = affs.get("independent_note") or "Independent planning links"
        note = f'<p class="note">{e(independent)}</p>'
    tag = "h3" if heading == "h3" else "h2"
    sid = f"trip-planning-links-{city_id}" if city_id else "trip-planning-links"
    return (
        f'<section class="trip-links" id="{e(sid)}"><{tag}>Trip planning links</{tag}>'
        f'<p class="kicker">Book & compare</p>'
        f'<ul>{"".join(items)}</ul>{note}</section>'
    )

def faq_items():
    T = D["tournament"]; ko = {k["slot"]: k for k in D["knockout_schedule"]}
    return [
     ("When is the 2027 men's World Cup in Australia?", f"{T['dates']}. {T['teams']} teams, {T['matches']} matches, {T['host_cities']} host cities.", T["sources"]),
     ("When and where do Canada play?", "; ".join(f"{m['fixture']}: {m['day_local']}, {m['kickoff_local']} {m['tz_local']}, {m['venue']} ({m['et']})" for m in D["matches"] if m["team"] == "Canada") + ".", ["schedule"]),
     ("When and where do the USA play?", "; ".join(f"{m['fixture']}: {m['day_local']}, {m['kickoff_local']} {m['tz_local']}, {m['venue']} ({m['et']})" for m in D["matches"] if m["team"] == "USA") + ".", ["schedule"]),
     ("Where can I watch in the USA and Canada?", " ".join(x["text"] for x in D["watch"]["items"]), ["wtw", "cbs_deal"]),
     ("Are tickets still on sale?", "Remaining tickets went on general sale on Oct 1, 2026 through the official ticketing website. Ticket-inclusive hospitality and ticket + hotel packages are on sale for every match through the official provider. Buy only from official channels.", ["ticket_faq", "hosp"]),
     ("How much are tickets?", "Adult tickets start from AUD $40 and child tickets from AUD $20, with no booking or handling fees.", ["ticket_faq"]),
     ("Can I get a refund or resell my tickets?", "Match tickets are not refundable. An official resale service on the official ticketing website will be available closer to the tournament.", ["tix_refund"]),
     ("Do Americans and Canadians need a visa for Australia?", "For tourism you need a visa or an Electronic Travel Authority (ETA, subclass 601) before travelling. The ETA is applied for in the official Australian ETA app; the app service charge is AUD 20.", ["eta", "gc", "state"]),
     ("How do the best third-placed teams qualify?", "The top two in each pool and the four best third-placed teams reach the Round of 16. Thirds are ranked on competition points first, then further tie-breakers (exact order TBD until tournament rules are published).", ["format", "format_wr"]),
     ("When is the final?", f"Sat, Nov 13, 2027, 20:00 local at Stadium Australia, Sydney ({ko['Final']['et']} / {ko['Final']['pt']}). The bronze final is Fri, Nov 12, 2027, 19:45 local.", ["schedule"]),
     ("What's the weather like in October?", "Bureau of Meteorology long-term averages for October range from a mean maximum of 20.6°C (69°F) in Melbourne to 29.6°C (85°F) in Townsville. See the weather and packing guide.", ["bom_mel", "bom_tsv"]),
     ("Will my phone work in Australia?", "Australia's 3G networks have closed. Telstra says a device needs 4G Band 28 (700 MHz) and VoLTE including VoLTE emergency calling; phones that can't call emergency services can be blocked from its network.", ["telstra_3g"]),
     ("Is Uncle Sam Rugby official?", "No. It's an independent fan travel guide, not affiliated with World Rugby, the tournament organisers, any team or any union.", []),
    ]

def ctof(c): return round(c * 9 / 5 + 32)

def build_extra():
    T = D["tournament"]
    # KNOCKOUTS
    c = Cites()
    def rows(filter_fn):
        return "".join(f'<tr><td><strong>{e(k["slot"])}</strong><br><span class="note">{e(k["pairing"])}</span></td><td>{e(k["day_local"])}<br>{e(k["kickoff_local"])} {e(k["tz_local"])}</td><td>{e(k["et"])}<br>{e(k["pt"])}</td><td>{e(k["venue"])}</td><td>{e(k["applies_to"]) or "-"}</td><td>{e(k["winner_to"]) or "-"}{c(k["sources"])}</td></tr>' for k in D["knockout_schedule"] if filter_fn(k))
    hdr = "<tr><th>Match</th><th>Local</th><th>ET / PT</th><th>Venue</th><th>Canada / USA?</th><th>Winner goes to</th></tr>"
    body = f"""<main><div class="wrap">
<h1 class="page">If Canada or the USA advance: knockout travel planner</h1>
<p class="sub">Where each Round of 16 slot is played, where the winner goes next, and home kickoff times. Opponents are <span class="tbd">TBD</span> until the pools finish on Oct 17, 2027.{c(["schedule"])}</p>
<div class="callout"><strong>How qualifying works:</strong> {tbd(D["knockout_note"])}{c(D["knockout_sources"])}</div>
<h2>Round of 16 (Oct 23–24, 2027)</h2>
<div class="tablewrap"><table>{hdr}{rows(lambda k: k["slot"].startswith("R16"))}</table></div>
<h2>Quarter-finals to the final</h2>
<div class="tablewrap"><table>{hdr}{rows(lambda k: not k["slot"].startswith("R16"))}</table></div>
<h2>What this means for your trip</h2>
<ul class="facts">
<li><strong>Canada 1st in Pool C:</strong> R16 (5) in Sydney on Sun, Oct 24; a win goes to QF3 in Brisbane on Sun, Oct 31.{c(["schedule"])}</li>
<li><strong>Canada 2nd in Pool C:</strong> R16 (1) in Sydney on Sat, Oct 23; a win goes to QF2 in Brisbane on Sat, Oct 30.{c(["schedule"])}</li>
<li><strong>Canada as a best third:</strong> R16 (2) in Brisbane on Sat, Oct 23 against the Pool A winner; a win goes to QF1 in Sydney on Sat, Oct 30.{c(["schedule","format"])}</li>
<li><strong>USA 1st in Pool E:</strong> R16 (3) in Melbourne on Sat, Oct 23; a win goes to QF2 in Brisbane on Sat, Oct 30.{c(["schedule"])}</li>
<li><strong>USA 2nd in Pool E:</strong> R16 (7) in Brisbane on Sun, Oct 24; a win goes to QF4 in Sydney on Sun, Oct 31.{c(["schedule"])}</li>
<li><strong>USA as a best third:</strong> R16 (2) Brisbane, R16 (4) Perth, R16 (5) Sydney or R16 (6) Melbourne, depending on which other thirds qualify.{c(["schedule","format"])}</li>
</ul>
<p>Flexible flights and refundable rooms matter here: the venue for a knockout match is only known about a week ahead. Knockout ticket + hotel packages from the official travel agent are on the <a href="tickets.html">tickets page</a>.</p>
{trip_planning_links()}
{aff("hotels", "Search flexible-cancellation hotels")}
<div class="callout">Get knockout scenarios by email as the pools play out: <a href="#newsletter">join the weekly newsletter</a>.</div>
</div></main>"""
    page("knockouts.html", "If Canada or the USA advance: knockout schedule & travel", body, c, "Round of 16 to final: where Canada and the USA would play if they advance, with ET/PT times and travel tips.")

    # BUDGET
    c = Cites()
    pool = sorted(D["packages"], key=lambda p: p["from_price"])
    body = f"""<main><div class="wrap">
<h1 class="page">Trip budget guide: what an Australia 2027 trip costs</h1>
<p class="sub">Only prices we could verify from an official or seller source, with the date checked. Everything else is <span class="tbd">TBD</span>. We don't guess. All prices in Australian dollars (AUD) unless stated; your card may add a foreign-transaction fee.{c(["ticket_faq"])}</p>
<div class="tablewrap"><table><tr><th>Item</th><th>Verified price</th><th>Notes</th></tr>
<tr><td>Match ticket</td><td>From AUD $40 adult, AUD $20 child{c(["ticket_faq"])}</td><td>No booking or handling fees. Availability for Canada/USA matches: check the official site.</td></tr>
<tr><td>Australian ETA</td><td>AUD $20 app service charge{c(["eta"])}</td><td>No other charge for the ETA itself.</td></tr>
<tr><td>Official hospitality, Canada/USA pool match</td><td>From AUD $450 to AUD $1,000 depending on match{c(["hosp"])}</td><td>See the per-match table on the <a href="tickets.html">tickets page</a>.</td></tr>
<tr><td>Ticket + 3-night hotel package, Canada/USA pool match</td><td>From AUD $1,573 to AUD $2,506 per person twin share{c(["southern"])}</td><td>Category 2 ticket, hotel, breakfast, airport transfers. Flights not included.</td></tr>
<tr><td>Knockout ticket + 4-night hotel packages (2 matches)</td><td>From AUD $5,267 (QFs, Brisbane) to AUD $7,273 (bronze final + final, Sydney) per person twin share{c(["southern"])}</td><td>Flights not included.</td></tr>
<tr><td>Flights from North America</td><td><span class="tbd">TBD</span></td><td>October 2027 fares aren't reliably on sale yet. See <a href="getting-there.html">routes</a>.</td></tr>
<tr><td>Hotels (if not on a package)</td><td><span class="tbd">TBD</span></td><td>Book refundable where you can.</td></tr>
<tr><td>Travel insurance</td><td><span class="tbd">TBD</span> (depends on age, trip cost and cover)</td><td>See <a href="travel-insurance.html">insurance explained</a>.</td></tr>
<tr><td>Phone / eSIM data</td><td><span class="tbd">TBD</span></td><td>See <a href="phones-esim.html">phones & eSIMs</a>.</td></tr>
</table></div>
<h2>Ways to keep it down</h2>
<ul class="facts"><li>Start from the cheapest ticket category and an official package only if the convenience is worth it to you.</li>
<li>Canada's three pool cities (Brisbane, Adelaide, Townsville) and the USA's (Melbourne, Perth, Adelaide) are far apart. Pick one or two matches rather than all three if budget is tight.</li>
<li>Buy tickets only from official channels: unofficial tickets are invalid and entry will be denied.{c(["ticket_faq"])}</li></ul>
{trip_planning_links()}
{aff("flights", "Compare flights to Australia")}
{aff("hotels", "Compare hotels in host cities")}
</div></main>"""
    page("budget.html", "Australia 2027 trip budget for US & Canadian fans", body, c, "Verified costs for an Australia 2027 rugby trip: tickets from AUD $40, ETA AUD $20, official packages and hospitality prices.")

    # WEATHER & PACKING
    c = Cites()
    wr = "".join(f'<tr><td><strong>{e(w["city"])}</strong><br><span class="note">{e(w["station"])}</span></td><td>{w["oct_max"]}°C ({ctof(w["oct_max"])}°F) / {w["oct_min"]}°C ({ctof(w["oct_min"])}°F)</td><td>{w["oct_rain_mm"]} mm, {w["oct_rain_days"]} days</td><td>{w["nov_max"]}°C ({ctof(w["nov_max"])}°F) / {w["nov_min"]}°C ({ctof(w["nov_min"])}°F){c([w["src"]])}</td></tr>' for w in D["weather"])
    body = f"""<main><div class="wrap">
<h1 class="page">Australia in October: weather & packing guide</h1>
<p class="sub">October and November are spring in Australia. Long-term averages from the Bureau of Meteorology, Australia's official weather agency. Averages, not a forecast.</p>
<div class="tablewrap"><table><tr><th>City (BoM station)</th><th>October mean max / min</th><th>October rain (mean total, days ≥1 mm)</th><th>November mean max / min</th></tr>{wr}</table></div>
<p class="note">°F values are converted and rounded by us. Station record lengths differ; see each BoM page for the years covered.</p>
<h2>Packing checklist</h2>
<ul class="facts">
<li><strong>Layers:</strong> Melbourne averages a 20.6°C (69°F) high and 11.0°C (52°F) low in October, while Townsville averages 29.6°C (85°F) / 20.8°C (69°F). If you follow your team to several cities, pack for both.{c(["bom_mel","bom_tsv"])}</li>
<li><strong>Rain jacket:</strong> Melbourne averages about 9 rain days in October, Sydney about 8.{c(["bom_mel","bom_syd"])}</li>
<li><strong>Sun protection:</strong> hat, sunglasses and sunscreen for daytime kickoffs (several Canada/USA games start at 12:15 local).{c(["schedule"])}</li>
<li><strong>Power adapter:</strong> Australian sockets differ from North American ones: plug type <span class="tbd">TBD</span> (to be cited).</li>
<li><strong>Phone:</strong> check it works on Australian 4G before you fly. See <a href="phones-esim.html">phones & eSIMs</a>.</li>
<li><strong>Food and outdoor gear:</strong> Australia has strict biosecurity rules. Declare food, plant and animal products, and clean boots and camping gear.{c(["abf","state"])}</li>
<li><strong>Documents:</strong> passport, ETA (linked to that passport), insurance details, ticket app login.{c(["gc","eta"])}</li>
</ul>
</div></main>"""
    page("weather-packing.html", "Australia in October weather & packing list for rugby fans", body, c, "Bureau of Meteorology October averages for Sydney, Brisbane, Melbourne, Perth, Adelaide and Townsville, plus a packing checklist.")

    # PHONES / eSIM
    c = Cites()
    body = f"""<main><div class="wrap">
<h1 class="page">Phones, data & eSIMs in Australia</h1>
<p class="sub">What US and Canadian visitors need to check before relying on their phone in Australia.</p>
<ul class="facts">
<li><strong>Australia's 3G networks have closed.</strong> Telstra says a device needs 4G Band 28 (700 MHz) and Voice over LTE (VoLTE), including VoLTE emergency calling.{c(["telstra_3g"])}</li>
<li><strong>Some phones get blocked.</strong> From Oct 28, 2024, Telstra is legally required to stop mobile phones that can't call emergency services (including Triple Zero, 000) from using its network. This includes older 3G handsets and some 4G/5G handsets.{c(["telstra_3g"])}</li>
<li><strong>Before you fly:</strong> update your phone's software and check your exact model supports Band 28 and VoLTE emergency calling. Ask your carrier if unsure.{c(["telstra_3g"])}</li>
<li><strong>Your options:</strong> your home carrier's international plan, a travel eSIM (data only or data + number), or a local Australian prepaid SIM/eSIM bought on arrival. Prices and coverage vary; compare before you go. Prices: <span class="tbd">TBD</span>.</li>
<li><strong>The ETA is applied for in an app</strong>, so you need a working smartphone before you travel.{c(["eta_help"])}</li>
</ul>
{aff("esim", "Compare travel eSIMs for Australia")}
</div></main>"""
    page("phones-esim.html", "Will my phone work in Australia? eSIMs & data for US/Canada visitors", body, c, "Australia's 3G closure, Band 28 and VoLTE requirements, and phone/eSIM options for US and Canadian rugby fans.")

    # INSURANCE
    c = Cites()
    body = f"""<main><div class="wrap">
<h1 class="page">Travel insurance for US & Canadian visitors to Australia, explained</h1>
<p class="sub">Facts from government sources. This is general information, not insurance, financial or medical advice. Read any policy's terms before you buy.</p>
<ul class="facts">
<li><strong>Australia's reciprocal health care agreements don't include the USA or Canada.</strong> Australia has these agreements with 11 countries (Belgium, Finland, Ireland, Italy, Malta, the Netherlands, New Zealand, Norway, Slovenia, Sweden and the UK).{c(["rhca"])}</li>
<li><strong>Canadians:</strong> the Government of Canada says your provincial or territorial health plan may cover none, or only a small part, of medical costs abroad, including medical evacuation, and will never pay your bills up front. It recommends buying trip interruption and travel health insurance before you leave.{c(["gc_ins"])}</li>
<li><strong>What Canada says a policy should cover:</strong> medical evacuation, pre-existing conditions (get it in writing) and repatriation.{c(["gc_ins"])}</li>
<li><strong>Americans:</strong> check the U.S. State Department's Australia page for health and insurance guidance before you travel, and check what your own health plan covers overseas.{c(["state"])}</li>
<li><strong>Trip cancellation vs interruption:</strong> cancellation covers cancelling before you leave; interruption covers cutting a trip short once you've departed.{c(["gc_ins"])}</li>
<li><strong>Match tickets are non-refundable</strong>, so check whether a policy covers prepaid event tickets.{c(["tix_refund"])}</li>
</ul>
{aff("insurance", "Compare travel insurance")}
</div></main>"""
    page("travel-insurance.html", "Travel insurance for Australia 2027: a guide for US & Canadian fans", body, c, "Why US and Canadian visitors to Australia need travel health insurance, from government sources. No reciprocal health agreement covers you.")

    # SYDNEY
    c = Cites()
    syd = "".join(f'<li><strong>{e(k["slot"])}</strong> ({e(k["pairing"])}): {e(k["day_local"])}, {e(k["kickoff_local"])} {e(k["tz_local"])}, {e(k["venue"])} ({e(k["et"])}){c(k["sources"])}</li>' for k in D["knockout_schedule"] if "Sydney" in k["venue"])
    w = next(x for x in D["weather"] if x["city"] == "Sydney")
    body = f"""<main><div class="wrap">
<h1 class="page">Sydney guide for Canada & USA fans</h1>
<p class="sub">Sydney hosts the semi-finals, bronze final and final, plus Round of 16 and quarter-final matches that could involve Canada or the USA.{c(["schedule"])}</p>
<figure class="city-hero-photo"><img src="https://images.tryjuice.ai/assets/gen_EXOPKx384x_28HgvTvJV8PGR/0.jpg" alt="Sydney Harbour on a bright sunny day with the Sydney Opera House, Sydney Harbour Bridge and a harbour ferry crossing sparkling blue water." width="1440" height="740"></figure>
<h2>Knockout matches in Sydney</h2><ul>{syd}</ul>
<p>Canada plays in Sydney in the Round of 16 if it finishes 1st or 2nd in Pool C; the USA could play there as a best third-placed team. See <a href="knockouts.html">If they advance</a>.{c(["schedule"])}</p>
<h2>Two stadiums</h2>
<ul><li><strong>Sydney Football Stadium</strong>: Round of 16 matches on Oct 23 and 24.{c(["schedule"])}</li>
<li><strong>Stadium Australia</strong>, Sydney Olympic Park: quarter-finals 1 and 4, both semi-finals, bronze final and final.{c(["schedule"])}</li></ul>
<h2>Time zone and weather</h2>
<p>Sydney switches to daylight saving (AEDT, UTC+11) on Sun, Oct 3, 2027 (per the IANA time-zone database). October averages a {w["oct_max"]}°C ({ctof(w["oct_max"])}°F) high and {w["oct_min"]}°C ({ctof(w["oct_min"])}°F) low.{c(["bom_syd"])}</p>
<h2>Official packages</h2>
<ul>{"".join(f'<li>{e(p["match"])}: {e(p["dates"])}, {e(p["from_price"])} ({e(p["seller"])}){c(p["sources"])}</li>' for p in D["knockout_packages"] if p["city"] == "Sydney")}</ul>
<p><strong>Plan:</strong> <a href="{e(S["ta_sydney"]["url"])}" rel="noopener" target="_blank">Tourism Australia Sydney guide</a>{c(["ta_sydney"])} · <a href="{e(S["ap_sydney"]["url"])}" rel="noopener" target="_blank">Sydney Airport</a>{c(["ap_sydney"])}</p>
{trip_planning_links("sydney")}
<p class="note">Stadium transport and fan zones: <span class="tbd">TBD</span>.</p>
{aff("tours", "Things to do in Sydney")}
</div></main>"""
    page("sydney.html", "Sydney guide: knockout matches, stadiums & tips for Canada/USA fans", body, c, "Sydney knockout fixtures (Round of 16 to final) with ET/PT times, stadiums, weather and official packages for North American rugby fans.")

    # FAQ with FAQPage schema
    c = Cites()
    items = faq_items()
    qa = "".join(f'<section class="card" ><h2 >{e(q)}</h2><p>{e(a)}{c(src) if src else ""}</p></section>' for q, a, src in items)
    ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a, _ in items]}
    body = f"""<main><div class="wrap"><h1 class="page">FAQ: Canada & USA fans going to Australia 2027</h1>{qa}</div></main>"""
    page("faq.html", "FAQ for US & Canadian fans: Australia 2027", body, c, "Answers for US and Canadian fans: fixtures, TV, tickets, visas (ETA), weather, phones and knockouts.", jsonld=ld)

    # 404
    body = """<main><div class="wrap"><h1 class="page">Page not found</h1><p>That page doesn't exist (yet). Try the <a href="index.html">home page</a>, the <a href="matches.html">match tracker</a> or the <a href="faq.html">FAQ</a>.</p></div></main>"""
    page("404.html", "Page not found", body, None, sitemap=False)

    # favicon, sitemap, robots
    (OUT / "favicon.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="12" fill="#14213d"/><ellipse cx="32" cy="32" rx="22" ry="13" transform="rotate(-35 32 32)" fill="#d62828"/><path d="M22 42 42 22M27 33l4 4M31 29l4 4M35 25l4 4" stroke="#fff" stroke-width="3" stroke-linecap="round"/></svg>')
    urls = "".join(f"<url><loc>{e(SITE_URL + '/' + ('' if f == 'index.html' else f))}</loc><lastmod>{M['last_verified']}</lastmod></url>" for f in PAGES)
    (OUT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')
    (OUT / "robots.txt").write_text(ROBOTS_TXT.format(sitemap=f"{SITE_URL}/sitemap.xml"))
    (OUT / ".nojekyll").write_text("")
    # GitHub Pages custom domain (host only, no scheme).
    (OUT / "CNAME").write_text((M.get("domain") or "unclesamrugby.com") + "\n")

if __name__ == "__main__":
    build()
