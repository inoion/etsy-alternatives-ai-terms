# Batch 2 checkpoint report (2026-12-08T12:19:15Z)

## Headline
- Sites: 15 checked, 13 active (2 skipped: domain unconfirmed)
- Legal URLs: terms 13, seller 0, privacy 13 of 13 sites (manual: 0)
- Legal pages fetched with >= 1,500 chars of text: 25 of 26 (by method: {'proxy': 14, 'plain': 11})
- JS render requests: main pool (VGen, Mercari, Vinted) 4 used, 16 left of 20; extra pool (Printful, Wix) 4 used, 0 left of 4
- LLM label suggestions: off (keyword flags only); every row pending human review

## Fetch table (M = manual URL; number = chars of cleaned text)
| site | terms | seller | privacy | robots.txt AI rules |
|---|---|---|---|---|
| Threadless | ok proxy 49,636 | no separate agreement found | ok proxy 18,368 | blocks 6 AI bots: GPTBot, CCBot, Google-Extended, Claude-Web, anthropic-ai, Meta-ExternalAgent |
| TeePublic | ok proxy 32,556 | no separate agreement found | ok proxy 30,919 | no AI-bot rules |
| Zazzle | skipped | skipped | skipped | n/a |
| Spreadshirt | ok proxy 54,821 | no separate agreement found | ok proxy 105,467 | blocks 8 AI bots: GPTBot, ClaudeBot, Claude-SearchBot, PerplexityBot, Bytespider, Meta-ExternalAgent, FacebookBot, ImagesiftBot |
| Displate | ok proxy 117,107 | no separate agreement found | ok proxy 19,542 | no AI-bot rules |
| Printify | ok plain 63,387 | no separate agreement found | ok plain 49,761 | no AI-bot rules |
| Gelato | ok proxy 65,945 | no separate agreement found | ok proxy 14,422 | no AI-bot rules |
| Teespring | skipped | skipped | skipped | n/a |
| Patreon | ok plain 47,565 | no separate agreement found | FAIL | blocks 3 AI bots: PerplexityBot, FacebookBot, Timpibot |
| Itch.io | ok plain 24,820 | no separate agreement found | ok plain 18,978 | no AI-bot rules |
| Payhip | ok proxy 9,508 | no separate agreement found | ok proxy 17,304 | no AI-bot rules |
| Sellfy | ok plain 13,968 | no separate agreement found | ok plain 26,024 | no AI-bot rules |
| Podia | ok plain 65,312 | no separate agreement found | ok plain 27,955 | AI bots listed but not fully blocked |
| Lemon Squeezy | ok plain 67,333 | no separate agreement found | ok plain 29,593 | no AI-bot rules |
| Creative Market | ok proxy 67,255 | no separate agreement found | ok proxy 41,349 | blocks 12 AI bots: GPTBot, CCBot, Google-Extended, ClaudeBot, Claude-Web, anthropic-ai, Bytespider, Applebot-Extended, Meta-ExternalAgent, Amazonbot, cohere-ai, Diffbot |

### Failures (1)
- Patreon [privacy] thin text (14 chars; JS-only?) — https://privacy.patreon.com/

