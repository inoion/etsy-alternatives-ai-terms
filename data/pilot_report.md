# Pilot checkpoint report (2026-12-08T11:26:48Z)

## Headline
- Sites: 17 in pilot, 17 active (0 skipped: domain unconfirmed)
- Legal URLs: terms 16, seller 6, privacy 16 of 17 sites (manual: 7)
- Legal pages fetched with >= 1,500 chars of text: 36 of 38 (by method: {'proxy': 7, 'plain': 27, 'wayback_current': 2})
- JS render requests: main pool (VGen, Mercari) 2 used, 18 left of 20; extra pool (Printful, Wix) 4 used, 0 left of 4
- LLM label suggestions: off (keyword flags only); every row pending human review

## Fetch table (M = manual URL; number = chars of cleaned text)
| site | terms | seller | privacy | robots.txt AI rules |
|---|---|---|---|---|
| Etsy | ok proxy 46,830 | ok proxy 25,155 | ok proxy 29,443 | no AI-bot rules |
| Folksy | ok plain 9,475 | no separate agreement found | ok plain 3,233 | blocks 7 AI bots: GPTBot, CCBot, Google-Extended, Bytespider, Applebot-Extended, Meta-ExternalAgent, cohere-ai |
| Amazon Handmade | ok proxy 30,347 | not found | ok proxy 28,688 | blocks 17 AI bots: GPTBot, ChatGPT-User, OAI-SearchBot, CCBot, Google-Extended, ClaudeBot, Claude-Web, Claude-SearchBot, PerplexityBot, Bytespider, Meta-ExternalAgent, cohere-ai, Diffbot, ImagesiftBot, Timpibot, AI2Bot, YouBot |
| Not On The High Street | ok plain 39,150 | ok plain 9,835 | ok plain 46,511 | no AI-bot rules |
| Fybe | M ok plain 20,189 | ok plain 27,123 | ok plain 15,156 | blocks 13 AI bots: GPTBot, ChatGPT-User, CCBot, Google-Extended, ClaudeBot, Claude-Web, anthropic-ai, Bytespider, Applebot-Extended, Meta-ExternalAgent, Amazonbot, cohere-ai, Diffbot |
| Ko-fi | ok plain 41,141 | no separate agreement found | ok plain 31,441 | blocks 12 AI bots: GPTBot, CCBot, Google-Extended, ClaudeBot, Claude-Web, anthropic-ai, Bytespider, Applebot-Extended, Meta-ExternalAgent, Amazonbot, cohere-ai, Diffbot |
| Redbubble | ok proxy 58,064 | no separate agreement found | M ok proxy 38,832 | no AI-bot rules |
| Society6 | ok plain 56,644 | no separate agreement found | ok plain 75,079 | no AI-bot rules |
| Printful | not found | not found | FAIL | no AI-bot rules |
| eBay | ok plain 143,948 | M ok plain 143,948 | ok plain 130,211 | blocks 9 AI bots: GPTBot, CCBot, ClaudeBot, anthropic-ai, PerplexityBot, Bytespider, Applebot-Extended, Meta-ExternalAgent, Amazonbot |
| Mercari | M ok wayback_current 64,173 | no separate agreement found | M ok wayback_current 25,563 | no AI-bot rules |
| Shopify | ok plain 82,266 | M ok plain 82,266 | ok plain 22,331 | no AI-bot rules |
| Big Cartel | ok plain 34,565 | ok plain 59,896 | ok plain 46,240 | no AI-bot rules |
| Wix | FAIL | no separate agreement found | ok plain 10,904 | no AI-bot rules |
| Gumroad | ok plain 110,691 | no separate agreement found | ok plain 38,549 | no AI-bot rules |
| Carrd | ok plain 54,679 | no separate agreement found | ok plain 17,219 | no AI-bot rules |
| VGen | M ok plain 43,778 | no separate agreement found | not found | blocks 12 AI bots: GPTBot, CCBot, Google-Extended, ClaudeBot, Claude-Web, anthropic-ai, Bytespider, Applebot-Extended, Meta-ExternalAgent, Amazonbot, cohere-ai, Diffbot |

