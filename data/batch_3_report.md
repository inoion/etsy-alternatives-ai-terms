# Batch 3 checkpoint report (2026-12-09T05:28:16Z)

## Headline
- Sites: 15 checked, 13 active (2 skipped: domain unconfirmed)
- Legal URLs: terms 13, seller 2, privacy 13 of 13 sites (manual: 0)
- Legal pages fetched with >= 1,500 chars of text: 20 of 28 (by method: {'proxy': 11, 'plain': 9})
- JS render requests: main pool (VGen, Mercari, Vinted) 4 used, 16 left of 20; extra pool (Printful, Wix) 4 used, 0 left of 4
- LLM label suggestions: off (keyword flags only); every row pending human review

## Fetch table (M = manual URL; number = chars of cleaned text)
| site | terms | seller | privacy | robots.txt AI rules |
|---|---|---|---|---|
| Creative Fabrica | ok proxy 27,818 | no separate agreement found | not fetched (robots.txt) | blocks 2 AI bots: CCBot, ClaudeBot |
| Teachers Pay Teachers | ok proxy 99,044 | no separate agreement found | FAIL | blocks 5 AI bots: GPTBot, CCBot, Applebot-Extended, Meta-ExternalAgent, ImagesiftBot |
| Cara | ok proxy 15,835 | no separate agreement found | ok proxy 14,424 | blocks 13 AI bots: GPTBot, ChatGPT-User, CCBot, Google-Extended, ClaudeBot, Claude-Web, anthropic-ai, Bytespider, Applebot-Extended, Meta-ExternalAgent, Amazonbot, cohere-ai, Diffbot |
| Squarespace | ok plain 74,539 | no separate agreement found | ok plain 84,636 | AI bots listed but not fully blocked |
| Square Online | skipped | skipped | skipped | n/a |
| BigCommerce | ok plain 9,982 | no separate agreement found | ok plain 42,341 | no AI-bot rules |
| Ecwid | ok proxy 82,690 | no separate agreement found | ok proxy 36,717 | no AI-bot rules |
| GoDaddy | skipped | skipped | skipped | n/a |
| Webflow | ok plain 68,789 | ok plain 38,081 | ok plain 33,846 | no AI-bot rules |
| WooCommerce | ok plain 70,583 | no separate agreement found | ok plain 52,324 | no AI-bot rules |
| Weebly | FAIL | no separate agreement found | FAIL | no AI-bot rules |
| Spoonflower | ok proxy 34,710 | ok proxy 18,816 | ok proxy 32,007 | AI bots listed but not fully blocked |
| Faire | FAIL | no separate agreement found | FAIL | AI bots listed but not fully blocked |
| Artsy | ok proxy 84,966 | no separate agreement found | ok proxy 43,392 | no AI-bot rules |
| Uncommon Goods | not fetched (robots.txt) | no separate agreement found | FAIL | no AI-bot rules |

### Failures (8)
- Creative Fabrica [privacy] not fetched (robots.txt) — https://www.iubenda.com/privacy-policy/24976076/legal
- Teachers Pay Teachers [privacy] thin text (14 chars; JS-only?) — https://privacy.teacherspayteachers.com/policies
- Weebly [terms] thin text (202 chars; JS-only?) — https://www.weebly.com/in/terms-of-service/
- Weebly [privacy] thin text (200 chars; JS-only?) — https://www.weebly.com/in/privacy/
- Faire [terms] thin text (267 chars; JS-only?) — https://www.faire.com/tos
- Faire [privacy] thin text (267 chars; JS-only?) — https://www.faire.com/privacy
- Uncommon Goods [terms] not fetched (robots.txt) — https://www.uncommongoods.com/all/terms
- Uncommon Goods [privacy] thin text (0 chars; JS-only?) — https://www.uncommongoods.com/all/privacy