## Legal URLs per site (manual marked)
- **Threadless**: terms: https://www.threadless.com/info/terms · seller: no separate agreement found · privacy: https://www.threadless.com/info/privacy
- **TeePublic**: terms: https://www.teepublic.com/terms · seller: no separate agreement found · privacy: https://www.teepublic.com/privacy_policy
- **Zazzle**: skipped (skipped: domain unconfirmed (home not fetchable: plain: http 403; proxy: http 500))
- **Spreadshirt**: terms: https://www.spreadshirt.com/t-and-c-customers · seller: no separate agreement found · privacy: https://www.spreadshirt.com/privacy-policy
- **Displate**: terms: https://displate.com/about-regulations · seller: no separate agreement found · privacy: https://displate.com/about-privacy
- **Printify**: terms: https://printify.com/terms-of-service/ · seller: no separate agreement found · privacy: https://printify.com/privacy-policy/
- **Gelato**: terms: https://www.gelato.com/legal/api-terms · seller: no separate agreement found · privacy: https://www.gelato.com/legal/privacy
- **Teespring**: skipped (skipped: domain unconfirmed (brand not on fetched page; saw 'Spring Is Shutting Down: Keep Selling on Amaze Commerce | amazecommerce.com'))
- **Patreon**: terms: https://www.patreon.com/policy/legal · seller: no separate agreement found · privacy: https://privacy.patreon.com/
- **Itch.io**: terms: https://itch.io/docs/legal/terms · seller: no separate agreement found · privacy: https://itch.io/docs/legal/privacy-policy
- **Payhip**: terms: https://payhip.com/terms · seller: no separate agreement found · privacy: https://payhip.com/privacy
- **Sellfy**: terms: https://sellfy.com/terms/ · seller: no separate agreement found · privacy: https://sellfy.com/privacy/
- **Podia**: terms: https://www.podia.com/terms · seller: no separate agreement found · privacy: https://www.podia.com/privacy
- **Lemon Squeezy**: terms: https://www.lemonsqueezy.com/terms · seller: no separate agreement found · privacy: https://www.lemonsqueezy.com/privacy
- **Creative Market**: terms: https://creativemarket.com/terms · seller: no separate agreement found · privacy: https://creativemarket.com/privacy

## Manual URLs (confirmed = fetched with real text)

## Proposed group (seller_content clauses from terms/seller only) + AI mentions
| site | proposed group | why | ai_mentioned_in_terms | privacy_ai_mentions |
|---|---|---|---|---|
| Threadless | B (broad licence, no AI-training clause) | broad seller-content licence, no AI-training clause (recall check) | no | 0 |
| TeePublic | B (broad licence, no AI-training clause) | broad seller-content licence, no AI-training clause (keyword rules) | no | 1 (prohibits_training 1) |
| Spreadshirt | B (broad licence, no AI-training clause) | broad seller-content licence, no AI-training clause (recall check) | yes (ai_use_by_platform 1) | 0 |
| Displate | E2 (readable, no seller-content licence or AI-training clause found after recall check) | readable; no seller-content licence or AI-training clause found after recall check | yes (ai_use_by_platform 4) | 1 (ai_feature_only 1) |
| Printify | B (broad licence, no AI-training clause) | broad seller-content licence, no AI-training clause (keyword rules) | yes (seller_ai_rules 10, ai_use_by_platform 4) | 6 (ai_feature_only 6) |
| Gelato | B (broad licence, no AI-training clause) | broad seller-content licence, no AI-training clause (keyword rules) | yes (anti_scraping(AI) 1) | 1 (ai_feature_only 1) |
| Patreon | B (broad licence, no AI-training clause) | broad seller-content licence, no AI-training clause (keyword rules) | no | 0 |
| Itch.io | B (broad licence, no AI-training clause) | broad seller-content licence, no AI-training clause (keyword rules) | no | 0 |
| Payhip | B (broad licence, no AI-training clause) | broad seller-content licence, no AI-training clause (keyword rules) | no | 0 |
| Sellfy | E2 (readable, no seller-content licence or AI-training clause found after recall check) | readable; no seller-content licence or AI-training clause found after recall check | no | 1 (ai_feature_only 1) |
| Podia | B (broad licence, no AI-training clause) | broad seller-content licence, no AI-training clause (recall check) | no | 0 |
| Lemon Squeezy | B (broad licence, no AI-training clause) | broad seller-content licence, no AI-training clause (keyword rules) | no | 0 |
| Creative Market | B (broad licence, no AI-training clause) | broad seller-content licence, no AI-training clause (keyword rules) | no | 1 (ai_feature_only 1) |