### Failures (6)
- Amazon Handmade [seller] URL not found: seller link https://sellercentral.amazon.com/gp/help/external/201824360 not publicly readable (thin text (751 chars; JS-only?)
- Printful [terms] URL not found (home/hop2/sitemap)
- Printful [seller] URL not found: no 'Sell on' link on home
- Printful [privacy] thin text (25 chars; JS-only?); render pool extra exhausted — https://www.printful.com/policies/privacy
- Wix [terms] incomplete text (7,790 chars): sections load on click; render did not load them — https://www.wix.com/about/terms-of-use
- VGen [privacy] URL not found (home/hop2/sitemap)

## Legal URLs per site (manual marked)
- **Etsy**: terms: https://www.etsy.com/legal/terms-of-use?ref=ftr · seller: https://www.etsy.com/legal/sellers/?ref=list · privacy: https://www.etsy.com/legal/privacy
- **Folksy**: terms: https://folksy.uservoice.com/knowledgebase/articles/54067-5-terms-of-use · seller: no separate agreement found · privacy: https://folksy.uservoice.com/knowledgebase/articles/54066-4-privacy-policy
- **Amazon Handmade**: terms: https://www.amazon.com/gp/help/customer/display.html?nodeId=508088&ref_=footer_cou · seller: not found · privacy: https://www.amazon.com/gp/help/customer/display.html?nodeId=GX7NJQ4ZB8MHFRNJ&ref_=footer_privacy
- **Not On The High Street**: terms: https://www.notonthehighstreet.com/about/shopper-terms · seller: https://www.notonthehighstreet.com/about/seller-terms-and-policies · privacy: https://www.notonthehighstreet.com/about/privacy
- **Fybe**: terms: https://fybe.art/terms-of-service/ (manual) · seller: https://fybe.art/seller-terms/ · privacy: https://fybe.art/privacy-policy/
- **Ko-fi**: terms: https://more.ko-fi.com/terms · seller: no separate agreement found · privacy: https://more.ko-fi.com/privacy
- **Redbubble**: terms: https://www.redbubble.com/agreement · seller: no separate agreement found · privacy: https://www.redbubble.com/privacy/en_global (manual)
- **Society6**: terms: https://society6.com/policies/terms-of-service · seller: no separate agreement found · privacy: https://society6.com/pages/privacy
- **Printful**: terms: not found · seller: not found · privacy: https://www.printful.com/policies/privacy
- **eBay**: terms: https://www.ebay.com/help/policies/member-behaviour-policies/user-agreement?id=4259 · seller: https://www.ebay.com/help/policies/member-behaviour-policies/user-agreement?id=4259 (manual) · privacy: https://www.ebay.com/help/policies/member-behaviour-policies/user-privacy-notice-privacy-policy?id=4260
- **Mercari**: terms: https://www.mercari.com/us/help_center/topics/account/policies/terms-of-service/ (manual) · seller: no separate agreement found · privacy: https://www.mercari.com/us/help_center/topics/account/policies/mercari-privacy-policy/ (manual)
- **Shopify**: terms: https://www.shopify.com/legal/terms · seller: https://www.shopify.com/legal/terms (manual) · privacy: https://www.shopify.com/legal/privacy
- **Big Cartel**: terms: https://www.bigcartel.com/resources/help/article/terms-of-service · seller: https://www.bigcartel.com/resources/help/article/merchant-user-agreement · privacy: https://www.bigcartel.com/resources/policies/privacy-policy
- **Wix**: terms: https://www.wix.com/about/terms-of-use · seller: no separate agreement found · privacy: https://www.wix.com/about/privacy
- **Gumroad**: terms: https://gumroad.com/terms · seller: no separate agreement found · privacy: https://gumroad.com/privacy
- **Carrd**: terms: https://carrd.com/terms · seller: no separate agreement found · privacy: https://carrd.com/privacy
- **VGen**: terms: https://vgen.co/terms-of-service (manual) · seller: no separate agreement found · privacy: not found