## Legal URLs per site (manual marked)
- **Creative Fabrica**: terms: https://www.creativefabrica.com/terms-of-service/ · seller: no separate agreement found · privacy: https://www.iubenda.com/privacy-policy/24976076/legal
- **Teachers Pay Teachers**: terms: https://www.teacherspayteachers.com/Terms-of-Service · seller: no separate agreement found · privacy: https://privacy.teacherspayteachers.com/policies
- **Cara**: terms: https://cara.app/terms · seller: no separate agreement found · privacy: https://cara.app/privacy
- **Squarespace**: terms: https://www.squarespace.com/terms-of-service · seller: no separate agreement found · privacy: https://www.squarespace.com/privacy
- **Square Online**: skipped (skipped: domain unconfirmed (brand not on fetched page; saw 'Sell online - build a free online store or eCommerce website | Square | Square | squareup.com'))
- **BigCommerce**: terms: https://www.commerce.com/website-terms/ · seller: no separate agreement found · privacy: https://www.commerce.com/privacy/
- **Ecwid**: terms: https://www.lightspeedhq.com/legal/lightspeed-service-agreement/ · seller: no separate agreement found · privacy: https://www.lightspeedhq.com/legal/privacy-policy/
- **GoDaddy**: skipped (skipped: domain unconfirmed (home not fetchable: plain: http 403; proxy: http 500))
- **Webflow**: terms: https://webflow.com/legal/terms · seller: https://webflow.com/legal/marketplace-agreement · privacy: https://webflow.com/legal/privacy
- **WooCommerce**: terms: https://automattic.com/tos/ · seller: no separate agreement found · privacy: https://automattic.com/privacy/
- **Weebly**: terms: https://www.weebly.com/in/terms-of-service/ · seller: no separate agreement found · privacy: https://www.weebly.com/in/privacy/
- **Spoonflower**: terms: https://www.spoonflower.com/terms · seller: https://www.spoonflower.com/seller_agreement · privacy: https://www.spoonflower.com/en/privacy
- **Faire**: terms: https://www.faire.com/tos · seller: no separate agreement found · privacy: https://www.faire.com/privacy
- **Artsy**: terms: https://www.artsy.net/terms · seller: no separate agreement found · privacy: https://www.artsy.net/privacy
- **Uncommon Goods**: terms: https://www.uncommongoods.com/all/terms · seller: no separate agreement found · privacy: https://www.uncommongoods.com/all/privacy

## Manual URLs (confirmed = fetched with real text)

## Proposed group (seller_content clauses from terms/seller only) + AI mentions
| site | proposed group | licence_strength | perpetual | ends_on_deletion | why | ai_mentioned_in_terms | privacy_ai_mentions |
|---|---|---|---|---|---|---|---|
| Creative Fabrica | B (broad licence, no AI-training clause) | broad | unclear | unclear | broad seller-content licence, no AI-training clause (keyword rules) | no | 0 |
| Teachers Pay Teachers | B (broad licence, no AI-training clause) [licence: limited] | limited | yes | unclear | broad seller-content licence, no AI-training clause (keyword rules) | no | 0 |
| Cara | E2 (readable, no seller-content licence or AI-training clause found after recall check) | not found | unclear | unclear | readable; no seller-content licence or AI-training clause found after recall check | yes (seller_ai_rules 3, ai_use_by_platform 1) | 0 |
| Squarespace | B (broad licence, no AI-training clause) | broad | yes | unclear | broad seller-content licence, no AI-training clause (keyword rules) | no | 0 |
| BigCommerce | B (broad licence, no AI-training clause) | broad | yes | unclear | broad seller-content licence, no AI-training clause (keyword rules) | no | 0 |
| Ecwid | E2 (readable, no seller-content licence or AI-training clause found after recall check) | not found | unclear | unclear | readable; no seller-content licence or AI-training clause found after recall check | no | 1 (ai_feature_only 1) |
| Webflow | B (broad licence, no AI-training clause) | broad | unclear | unclear | broad seller-content licence, no AI-training clause (recall check) | yes (seller_ai_rules 1, ai_use_by_platform 1) | 0 |
| WooCommerce | B (broad licence, no AI-training clause) | broad | unclear | unclear | broad seller-content licence, no AI-training clause (keyword rules) | yes (ai_use_by_platform 3) | 0 |
| Weebly | E1 (terms not readable or incomplete) | not found | unclear | unclear | terms fail: thin text (202 chars; JS-only?) | no | 0 |
| Spoonflower | B (broad licence, no AI-training clause) | broad | unclear | unclear | broad seller-content licence, no AI-training clause (keyword rules) | no | 0 |
| Faire | E1 (terms not readable or incomplete) | not found | unclear | unclear | terms fail: thin text (267 chars; JS-only?) | no | 0 |
| Artsy | B (broad licence, no AI-training clause) | broad | yes | unclear | broad seller-content licence, no AI-training clause (keyword rules) | yes (anti_scraping(AI) 1) | 0 |
| Uncommon Goods | E1 (terms not readable or incomplete) | not found | unclear | unclear | terms robots: not fetched (robots.txt) | no | 0 |

