# Batch 1 checkpoint report (2026-12-08T11:30:03Z)

## Headline
- Sites: 15 checked, 14 active (1 skipped: domain unconfirmed)
- Legal URLs: terms 14, seller 5, privacy 14 of 14 sites (manual: 0)
- Legal pages fetched with >= 1,500 chars of text: 30 of 33 (by method: {'plain': 14, 'proxy': 16})
- JS render requests: main pool (VGen, Mercari) 2 used, 18 left of 20; extra pool (Printful, Wix) 4 used, 0 left of 4
- LLM label suggestions: off (keyword flags only); every row pending human review

## Fetch table (M = manual URL; number = chars of cleaned text)
| site | terms | seller | privacy | robots.txt AI rules |
|---|---|---|---|---|
| Marmalade Handmade | ok plain 3,927 | ok plain 4,955 | ok plain 3,536 | blocks 14 AI bots: GPTBot, ChatGPT-User, CCBot, Google-Extended, ClaudeBot, Claude-Web, anthropic-ai, PerplexityBot, Bytespider, Applebot-Extended, Meta-ExternalAgent, cohere-ai, Diffbot, YouBot |
| Zibbet | skipped | skipped | skipped | robots.txt not available (plain: ConnectError: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: Hostname mismatch, certificate is not valid for 'www.zibbet.com'. (_ssl.c:1010); proxy: http 404) |
| Bonanza | ok proxy 32,280 | no separate agreement found | ok proxy 22,168 | no AI-bot rules |
| Depop | ok proxy 137,740 | no separate agreement found | ok proxy 43,044 | no AI-bot rules |
| Poshmark | ok plain 1,433,421 | ok plain 1,433,421 | ok plain 1,433,421 | no AI-bot rules |
| Vinted | FAIL | no separate agreement found | FAIL | blocks 5 AI bots: GPTBot, CCBot, Google-Extended, ClaudeBot, Amazonbot |
| Artfinder | ok plain 39,377 | no separate agreement found | ok plain 35,437 | no AI-bot rules |
| Saatchi Art | ok proxy 83,671 | no separate agreement found | ok proxy 74,863 | blocks 1 AI bots: Bytespider |
| Fine Art America | ok proxy 20,518 | no separate agreement found | ok proxy 17,639 | no AI-bot rules |
| Storenvy | ok plain 19,856 | FAIL | ok plain 15,231 | no AI-bot rules |
| Mayhem | ok proxy 2,734 | ok proxy 10,846 | ok proxy 5,161 | blocks 12 AI bots: GPTBot, CCBot, Google-Extended, ClaudeBot, Claude-Web, anthropic-ai, Bytespider, Applebot-Extended, Meta-ExternalAgent, Amazonbot, cohere-ai, Diffbot |
| ACGGoods | ok plain 8,619 | no separate agreement found | ok plain 6,900 | no AI-bot rules |
| INPRNT | ok proxy 21,871 | ok proxy 14,355 | ok proxy 43,247 | blocks 12 AI bots: GPTBot, CCBot, Google-Extended, ClaudeBot, Claude-Web, anthropic-ai, Bytespider, Applebot-Extended, Meta-ExternalAgent, Amazonbot, cohere-ai, Diffbot |
| DeviantArt | ok plain 41,485 | no separate agreement found | ok plain 34,176 | no AI-bot rules |
| ArtStation | ok proxy 55,060 | no separate agreement found | ok proxy 17,098 | no AI-bot rules |

### Failures (3)
- Vinted [terms] thin text (325 chars; JS-only?) — https://www.vinted.com/terms_and_conditions
- Vinted [privacy] thin text (358 chars; JS-only?) — https://www.vinted.com/privacy-policy
- Storenvy [seller] robots-disallowed — https://storenvy.bolddesk.com/kb/article/248/store-owners-agreement