## Manual URLs (confirmed = fetched with real text)
- Fybe [terms] https://fybe.art/terms-of-service/ — confirmed (plain, 20,189 chars, 2026-12-08T11:24:53Z)
- Redbubble [privacy] https://www.redbubble.com/privacy/en_global — confirmed (proxy, 38,832 chars, 2026-12-08T11:00:10Z)
- eBay [seller] https://www.ebay.com/help/policies/member-behaviour-policies/user-agreement?id=4259 — confirmed (plain, 143,948 chars, 2026-12-08T10:08:02Z)
- Mercari [terms] https://www.mercari.com/us/help_center/topics/account/policies/terms-of-service/ — confirmed (wayback_current, 64,173 chars, 2026-12-08T11:23:48Z, snapshot 20261117014131)
- Mercari [privacy] https://www.mercari.com/us/help_center/topics/account/policies/mercari-privacy-policy/ — confirmed (wayback_current, 25,563 chars, 2026-12-08T11:24:13Z, snapshot 20261203052014)
- Shopify [seller] https://www.shopify.com/legal/terms — confirmed (plain, 82,266 chars, 2026-12-08T10:03:42Z)
- VGen [terms] https://vgen.co/terms-of-service — confirmed (plain, 43,778 chars, 2026-12-08T11:24:51Z)

## Proposed group (seller_content clauses from terms/seller only) + privacy AI mentions
| site | proposed group | why | privacy_ai_mentions |
|---|---|---|---|
| Etsy | A (trains and says so) | seller-content clause permits AI training | 0 |
| Folksy | B (broad licence, silent on AI) | broad seller-content licence, no AI-training clause found | 0 |
| Amazon Handmade | E (unclear / not found) | no seller-content AI/licence clause found in terms/seller pages | 1 (ai_feature_only 1) |
| Not On The High Street | E (unclear / not found) | no seller-content AI/licence clause found in terms/seller pages | 2 (ai_feature_only 2) |
| Fybe | D (explicit ban / promise not to train) | seller-content clause says content is not used to train | 1 (ai_feature_only 1) |
| Ko-fi | E (unclear / not found) | no seller-content AI/licence clause found in terms/seller pages | 0 |
| Redbubble | B (broad licence, silent on AI) | broad seller-content licence, no AI-training clause found | 1 (permits_training 1) |
| Society6 | B (broad licence, silent on AI) | broad seller-content licence, no AI-training clause found | 0 |
| Printful | E (unclear / not found) | no seller-content AI/licence clause found in terms/seller pages | 0 |
| eBay | E (unclear / not found) | no seller-content AI/licence clause found in terms/seller pages | 14 (ai_feature_only 8, permits_training 6) |
| Mercari | B (broad licence, silent on AI) | broad seller-content licence, no AI-training clause found | 0 |
| Shopify | E (unclear / not found) | no seller-content AI/licence clause found in terms/seller pages | 1 (ai_feature_only 1) |
| Big Cartel | B (broad licence, silent on AI) | broad seller-content licence, no AI-training clause found | 0 |
| Wix | E (unclear / not found) | no seller-content AI/licence clause found in terms/seller pages | 0 |
| Gumroad | B (broad licence, silent on AI) | broad seller-content licence, no AI-training clause found | 7 (ai_feature_only 6, prohibits_training 1) |
| Carrd | D (explicit ban / promise not to train) | seller-content clause says content is not used to train | 0 |
| VGen | B (broad licence, silent on AI) | broad seller-content licence, no AI-training clause found | 0 |