## Topic counts: n (high/medium/low confidence) [shown for review if fewer]
| site | ai_training | no_training_promise | ai_use_by_platform | seller_ai_rules | licence | opt_out | anti_scraping |
|---|---|---|---|---|---|---|---|
| Threadless | 0 | 0 | 0 | 0 | 3 (0/2/1) | 7 (0/3/4) [0 shown] | 1 (0/1/0) |
| TeePublic | 0 | 1 (1/0/0) | 0 | 0 | 3 (1/1/1) | 7 (0/5/2) [0 shown] | 0 |
| Zazzle | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Spreadshirt | 0 | 0 | 1 (1/0/0) | 0 | 2 (0/2/0) | 17 (0/14/3) [0 shown] | 1 (1/0/0) |
| Displate | 0 | 0 | 5 (0/5/0) | 0 | 1 (0/0/1) | 2 (0/2/0) [0 shown] | 0 |
| Printify | 0 | 0 | 10 (6/4/0) | 10 (1/9/0) | 2 (1/0/1) | 13 (0/10/3) [0 shown] | 1 (1/0/0) |
| Gelato | 0 | 0 | 1 (1/0/0) | 0 | 4 (0/1/3) | 3 (0/1/2) [0 shown] | 2 (1/1/0) |
| Teespring | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Patreon | 0 | 0 | 0 | 0 | 2 (1/0/1) | 0 | 0 |
| Itch.io | 0 | 0 | 0 | 0 | 4 (0/3/1) | 2 (1/1/0) [0 shown] | 1 (0/1/0) |
| Payhip | 0 | 0 | 0 | 0 | 2 (0/1/1) | 0 | 0 |
| Sellfy | 0 | 0 | 1 (0/1/0) | 0 | 0 | 1 (0/1/0) [0 shown] | 0 |
| Podia | 0 | 0 | 0 | 0 | 7 (0/6/1) | 9 (0/3/6) [0 shown] | 1 (1/0/0) |
| Lemon Squeezy | 0 | 0 | 0 | 0 | 3 (1/1/1) | 2 (0/2/0) [0 shown] | 2 (1/1/0) |
| Creative Market | 0 | 0 | 1 (1/0/0) | 0 | 2 (2/0/0) | 5 (0/2/3) [0 shown] | 3 (0/3/0) |
| **total** | **0** | **1 (1/0/0)** | **19 (9/10/0)** | **10 (1/9/0)** | **35 (6/17/12)** | **68 (1/44/23) [0 shown]** | **12 (5/7/0)** |

## Example rows (proposed labels; pending review)
- **TeePublic** [privacy] topic=no_training_promise · scope=personal_data · actor=partners_vendors · direction=prohibits_training · conf=high: "We do not transfer Google user data to others for advertising, to determine creditworthiness or for lending purposes, or to train generalized AI/ML models." (https://www.teepublic.com/privacy_policy; proxy, 2026-12-08T12:15:21Z)
- **Printify** [terms] topic=ai_use_by_platform · scope=unclear · actor=outside_ai_firms · direction=ai_feature_only · conf=high: "Our Third-Party AI Tool Terms of Use, which apply where You use the AI Tools." (https://printify.com/terms-of-service/; plain, 2026-12-08T12:11:11Z)
- **Gelato** [privacy] topic=ai_use_by_platform · scope=seller_content · actor=third_party_tool · direction=ai_feature_only · conf=high: "We also use providers of workflow automation and artificial intelligence services to process copies of correspondence for the purpose described above." (https://www.gelato.com/legal/privacy; proxy, 2026-12-08T12:15:22Z)
- **Spreadshirt** [terms] topic=ai_use_by_platform · scope=unclear · actor=platform · direction=ai_feature_only · conf=high: "For example, it may be possible to change the size and color of a Design and users can modify designs using artificial intelligence tools." (https://www.spreadshirt.com/t-and-c-customers; proxy, 2026-12-08T12:11:28Z)
- **Creative Market** [privacy] topic=ai_use_by_platform · scope=personal_data · actor=third_party_tool · direction=ai_feature_only · conf=high: "If Users have general questions about sharing, using, or licensing designs; obtaining services; or otherwise navigating the platform, Users may interact with our AI chatbot, ‘Mark, Licensing Assistant’, powered by Zendesk." (https://creativemarket.com/privacy; proxy, 2026-12-08T12:15:21Z)