## Legal URLs per site (manual marked)
- **Marmalade Handmade**: terms: https://marmaladehandmade.com/legal/terms · seller: https://marmaladehandmade.com/policy · privacy: https://marmaladehandmade.com/legal/privacy
- **Zibbet**: skipped (skipped: domain unconfirmed (home not fetchable: plain: ConnectError: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: Hostname mismatch, certificate is not v))
- **Bonanza**: terms: https://www.bonanza.com/site_help/user_agreement · seller: no separate agreement found · privacy: https://www.bonanza.com/site_help/privacy_policy
- **Depop**: terms: https://www.depop.com/help/terms-of-service/ · seller: no separate agreement found · privacy: https://www.depop.com/help/privacy-policy/
- **Poshmark**: terms: https://poshmark.com/terms · seller: https://poshmark.com/terms?poshmark=seller-policy · privacy: https://poshmark.com/privacy
- **Vinted**: terms: https://www.vinted.com/terms_and_conditions · seller: no separate agreement found · privacy: https://www.vinted.com/privacy-policy
- **Artfinder**: terms: https://www.artfinder.com/help/terms-and-conditions/ · seller: no separate agreement found · privacy: https://www.artfinder.com/help/privacy-policy/
- **Saatchi Art**: terms: https://www.saatchiart.com/terms · seller: no separate agreement found · privacy: https://www.saatchiart.com/privacy
- **Fine Art America**: terms: https://fineartamerica.com/termsofuse.html · seller: no separate agreement found · privacy: https://fineartamerica.com/termsofuse.html?document=privacypolicy
- **Storenvy**: terms: https://www.storenvy.com/terms · seller: https://storenvy.bolddesk.com/kb/article/248/store-owners-agreement · privacy: https://www.storenvy.com/privacy
- **Mayhem**: terms: https://mayhem.my/help/shopper-terms · seller: https://mayhem.my/help/seller-terms · privacy: https://mayhem.my/help/privacy-policy
- **ACGGoods**: terms: https://acggoods.com/acg-term-of-service/ · seller: no separate agreement found · privacy: https://acggoods.com/acg-privacy-policy/
- **INPRNT**: terms: https://www.inprnt.com/info/terms/ · seller: https://www.inprnt.com/info/artist_terms/ · privacy: https://www.inprnt.com/info/privacy/
- **DeviantArt**: terms: https://www.deviantart.com/about/policy/service · seller: no separate agreement found · privacy: https://www.deviantart.com/about/policy/privacy
- **ArtStation**: terms: https://www.artstation.com/tos · seller: no separate agreement found · privacy: https://www.artstation.com/privacy

## Manual URLs (confirmed = fetched with real text)

## Proposed group (seller_content clauses from terms/seller only) + privacy AI mentions
| site | proposed group | why | privacy_ai_mentions |
|---|---|---|---|
| Marmalade Handmade | E (unclear / not found) | no seller-content AI/licence clause found in terms/seller pages | 1 (prohibits_training 1) |
| Bonanza | E (unclear / not found) | no seller-content AI/licence clause found in terms/seller pages | 0 |
| Depop | B (broad licence, silent on AI) | broad seller-content licence, no AI-training clause found | 1 (ai_feature_only 1) |
| Poshmark | B (broad licence, silent on AI) | broad seller-content licence, no AI-training clause found | 0 |
| Vinted | E (unclear / not found) | no seller-content AI/licence clause found in terms/seller pages | 0 |
| Artfinder | B (broad licence, silent on AI) | broad seller-content licence, no AI-training clause found | 0 |
| Saatchi Art | B (broad licence, silent on AI) | broad seller-content licence, no AI-training clause found | 0 |
| Fine Art America | E (unclear / not found) | no seller-content AI/licence clause found in terms/seller pages | 0 |
| Storenvy | B (broad licence, silent on AI) | broad seller-content licence, no AI-training clause found | 0 |
| Mayhem | E (unclear / not found) | no seller-content AI/licence clause found in terms/seller pages | 0 |
| ACGGoods | E (unclear / not found) | no seller-content AI/licence clause found in terms/seller pages | 0 |
| INPRNT | E (unclear / not found) | no seller-content AI/licence clause found in terms/seller pages | 0 |
| DeviantArt | B (broad licence, silent on AI) | broad seller-content licence, no AI-training clause found | 0 |
| ArtStation | D (explicit ban / promise not to train) | seller-content clause says content is not used to train | 0 |