## Topic counts: n (high/medium/low confidence) [shown for review if fewer]
| site | ai_training | no_training_promise | ai_use_by_platform | licence | opt_out | anti_scraping |
|---|---|---|---|---|---|---|
| Etsy | 1 (1/0/0) | 1 (1/0/0) | 4 (3/1/0) | 3 (2/0/1) | 9 (0/3/6) [0 shown] | 1 (0/1/0) |
| Folksy | 0 | 0 | 0 | 1 (1/0/0) | 0 | 0 |
| Amazon Handmade | 0 | 0 | 2 (1/1/0) | 1 (0/0/1) | 2 (1/1/0) [0 shown] | 1 (1/0/0) |
| Not On The High Street | 0 | 0 | 2 (2/0/0) | 0 | 8 (0/3/5) [0 shown] | 0 |
| Fybe | 0 | 1 (1/0/0) | 2 (1/1/0) | 2 (0/1/1) | 2 (0/1/1) [0 shown] | 0 |
| Ko-fi | 0 | 0 | 0 | 0 | 4 (0/4/0) [0 shown] | 2 (1/1/0) |
| Redbubble | 1 (1/0/0) | 0 | 0 | 2 (1/0/1) | 14 (0/9/5) [0 shown] | 0 |
| Society6 | 0 | 0 | 0 | 3 (0/2/1) | 30 (2/10/18) [0 shown] | 3 (1/2/0) |
| Printful | 0 | 0 | 0 | 0 | 0 | 0 |
| eBay | 6 (5/1/0) | 0 | 10 (5/5/0) | 1 (0/0/1) | 7 (0/2/5) [0 shown] | 1 (1/0/0) |
| Mercari | 0 | 0 | 0 | 4 (1/0/3) | 9 (0/6/3) [0 shown] | 0 |
| Shopify | 0 | 0 | 1 (1/0/0) | 4 (0/1/3) | 4 (0/3/1) [0 shown] | 1 (1/0/0) |
| Big Cartel | 0 | 0 | 0 | 5 (2/0/3) | 13 (0/9/4) [0 shown] | 2 (0/2/0) |
| Wix | 0 | 0 | 0 | 0 | 4 (0/3/1) [0 shown] | 0 |
| Gumroad | 0 | 1 (0/0/1) | 6 (6/0/0) | 8 (3/1/4) | 10 (0/2/8) [0 shown] | 2 (2/0/0) |
| Carrd | 0 | 1 (1/0/0) | 0 | 2 (1/0/1) | 5 (0/3/2) [0 shown] | 3 (3/0/0) |
| VGen | 0 | 0 | 0 | 4 (1/1/2) | 0 | 2 (1/1/0) |
| **total** | **8 (7/1/0)** | **4 (3/0/1)** | **27 (19/8/0)** | **40 (12/6/22)** | **121 (3/59/59) [0 shown]** | **18 (11/7/0)** |

## Etsy reference version
- [terms] https://www.etsy.com/legal/terms-of-use?ref=ftr — fetched_at 2026-12-08T10:03:49Z (proxy), sha256 6f5cdb5a6f69…, dates on page: ['effective on December 16, 2026', 'in effect through December 15, 2026', 'Last updated on Nov 23, 2026']
- [seller] https://www.etsy.com/legal/sellers/?ref=list — fetched_at 2026-12-08T10:14:44Z (proxy), sha256 32322d723026…, dates on page: ['Last updated on Oct 5, 2026']
- [privacy] https://www.etsy.com/legal/privacy — fetched_at 2026-12-08T10:14:46Z (proxy), sha256 b36b3e9fa2b5…, dates on page: ['Last updated on Oct 26, 2026']
- [terms_prev] https://www.etsy.com/legal/policy/terms-of-use-effective-through-december/1511358430874 — fetched_at 2026-12-08T11:00:09Z (proxy), sha256 3fdca938e30b…, dates on page: ['Effective Through December 15, 2026', 'Effective Through December 15, 2026', 'effective through December 15, 2026']