## Topic counts: n (high/medium/low confidence) [shown for review if fewer]
| site | ai_training | no_training_promise | ai_use_by_platform | seller_ai_rules | licence | opt_out | anti_scraping |
|---|---|---|---|---|---|---|---|
| Creative Fabrica | 0 | 0 | 0 | 0 | 1 (0/1/0) | 0 | 1 (1/0/0) |
| Teachers Pay Teachers | 0 | 0 | 0 | 0 | 8 (1/2/5) | 0 | 0 |
| Cara | 0 | 0 | 1 (1/0/0) | 3 (1/2/0) | 1 (0/0/1) | 3 (0/3/0) [0 shown] | 1 (1/0/0) |
| Squarespace | 0 | 0 | 0 | 0 | 1 (1/0/0) | 17 (1/9/7) [0 shown] | 0 |
| Square Online | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| BigCommerce | 0 | 0 | 0 | 0 | 1 (0/1/0) | 7 (0/5/2) [0 shown] | 1 (0/1/0) |
| Ecwid | 0 | 0 | 1 (1/0/0) | 0 | 6 (0/0/6) | 6 (0/3/3) [0 shown] | 0 |
| GoDaddy | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Webflow | 0 | 0 | 1 (1/0/0) | 1 (0/1/0) | 7 (0/5/2) | 7 (0/5/2) [0 shown] | 0 |
| WooCommerce | 0 | 0 | 3 (2/1/0) | 0 | 4 (0/1/3) | 12 (0/6/6) [0 shown] | 0 |
| Weebly | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Spoonflower | 0 | 0 | 0 | 0 | 1 (0/1/0) | 8 (0/6/2) [0 shown] | 1 (0/1/0) |
| Faire | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Artsy | 0 | 0 | 0 | 0 | 4 (1/0/3) | 7 (0/5/2) [0 shown] | 2 (0/2/0) |
| Uncommon Goods | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **total** | **0** | **0** | **6 (5/1/0)** | **4 (1/3/0)** | **34 (3/11/20)** | **67 (1/42/24) [0 shown]** | **6 (2/4/0)** |

## Example rows (proposed labels; pending review)
- **Webflow** [seller] topic=ai_use_by_platform · scope=seller_content · actor=platform · direction=ai_feature_only · conf=high: "This may include applying machine learning and predictive analytics to improve the Platform, which could include detecting content prohibited by our Terms of Service for moderation and security purposes (i.e., Media that violates our Acceptable Use Policy)." (https://webflow.com/legal/marketplace-agreement; plain, 2026-12-09T05:27:56Z)
- **Cara** [terms] topic=ai_use_by_platform · scope=unclear · actor=platform · direction=ai_feature_only · conf=high: "Cara will have the final say in moderation on our platform for the benefit of our community, and will continue to make adjustments and updates to our policies as our platform grows and the situation around AI-generated media evolves." (https://cara.app/terms; proxy, 2026-12-09T05:25:35Z)
- **Ecwid** [privacy] topic=ai_use_by_platform · scope=personal_data · actor=third_party_tool · direction=ai_feature_only · conf=high: "We use techniques like “machine learning” (some laws, including certain EEA and UK laws, may refer to this as “automated decision-making”) to help us improve our Services." (https://www.lightspeedhq.com/legal/privacy-policy/; proxy, 2026-12-09T05:28:01Z)
- **WooCommerce** [terms] topic=ai_use_by_platform · scope=unclear · actor=platform · direction=ai_feature_only · conf=high: "We may offer features that incorporate artificial intelligence (AI) that enable you to use AI to help set up or operate your website or store." (https://automattic.com/tos/; plain, 2026-12-09T05:25:27Z)