## Topic counts: n (high/medium/low confidence) [shown for review if fewer]
| site | ai_training | no_training_promise | ai_use_by_platform | licence | opt_out | anti_scraping |
|---|---|---|---|---|---|---|
| Marmalade Handmade | 0 | 1 (1/0/0) | 1 (1/0/0) | 0 | 0 | 1 (1/0/0) |
| Zibbet | 0 | 0 | 0 | 0 | 0 | 0 |
| Bonanza | 0 | 0 | 0 | 0 | 2 (0/1/1) [0 shown] | 2 (1/1/0) |
| Depop | 0 | 0 | 3 (3/0/0) | 2 (2/0/0) | 5 (0/2/3) [0 shown] | 3 (0/3/0) |
| Poshmark | 0 | 0 | 2 (0/2/0) | 3 (2/0/1) | 14 (1/9/4) [0 shown] | 5 (3/2/0) |
| Vinted | 0 | 0 | 0 | 0 | 0 | 0 |
| Artfinder | 0 | 0 | 0 | 1 (0/1/0) | 8 (0/3/5) [0 shown] | 0 |
| Saatchi Art | 0 | 0 | 0 | 4 (0/2/2) | 34 (2/12/20) [0 shown] | 2 (0/2/0) |
| Fine Art America | 0 | 0 | 1 (0/1/0) | 0 | 1 (0/1/0) [0 shown] | 3 (1/2/0) |
| Storenvy | 0 | 0 | 0 | 1 (1/0/0) | 1 (0/0/1) [0 shown] | 0 |
| Mayhem | 0 | 0 | 6 (0/6/0) | 0 | 0 | 0 |
| ACGGoods | 0 | 0 | 2 (1/1/0) | 1 (0/0/1) | 0 | 1 (1/0/0) |
| INPRNT | 0 | 0 | 2 (1/1/0) | 2 (0/0/2) | 7 (0/5/2) [0 shown] | 1 (0/1/0) |
| DeviantArt | 0 | 0 | 4 (1/3/0) | 2 (0/1/1) | 3 (0/2/1) [0 shown] | 4 (1/3/0) |
| ArtStation | 0 | 2 (2/0/0) | 10 (2/8/0) | 5 (3/1/1) | 1 (0/1/0) [0 shown] | 5 (2/3/0) |
| **total** | **0** | **3 (3/0/0)** | **31 (9/22/0)** | **21 (8/5/8)** | **76 (3/36/37) [0 shown]** | **27 (10/17/0)** |

## Example rows (proposed labels; pending review)
- **ArtStation** [terms] topic=no_training_promise · scope=seller_content · actor=unclear · direction=prohibits_training · conf=high: "As noted above in Section 46(a), ArtStation does not use Your Content and does not license Your Content to third parties for use in datasets for, training of, or as inputs to Generative AI Programs." (https://www.artstation.com/tos; proxy, 2026-12-08T11:28:24Z)
- **Marmalade Handmade** [privacy] topic=no_training_promise · scope=unclear · actor=platform · direction=prohibits_training · conf=high: "We do not share them publicly or use them to train AI." (https://marmaladehandmade.com/legal/privacy; plain, 2026-12-08T11:28:46Z)
- **Depop** [terms] topic=ai_use_by_platform · scope=seller_content · actor=platform · direction=ai_feature_only · conf=high: "We may use artificial intelligence or AI-powered tools and products to provide and improve our Service, to offer you a customized and personalized experience, to provide you with enhanced customer service, and to support fraud detection." (https://www.depop.com/help/terms-of-service/; proxy, 2026-12-08T11:28:26Z)
- **ACGGoods** [terms] topic=ai_use_by_platform · scope=seller_content · actor=platform · direction=ai_feature_only · conf=high: "You agree to strictly adhere to our Copyright Policy, including our absolute prohibition on AI-generated content." (https://acggoods.com/acg-term-of-service/; plain, 2026-12-08T11:28:12Z)
- **DeviantArt** [terms] topic=ai_use_by_platform · scope=seller_content · actor=platform · direction=ai_feature_only · conf=high: "Where your Content is offered for sale on DeviantArt (including Premium Downloads, Premium Galleries, Subscriptions, and Exclusives, Arts & Crafts, Merch, and Originals) and was created using Generative AI Programs or AI Tools, you must clearly tag or label your …" (https://www.deviantart.com/about/policy/service; plain, 2026-12-08T11:28:10Z)