## Etsy terms diff: previous vs current
- 139 -> 150 paragraphs; 16 added, 5 removed, 23 changed. Full diff: data\diffs\etsy_terms_prev_vs_current.diff; list: data\diffs\etsy_terms_prev_vs_current.csv
- Changes that touch a tracked topic: 14
  - CHANGED [opt_out] sentence added: "If you are new to Etsy, you may have the right to opt out of arbitration by following the instructions in Section 11(G)"
  - CHANGED [opt_out] was: "Unless you validly opt out, you agree to resolve any disputes with Etsy exclusively through binding individual arbitration, with only limited exceptions." → now: "Unless you validly opt out under Section 11(G) below, you agree to resolve any disputes with Etsy exclusively through binding individual arbitration, with only limited exceptions."
  - CHANGED [licence] was: "By posting Your Content, you grant Etsy and, as authorized by Etsy in its sole discretion, third parties, a non-exclusive, worldwide, royalty-free, irrevocable, sub-licensable, perpetual license to use, display, edit, modify, reproduce, distribute, store, and prepare derivative works of Your …" → now: "By posting Your Content, you grant Etsy and, as authorized by Etsy in its sole discretion, third parties, a non-exclusive, worldwide, royalty-free, irrevocable, sub-licensable, perpetual license to use, display, edit, modify, reproduce, distribute, store, and prepare derivative works from Your …"
  - ADDED [ai_training] "As part of this license we, and our partners and vendors, may use Your Content to develop, train, test and improve artificial intelligence and machine learning technologies to help us provide, operate and improve the Services to, for example: help …"
  - ADDED [ai_training] "We won’t use Your Content to train AI models designed to replace your creativity or to create copycat versions of the items you sell on Etsy."
  - REMOVED [anti_scraping] "You agree not to crawl, scrape, or spider any page of the Services or to reverse engineer or attempt to obtain the source code of the Services (including both Etsy Intellectual Property and Seller Content) without our express permission."
  - CHANGED [licence] was: "F. Share Your Ideas." → now: "I. Share Your Ideas."
  - ADDED [ai_use_by_platform] "For purposes of these Terms, any access to or interaction with the Services by automated means—including, without limitation, bots, scripts, browser extensions, artificial intelligence or machine learning (“AI”) systems, or agentic technologies acting on behalf of a user or third …"
  - ADDED [ai_use_by_platform] "D. Etsy AI Tools."
  - ADDED [anti_scraping] "Without limiting the foregoing, you may not use, collect, store, or transmit any content, data, or information obtained from the Services — whether by automated or manual means — for the purpose of developing, training, fine-tuning, evaluating, benchmarking, testing, prompting, …"
  - ADDED [ai_use_by_platform] "You may not manipulate, subvert, override, or circumvent - or attempt to manipulate, subvert, override, or circumvent - the intended behavior of any of our Services, including through techniques designed to exploit, deceive, or interfere with Etsy's AI Tools, systems, …"
  - CHANGED [opt_out] was: "If you are a new user of our Services, you can opt out of this Arbitration Agreement (excluding Section 11.I) within 30 days after you first accept the Terms." → now: "If you are a new user of our Services, you can opt out of this Arbitration Agreement (i.e., Sections 11.A through 11.H) within 30 days after you first accept the Terms."
  - CHANGED [opt_out] was: "You may reject future changes to the Arbitration Agreement by emailing arbitrationchanges@etsy.com within 30 days after you receive notice, including your name, email address associated with your account, your username, and shop name (if applicable)." → now: "You may reject future changes to the Arbitration Agreement by emailing arbitrationchanges@etsy.com within 30 days after you first receive notice, including your name, email address for your account, your username, and shop name (if applicable), and a request to opt …"
  - CHANGED [opt_out] was: "Etsy is based in New York, so if there are claims between you and Etsy that aren’t subject to arbitration, you and Etsy each agree to litigate those claims exclusively in state or federal court in New York County, New …" → now: "Etsy is based in New York, so if there are claims between you and Etsy that aren’t subject to arbitration, you and Etsy each agree to litigate those claims exclusively in state or federal court in New York County, New …"

## Example rows (proposed labels; pending review)
- **Carrd** [terms] topic=no_training_promise · scope=seller_content · actor=platform · direction=prohibits_training · conf=high: "(H) Notwithstanding anything to the contrary in these Terms of Use, except where permitted by you, we will not use, or permit any other third party to use, User Content or any Persona to train, fine-tune, or otherwise develop artificial …" (https://carrd.com/terms; plain, 2026-12-08T10:03:58Z)
- **Etsy** [terms] topic=ai_training · scope=seller_content · actor=partners_vendors · direction=permits_training · conf=high: "As part of this license we, and our partners and vendors, may use Your Content to develop, train, test and improve artificial intelligence and machine learning technologies to help us provide, operate and improve the Services to, for example: help …" (https://www.etsy.com/legal/terms-of-use?ref=ftr; proxy, 2026-12-08T10:03:49Z)
- **eBay** [privacy] topic=ai_training · scope=personal_data · actor=platform · direction=permits_training · conf=high: "When training, testing, and improving generative AI models, we rely primarily on publicly available data." (https://www.ebay.com/help/policies/member-behaviour-policies/user-privacy-notice-privacy-policy?id=4260; plain, 2026-12-08T10:14:42Z)
- **Redbubble** [privacy] topic=ai_training · scope=personal_data · actor=third_party_tool · direction=permits_training · conf=high: "Please also note that Microsoft Clarify may use behavioral anonymized data for training their proprietary machine learning (AI) models." (https://www.redbubble.com/privacy/en_global; proxy, 2026-12-08T11:00:10Z)
- **Gumroad** [privacy] topic=no_training_promise · scope=personal_data · actor=platform · direction=prohibits_training · conf=low: "We do not use this data for advertising or to train our own models." (https://gumroad.com/privacy; plain, 2026-12-08T10:14:38Z)