# Growth practices, official APIs and risky automations for a fully automated YouTube Shorts studio (state as of 1 January 2027)

Method note for the report writer. WebFetch failed on the first attempt (`developers.google.com/youtube/v3/determine_quota_cost`, DNS error: host outside the session's allowed network domains), so, as instructed, no further pages were fetched. Every finding below comes from WebSearch result summaries (about 60 searches, many restricted to `developers.google.com`, `support.google.com` and `blog.youtube`). No page was read in full. Where a claim rests on a vendor blog, a single source, or a summary that could not be checked against the primary page, it is flagged inline. Evidence labels used throughout: **[YT-official]** = YouTube or Google page or named YouTube staff; **[Data]** = a named study with a stated sample; **[Vendor]** = tool-vendor blog with undisclosed or weak method; **[Folklore]** = repeated advice with no traceable data.

## 1. What YouTube itself says about how the Shorts feed recommends videos

### Takeaway
YouTube's only clearly stated Shorts ranking signal is whether people choose to watch rather than swipe away (now shown in Studio as "Stayed to watch"), and YouTube staff have said on record that posting volume, posting time and delete-and-re-upload tricks are not ranking levers. Public "views" are no longer comparable to the pre-2025 metric: since 31 March 2025 every start or replay of a Short is a view, and money and Partner Program eligibility run on "engaged views" instead.

### Cited Findings

Viewed versus swiped away
- **[YT-official, Aug 2023]** In a Creator Insider interview with Rene Ritchie, Shorts product lead Todd Sherman said the Shorts feed prioritises the viewed-versus-swiped-away signal, and YouTube added a matching metric to Analytics. Note: coverage attributes this to Todd Sherman, not Todd Beaupré. — [TechCrunch, 25 Aug 2023](https://techcrunch.com/2023/08/25/youtube-demystifies-the-shorts-algorithm-views-and-answers-other-creator-questions/); [Search Engine Journal](https://www.searchenginejournal.com/youtube-explains-how-shorts-algorithm-works/494953/)
- **[YT-official]** YouTube Help defines "Stayed to watch" as the percentage of times viewers viewed a Short versus swiped away, and "Shown in feed" as the number of times the Short was shown in the Shorts feed. — [YouTube Help, Content tab insights tips – Shorts](https://support.google.com/youtube/answer/12942217?hl=en&co=YOUTUBE._YTVideoType%3Dshorts)
- YouTube does not publish any threshold for a "good" stayed-to-watch rate. Figures quoted in community threads conflict (swipe-away above 30–40%, above 40–50% in the first two seconds, viewed rate below 60%) and none appears in official documentation. — [YouTube Help, Content tab insights tips – Shorts](https://support.google.com/youtube/answer/12942217?hl=en&co=YOUTUBE._YTVideoType%3Dshorts); [Shortimize](https://www.shortimize.com/blog/how-to-analyze-youtube-shorts-performance)

How views are counted (2025 and 2026 changes)
- **[YT-official]** From 31 March 2025 a Shorts view is counted each time the Short starts to play or replays, with no minimum watch time. The previous metric survives as "engaged views" (Advanced Mode in Analytics). — [YouTube Help, How engagement metrics are counted](https://support.google.com/youtubecreatorstudio/answer/2991785?hl=en); [YouTube Blog, engaged views explained](https://blog.youtube/inside-youtube/engaged-views-youtube-explained/); [TechCrunch, 26 Mar 2025](https://techcrunch.com/2025/03/26/youtube-is-changing-how-youtube-shorts-views-are-counted)
- **[YT-official]** Partner Program eligibility and earnings continue to use engaged views; the change did not alter monetization. YouTube advises using engaged views to compare with content published before 31 March 2025. — [Search Engine Journal](https://www.searchenginejournal.com/youtube-changes-shorts-view-counts-no-change-to-monetization/543005/)
- **[YT-official, via press]** From 24 August 2026 YouTube extended first-frame view counting to long-form, podcasts and live streams; counts are not changed retroactively and the stricter count remains in Analytics as engaged views. — [Search Engine Journal](https://www.searchenginejournal.com/youtube-changes-how-it-counts-views-on-long-form-live/586166/); [Forbes, 17 Aug 2026](https://www.forbes.com/sites/gabrielalinzainescu/2026/08/17/youtube-changes-how-it-counts-views-handing-marketers-two-numbers-instead-of-one/)
- **[Vendor estimate]** Agentio modelled long-form public views as roughly 30% higher than engaged views after the August 2026 change; YouTube has not published the engaged-view threshold. — [Agentio](https://www.agentio.com/blog/youtube-view-vs-engaged-view)

Posting frequency, "no penalty for posting often"
- **[YT-official, Aug 2023]** Sherman: nothing in the algorithm expands or reduces reach because a channel posts more Shorts, but posting many lower-quality clips can have negative effects. — [TechCrunch](https://techcrunch.com/2023/08/25/youtube-demystifies-the-shorts-algorithm-views-and-answers-other-creator-questions/); [Benzinga](https://benzinga.com/z/34020532)
- A French-language summary of the same interview adds that Sherman prefers a few good videos to a large volume of low-value ones and that mass low-quality posting could be seen as spam. — [Blog du Modérateur](https://www.blogdumoderateur.com/youtube-explique-comment-fonctionne-algorithme-shorts/)

Posting time
- **[YT-official, via secondary write-ups]** Sherman said posting time is not something the algorithm takes into account and creators should think less about timestamps and more about quality. — [MediaPost](https://www.mediapost.com/publications/article/388588/youtube-shorts-product-lead-offers-insights-for-cr.html); [Blog du Modérateur](https://www.blogdumoderateur.com/youtube-explique-comment-fonctionne-algorithme-shorts/)
- **[YT-official]** Rene Ritchie said waiting 24–48 hours between upload and publish gives no recommendation benefit, because the system only learns from audience behaviour after a video is public. — [Search Engine Journal](https://www.searchenginejournal.com/youtube-debunks-24-48-hour-upload-delay-recommendation/560613/)

Deleting and re-uploading
- **[YT-official, Aug 2023]** Sherman called deleting and re-uploading a Short to re-trigger distribution "not a great strategy". — [TechCrunch](https://techcrunch.com/2023/08/25/youtube-demystifies-the-shorts-algorithm-views-and-answers-other-creator-questions/)
- **[YT-official]** Rene Ritchie's "Top Five" post of 18 April 2024 covered why creators should not delete and repost; a secondary summary quotes it as warning that repeatedly re-uploading the same Short could be treated as spam and get the channel flagged, with no numeric threshold given. — [YouTube Blog, Rene's Top Five, 18 Apr 2024](https://blog.youtube/culture-and-trends/renes-top-five-on-youtube-april-18-2024-edition/); [GoFaceless summary](https://www.gofaceless.ai/blog/should-you-delete-and-reupload-youtube-shorts)
- **[YT-official]** Ritchie (28 March 2024) advised against deleting videos without a very good reason, because deleting removes the channel's connection to the audience that watched that video. — [YouTube Blog, Rene's Top Five, 28 Mar 2024](https://blog.youtube/culture-and-trends/renes-top-five-on-youtube-march-28-2024-edition/)

Role of subscribers and of the channel
- **[YT-official, via press]** Todd Beaupré (senior director, growth and discovery) told Rene Ritchie in a Creator Insider interview reported in September 2026 that recommendations are assembled per viewer, per session, and the system learns separately from subscribers and non-subscribers; the article headline states that subscribers skip about 90% of uploads in their subscriptions feed. — [PPC Land](https://ppc.land/subscribers-skip-90-of-uploads-in-their-feed-youtube-director-says/); [PPC Land, second article](https://ppc.land/off-topic-videos-can-draw-10-views-or-10-million-youtube-tells-creators/)
- **[YT-official, older]** YouTube has described Shorts and long-form as having separate recommendation systems, with engagement on one format not boosting recommendations of the other. This statement is several years old. — [Search Engine Journal, Shorts Q&A](https://www.searchenginejournal.com/youtube-shorts-algorithm-explained-in-qa-format/459513/)
- YouTube later began using Shorts viewing to recommend longer videos from the same channel, according to vidIQ's report of an algorithm update (article undated in results). — [vidIQ](https://vidiq.com/blog/post/youtube-recommends-long-form-videos-shorts-viewers)

Other statements
- **[YT-official, Aug 2023]** Hashtags are not required but can help in context (for example event-linked content). — [Social Media Today](https://www.socialmediatoday.com/news/youtube-shares-advice-for-shorts-creators-including-notes-on-hashtags-the/691835/)
- In August 2023 Sherman said YouTube was not planning to lengthen Shorts beyond 60 seconds; that is now outdated, since Shorts can be up to three minutes. — [TechCrunch](https://techcrunch.com/2023/08/25/youtube-demystifies-the-shorts-algorithm-views-and-answers-other-creator-questions/); [Hootsuite](https://blog.hootsuite.com/youtube-shorts/)

### Inferences
- The only signal an automated studio can optimise with official backing is stayed-to-watch plus retention; everything else (time of day, upload cadence, hashtags) is at best second-order. Build the feedback loop around engaged views, stayed-to-watch and the retention curve, not public view counts.
- Because a view is now any start or replay, public view counts after March 2025 are inflated relative to older benchmarks; studies that mix pre- and post-change data (or use public views) overstate Shorts performance.
- "No penalty for posting often" is conditional: the same staff statement warns about low-quality volume, and the inauthentic-content policy (section 6) acts on mass production at channel level. High cadence is safe only if each upload is distinct.
- A "seed audience then widen" model is widely described (Hootsuite, community threads) but was not found in an official source in this session; treat it as a plausible description, not a confirmed mechanism. — see [Hootsuite](https://blog.hootsuite.com/youtube-shorts-algorithm/)

### Gaps
- No primary transcript of any Creator Insider video could be opened; all staff statements are from press or blog coverage.
- No official statement was found on whether subscriber count affects Shorts feed distribution. Blog claims that "subscribers do not matter for Shorts" have no primary source.
- A third-party blog (fliki.ai) dates a Beaupré Creator Insider conversation to 1 September 2026; other pages give 2025 or 2027. The date is unverified.
- The exact wording of Ritchie's 18 April 2024 remark on re-uploads was not retrieved.
- Three statements appeared in search summaries but could not be tied to a specific source page, so they are not listed as findings: (a) that Sherman named news content as the one exception to "posting time does not matter"; (b) that Ritchie said performance is evaluated per video and topic rather than per channel or creator; (c) a PPC Land claim that in 2025 long-form slots per home-feed row fell from about six to two with over 80% of those slots redirected to Shorts.
- Page that could not be opened: `developers.google.com` (DNS failure). No other fetch was attempted.

## 2. Evidence on posting time and frequency, length, hooks, loops, captions, series, playlists, pinned comments, related-video links and community posts

### Takeaway
Only three areas have real data: posting time (large but correlational vendor datasets that disagree with YouTube's own "time does not matter"), upload frequency (vidIQ, 10.2 million channels, correlational) and length (several conflicting studies). Hooks and completion have one small 2023 study; loops, captions, series, playlists, pinned comments and community posts have no measured effect on Shorts reach that could be found.

### Cited Findings

Evidence table (who measured, sample, YouTube position)

| Practice | Best available evidence | Who and sample | YouTube confirmed or denied | Label |
|---|---|---|---|---|
| Posting time | Shorts engagement peaks Friday 4 pm, then 6 pm and 7 pm | Buffer, July 2026, about 1.8 million videos, median engagement per hour — [Buffer](https://buffer.com/resources/best-time-to-post-on-youtube/) | Denied as a ranking factor by Sherman — [MediaPost](https://www.mediapost.com/publications/article/388588/youtube-shorts-product-lead-offers-insights-for-cr.html) | [Data], correlational |
| Posting time | Friday 4–7 pm strongest Shorts window | SocialPilot, 301k+ videos — [SocialPilot](https://www.socialpilot.co/insights/best-time-to-post-on-youtube) | Same as above | [Data], correlational |
| Posting time | Shorts uploads skew to 2–6 pm; "no one-size-fits-all answer" | Metricool, 799,718 videos, 71,177 accounts — [Metricool](https://metricool.com/best-time-to-post-on-youtube/) | Same as above | [Data], descriptive |
| Frequency | Median view growth rises with uploads per month: under 1 = 0.53%, 1–3 = 0.89%, 4–7 = 1.32%, 8–11 = 1.70%; 12+ = 4.1 times the under-monthly group | vidIQ, July 2026, 10.2 million channels (all formats) — [vidIQ upload frequency study](https://vidiq.com/research/youtube-upload-frequency-study/) | YouTube: volume neither helps nor hurts by itself — [TechCrunch](https://techcrunch.com/2023/08/25/youtube-demystifies-the-shorts-algorithm-views-and-answers-other-creator-questions/) | [Data], correlational; vidIQ says it does not prove causation |
| Shorts volume vs long-form views | About 5 Shorts a month: long videos get 46% more views than the study average; 35+ Shorts a month: long-form views fall back to the no-Shorts level | Metricool 2026, same dataset — [Metricool newsletter](https://newsletter.metricool.com/p/still-trying-to-figure-out-youtube); [Tubefilter, 3 Aug 2026](https://www.tubefilter.com/2026/08/03/youtube-shorts-long-form-study-metricool/) | Not addressed | [Data], correlational |
| Length | 50–60 s Shorts averaged 1.7 million views; most creators posted 20–40 s | Paddy Galloway and Chris Gileta, April 2023, 3.3 billion views — [Thread](https://threadreaderapp.com/thread/1646898356419981315.html); [Digital Information World](https://www.digitalinformationworld.com/2023/04/paddy-galloway-decoded-youtube-shorts.html) | Not addressed | [Data], old, pre-3-minute limit |
| Length | 2–3 minute Shorts were "big successes" 59% more often than the same channel's 21–30 s Shorts | 1of10, 916,086 Shorts from 2026 — [1of10](https://1of10.com/research/youtube-shorts-length) | Not addressed | [Vendor data] |
| Length | Under 15 s had highest relative views (1.08×); 90 s–3 min at 1.04× | Virlo, Oct–Nov 2026, about 800 Shorts per band — [Virlo](https://virlo.ai/data/how-long-should-a-youtube-short-be) | Not addressed | [Vendor data], small |
| Length | 45–60 s Shorts 33–36% below average, similar to over-a-minute | FeedHive — [FeedHive](https://www.feedhive.com/blog/youtube-shorts-length) | Not addressed | [Vendor], method unknown |
| Hook / stayed-to-watch | Best performers roughly 70–90% viewed | Galloway 2023, cited as 5,400 Shorts across 33 channels — [Shortimize](https://www.shortimize.com/blog/how-to-analyze-youtube-shorts-performance) | Signal confirmed, threshold not published — [TechCrunch](https://techcrunch.com/2023/08/25/youtube-demystifies-the-shorts-algorithm-views-and-answers-other-creator-questions/) | [Data], small and old |
| Completion | Shorts where over 60% of viewers watched to the end had a much better chance of performing | Galloway 2023 — [Digital Information World](https://www.digitalinformationworld.com/2023/04/paddy-galloway-decoded-youtube-shorts.html) | Not addressed | [Data], small and old |
| Looping endings | Claims that loops earn more recommendations or that a 10% replay rate boosts distribution | Attributed to Hootsuite and OpusClip by a vendor blog; primary sources not verifiable — [Virvid](https://virvid.ai/blog/looping-structure-shorts-retention-2026) | Not published by YouTube — [Everpop](https://everpop.app/blog/how-to-make-a-youtube-short-loop-seamlessly) | [Folklore] |
| Captions | No study measuring captions vs Shorts views found | — [Revid advice only](https://www.revid.ai/blog/youtube-shorts-algorithm) | Not addressed | [Folklore] |
| Series, episodic formats, playlists | No data found | — | Not addressed | [Folklore] |
| Pinned comments | No controlled study; nearest evidence is on creator "hearts" | arXiv study of creator hearts — [arXiv 2404.03612](https://arxiv.org/html/2404.03612v1) | Not addressed | [Folklore] for pins |
| Related-video link (Short to long video) | Feature documented; no conversion rate published | YouTube's own guide — [YouTube Blog](https://blog.youtube/creator-and-artist-stories/youtube-related-videos-traffic-guide/) | Promoted by YouTube, no numbers | [YT-official feature], effect unmeasured |
| Community posts | No reach study for Shorts channels found | — | Not addressed | [Folklore] |
| Hashtags | Optional, context-dependent | Sherman — [Social Media Today](https://www.socialmediatoday.com/news/youtube-shares-advice-for-shorts-creators-including-notes-on-hashtags-the/691835/) | Confirmed as minor | [YT-official] |

Detail behind the table
- Galloway's 2023 sample is described inconsistently: "33 channels, 5,400 Shorts" in one account and "over 5,000 channels" in another; the 3.3 billion views figure is consistent. The same study found Shorts with average view duration above 50 seconds averaged 4.1 million views (grouped by view duration, not by length). — [Digital Information World](https://www.digitalinformationworld.com/2023/04/paddy-galloway-decoded-youtube-shorts.html); [VideoGen summary](https://videogen.io/blog/decoding-the-youtube-shorts-algorithm-a-deep-dive-into-3-3-billion-views)
- Galloway 2023 also found long-form converted 22.7 subscribers per 10,000 views against 16.9 for Shorts. — [The Publish Press](https://news.thepublishpress.com/p/are-shorts-worth-it)
- 1of10 reports its 2–3 minute advantage held in both halves of 2026 (34% more often January–May, 73% June–November). — [1of10](https://1of10.com/research/youtube-shorts-length)
- Adoption of longer Shorts is low: 21.6% of Shorts exceed 60 seconds and 5.0% run 2–3 minutes in one December 2026 sample. — [createthat.ai](https://www.createthat.ai/statistics/youtube-shorts-statistics)
- Virlo cautions that larger channels post longer Shorts, which skews raw length comparisons. — [Virlo](https://virlo.ai/data/how-long-should-a-youtube-short-be)
- The timing studies disagree partly because they measure different things; Buffer's 2026 study scores median engagement per posting hour, whereas its 2025 study of about one million videos used median views. — [Mubert comparison](https://mubert.com/blog/best-time-to-post-on-youtube); [Buffer](https://buffer.com/resources/best-time-to-post-on-youtube/)
- vidIQ's practical advice from its frequency study: post at least weekly and raise cadence only while quality holds; the study does not compare daily with weekly posting directly. — [vidIQ](https://vidiq.com/research/youtube-upload-frequency-study/)
- vidIQ "First 10 Videos" study (July 2026, 448,413 channels): 56.6% of individual Shorts reached 1,000 views and 20.9% reached 10,000, against 30.2% and 10.0% for long-form; 86.5% of channels had at least one of their first ten Shorts reach 1,000 views within 30 days versus 57.8% for long-form. Observational. — [vidIQ](https://vidiq.com/research/youtube-first-10-videos-study/)
- Metricool 2026 (February 2025 vs February 2026): Shorts views up about 127%, the Shorts feed generated 61% of YouTube views, and average view duration fell 67% for Shorts and 37% for long-form. — [Metricool press release](https://metricool.com/press-release-youtube-study-2026/); [Metricool newsletter](https://newsletter.metricool.com/p/still-trying-to-figure-out-youtube)
- Metricool: channels with no Shorts average 4,364 views per long video against a global average of 5,985. — [Tubefilter](https://www.tubefilter.com/2026/08/03/youtube-shorts-long-form-study-metricool/)
- Unsourced hook claims in circulation: "the first 3 seconds account for 65–84% of retention success" and "target 75%+ view rate, below 50% signals hook failure". Neither has a cited dataset. — [Virvid](https://virvid.ai/blog/shorts-retention-blueprint-ai-data-signals)
- On loops: since March 2025 each replay counts as a public view. A vendor guide surfaced in search (the page was not pinned down; Everpop's loop guide is the closest match) says engaged views exclude loops and that YouTube has not published whether loops lift distribution. — [YouTube Help](https://support.google.com/youtubecreatorstudio/answer/2991785?hl=en); [Everpop](https://everpop.app/blog/how-to-make-a-youtube-short-loop-seamlessly)
- The creator-hearts study found hearts given in the first five hours had a significant effect on engagement, and a heart in the first hour was associated with a 22% higher mean comment count after 12 hours. It concerns hearts, not pins, and not specifically Shorts. — [arXiv 2404.03612](https://arxiv.org/html/2404.03612v1)
- YouTube's related-video guide says the link can point to a long video, a livestream or another Short, and advises that the long video's opening should pick up the hook the Short promised. — [YouTube Blog](https://blog.youtube/creator-and-artist-stories/youtube-related-videos-traffic-guide/)
- Google states that creators who upload both long-form and Shorts see longer overall watch time and subscriber growth; this is a general claim without a published conversion rate. — [Think with Google](https://business.google.com/in/think/search-and-video/short-and-long-form-videos/)
- Cross-platform engagement benchmark: Socialinsider's 2026 data puts average engagement rate at 0.30% for Shorts, 0.45% for Reels and 2.60% for TikTok (sample size not found). Other sources report much higher Shorts rates using different formulas. — [Socialinsider](https://www.socialinsider.io/blog/tiktok-vs-instagram-reels-vs-youtube-shorts/); [Sociality.io](https://sociality.io/blog/youtube-benchmarks/)
- No Hootsuite experiment or benchmark on Shorts was found; its Shorts pages are how-to guides. — [Hootsuite](https://blog.hootsuite.com/youtube-shorts-algorithm/)

### Inferences
- Timing: the vendor studies show when engagement is highest, which is compatible with YouTube's statement if timing only affects how quickly the first viewers arrive. A scheduler can default to local late afternoon or evening at no cost, but timing should not be presented as a growth lever.
- Length: the studies do not agree on an optimum (under 15 s, 50–60 s and 2–3 minutes each "win" somewhere). The defensible rule is that length should follow the story and be judged by the retention curve per channel; an A/B harness per channel is more useful than a fixed target.
- Frequency: the vidIQ gradient and YouTube's statement together support steady cadence, but the Metricool finding (35+ Shorts a month erases the long-form benefit) and the enforcement climate argue for a cap per channel. A cadence of one Short a day or less per channel is consistent with all of the evidence; nothing found supports multiple uploads a day.
- Features with no evidence (captions, series, playlists, pinned comments, community posts) are cheap and harmless, so they can be automated for accessibility and navigation, but they should not be reported to the user as proven growth drivers.
- The December 2026 Analytics traffic source for related-video links (section 3) finally makes Short-to-long conversion measurable per channel.

### Gaps
- No data study on captions, looping, series, playlists, pinned comments or community posts for Shorts was found.
- No Tubular, Hootsuite or academic study of Shorts growth practices was surfaced beyond the arXiv hearts paper and an arXiv comparison of Shorts and regular videos that was not examined.
- YouTube has published no length-performance, hook or loop data.
- The original Galloway charts and the full Buffer, Metricool, vidIQ and 1of10 pages were not opened; numbers are from search summaries.

## 3. What the YouTube Data API v3 and YouTube Analytics API allow an automated system to do today

### Takeaway
Uploading, scheduling, captions, playlists, Shorts thumbnails (since November 2026), AI disclosure, comment replies and moderation, and full analytics including revenue, retention curves and Shorts traffic sources are all available through official APIs; pinning a comment, setting the Shorts related-video link, A/B tests and strike or claim monitoring are not. The quota model changed twice (December 2025 and June 2026): uploads now sit in their own bucket at 1 unit each with a default of 100 uploads a day per project, and since 2 November 2026 unverified projects are no longer forced to upload as private.

### Cited Findings

Quota model and costs (verify in the Cloud Console before relying on them)
- **[YT-official]** Since 1 June 2026 `videos.insert` and `search.list` are charged to their own quota buckets; all other methods stay on the existing bucket. — [Data API revision history](https://developers.google.com/youtube/data/revision_history)
- **[YT-official]** A `videos.insert` call costs 1 unit in the dedicated Video Uploads bucket, with default limits of 100 uploads per day and 100 per minute per project. — [videos.insert reference](https://developers.google.com/youtube/data/reference/rest/v3/videos/insert)
- **[YT-official]** The quota calculator describes the default allocation as 100 `search.list` calls, 100 `videos.insert` calls and 10,000 units per day for all other endpoints combined; these two methods cost 1 per call in their own buckets. — [Quota calculator](https://developers.google.com/youtube/data/determine_quota_cost)
- **[YT-official]** A 4 December 2025 revision entry had already cut the upload cost from about 1,600 units to about 100 units. — [Data API revision history](https://developers.google.com/youtube/data/revision_history)
- Conflict: some cached or auto-summarised versions of the docs still show 1,600 units for `videos.insert` (and the older 100-unit cost for `search.list`). Third-party guides that say "six uploads a day" are outdated. — [Quota calculator, alternate copy](https://developers.google.com/youtube/v3/determine_quota_cost); [timetopost.co](https://timetopost.co/blog/how-to-upload-videos-youtube-api/); [repostit.io](https://repostit.io/youtube-api-daily-limit/)
- **[YT-official]** Other costs: `captions.insert` 400 units, `thumbnails.set` 50, `commentThreads.insert` 50, `playlistItems.insert` 50, `comments.setModerationStatus` 50. — [Quota calculator](https://developers.google.com/youtube/data/determine_quota_cost); [playlistItems.insert](https://developers.google.com/youtube/v3/docs/playlistItems/insert); [comments.setModerationStatus](https://developers.google.com/youtube/data/reference/rest/v3/comments/setModerationStatus)
- Daily quotas reset at midnight Pacific Time, and every request, including invalid ones, costs at least one unit. — [Quota calculator](https://developers.google.com/youtube/v3/determine_quota_cost)
- **[YT-official]** Quota beyond the default requires passing a compliance audit; the audit form asks whether the client uses multiple projects and for their project numbers. — [Quota and compliance audits](https://developers.google.com/youtube/data/guides/quota_and_compliance_audits)
- **[YT-official]** Developer Policies prohibit getting around quota by sharding or by using multiple Google Cloud projects for the same service. — [Developer Policies guide](https://developers.google.com/youtube/terms/developer-policies-guide)
- Quota is per project, not per channel, so all channels connected to one project share the 100 uploads a day. — [postdaily.app](https://www.postdaily.app/blog/youtube-daily-upload-limit)

Upload, privacy and scheduling
- **[YT-official]** Since 2 November 2026 videos uploaded through `videos.insert` from unverified API projects are no longer restricted to private; this reverses the 28 July 2020 rule, and no compliance audit is needed to upload public or unlisted videos. — [Data API revision history](https://developers.google.com/youtube/data/revision_history); [Upload a video guide](https://developers.google.com/youtube/data/guides/uploading_a_video)
- Some cached pages and the Help article "Videos locked as private" may still carry the 2020 wording. — [YouTube Help](https://support.google.com/youtube/answer/7300965?hl=en)
- **[YT-official]** `status.publishAt` can be set only while `privacyStatus` is `private` and the video has never been published; a past time publishes immediately; an invalid time returns `invalidPublishAt` (HTTP 400). — [videos resource](https://developers.google.com/youtube/v3/docs/videos); [API errors](https://developers.google.com/youtube/v3/docs/errors)
- **[YT-official]** If `status.privacyStatus` is omitted in `videos.insert`, the upload defaults to public. — [videos.insert](https://developers.google.com/youtube/v3/docs/videos/insert?hl=en)
- `uploadLimitExceeded` is a per-channel YouTube platform restriction, entirely separate from the Cloud project's API quota; it applies across desktop, mobile and API uploads, varies by region and channel history, and the number is not published. — [API errors reference](https://developers.google.com/youtube/data/reference/rest/v3/errors); [postdaily.app](https://www.postdaily.app/blog/youtube-daily-upload-limit)
- **[YT-official]** `status.containsSyntheticMedia` is a boolean in the video `status` part; third-party developer notes say it can be set on insert or update to declare realistic altered or synthetic content. — [VideoStatus class reference](https://developers.google.com/resources/api-libraries/documentation/youtube/v3/java/latest/com/google/api/services/youtube/model/VideoStatus.html); [Postiz issue 2370](https://github.com/gitroomhq/postiz-app/issues/2370)

Thumbnails for Shorts
- **[YT-official]** Since 3 November 2026 `thumbnails.set` supports custom thumbnails for Shorts, to be called only after video processing completes (earlier calls may not be applied); the thumbnails resource gained a `shortsAspectRatio` property. — [Data API revision history](https://developers.google.com/youtube/data/revision_history); [thumbnails.set](https://developers.google.com/youtube/data/reference/rest/v3/thumbnails/set)
- Before that change the call returned HTTP 200 but was silently ignored for Shorts. — [Postiz PR 1699](https://github.com/gitroomhq/postiz-app/pull/1699)
- A 14 September 2026 entry raised the maximum thumbnail file size from 2 MB to 50 MB, though the errors page still mentions a 2 MiB limit in some cases. — [Data API revision history](https://developers.google.com/youtube/data/revision_history); [API errors](https://developers.google.com/youtube/data/reference/rest/v3/errors)

Comments
- **[YT-official]** `comments.insert` creates a reply to an existing comment; `commentThreads.insert` creates a top-level comment. — [Comments implementation guide](https://developers.google.com/youtube/v3/guides/implementation/comments)
- **[YT-official]** `comments.setModerationStatus` supports `heldForReview`, `published` and `rejected`; it must be authorised by the channel or video owner; rejected comments cannot be listed through the API; rejecting a comment hides its replies. — [comments.setModerationStatus](https://developers.google.com/youtube/data/reference/rest/v3/comments/setModerationStatus)
- No API method for pinning a comment appeared in the comments reference or in any search result. — [comments resource](https://developers.google.com/youtube/data/reference/rest/v3/comments)

Related video, A/B tests, community posts
- The Shorts "Related video" link is set in YouTube Studio; third-party tools state that the publishing API does not expose it, and a Chrome extension that bulk-sets it works through the Studio UI because "there's no public API for that field". — [Vizard help](https://help.vizard.ai/en/articles/13643189-can-i-add-a-link-to-my-long-form-youtube-video-when-publishing-shorts-via-vizard); [Related Video Linker extension](https://chromewebstore.google.com/detail/related-video-linker-for/iogkjhflmidfdpngdgjaokcnaaimipii); [clip-forge](https://clip-forge.io/blog/youtube-shorts-related-video-link-long-form)
- **[YT-official]** Native A/B testing ("Test & compare") is desktop-only in YouTube Studio, needs advanced features, tests up to three titles, thumbnails or combinations, and picks winners by watch-time share; it runs on public long-form videos, podcast episodes and live archives. — [YouTube Help, A/B test titles and thumbnails](https://support.google.com/youtube/answer/16391400?hl=en); [YouTube Blog, Made on YouTube 2025 Studio updates](https://blog.youtube/news-and-events/youtube-studio-made-on-youtube-2025/)
- **[YT-official]** Shorts are not eligible for A/B tests or for Dynamic Thumbnails. — [YouTube Help, Test and compare](https://support.google.com/youtube/answer/13861714?hl=en_ID); [YouTube Help, Dynamic Thumbnails](https://support.google.com/youtube/answer/18997321?hl=en)
- Third-party testers work by swapping thumbnails or titles on a schedule through the Data API rather than by calling the native test. — [Overseer OS](https://www.overseeros.com/blog/best-youtube-title-thumbnail-testing-tools)
- **[YT-official]** A `posts` resource (community posts) was added on 16 November 2026 with insert, list, update, delete and image upload methods; `posts.insert` publishes a text or image post immediately (no scheduling), costs 1 unit in a separate Post Uploads quota, and the resource is in a pilot limited to select launch partners with general availability planned for 2027. — [Data API revision history](https://developers.google.com/youtube/data/revision_history); [posts.insert](https://developers.google.com/youtube/data/reference/rest/v3/posts/insert); [API errors](https://developers.google.com/youtube/data/reference/rest/v3/errors)
- **[YT-official]** `videos.batchGetStats` (added 3 June 2026) returns statistics for up to 50 video IDs at 1 unit in its own bucket, default 10,000 units a day. — [Data API revision history](https://developers.google.com/youtube/data/revision_history); [API errors](https://developers.google.com/youtube/data/reference/rest/v3/errors)

Analytics API
- **[YT-official]** Revenue metrics such as `estimatedRevenue` require the scope `https://www.googleapis.com/auth/yt-analytics-monetary.readonly`; requesting them for a channel not in the Partner Program returns 403; the `currency` parameter defaults to USD. — [reports.query reference](https://developers.google.com/youtube/analytics/reference/reports/query); [Analytics metrics](https://developers.google.com/youtube/analytics/metrics)
- **[YT-official]** Retention curves: `dimensions=elapsedVideoTimeRatio` with `metrics=audienceWatchRatio,relativeRetentionPerformance`, filtered to exactly one video ID (no lists); returns 100 data points from 0.01 to 1.0; optional `audienceType` filter (ORGANIC, AD_INSTREAM, AD_INDISPLAY); `audienceWatchRatio` can exceed 1 when viewers rewatch. — [Channel reports](https://developers.google.com/youtube/analytics/channel_reports); [Sample requests](https://developers.google.com/youtube/analytics/sample-requests); [Analytics metrics](https://developers.google.com/youtube/analytics/metrics)
- **[YT-official]** `relativeRetentionPerformance` compares a video's retention with all YouTube videos of similar length. — [Analytics metrics](https://developers.google.com/youtube/analytics/metrics)
- **[YT-official]** `engagedViews` is a core metric; its definition was updated on 27 August 2026, and reports containing views gained an engaged-views column after the March 2025 change. — [Analytics revision history](https://developers.google.com/youtube/analytics/revision_history)
- **[YT-official]** Shorts-specific dimensions: `creatorContentType` (values include SHORTS, since 15 December 2022); traffic source `SHORTS` (viewer swiped from the previous Short); `SHORTS_CONTENT_LINKS` added 3 December 2026 for views from a related-video link in the Shorts player; playback location `SHORTS_FEED` added 6 November 2026. — [Analytics dimensions](https://developers.google.com/youtube/analytics/dimensions); [Analytics revision history](https://developers.google.com/youtube/analytics/revision_history)

Strikes, claims and monetization status
- **[YT-official]** `channels.auditDetails` exposes overall, Community Guidelines, copyright-strike and Content ID standing flags, but needs the `youtubepartner-channel-audit` scope used in MCN audits; the token is revoked once an audit decision is made or after two weeks, and the Content ID field always returns true. — [channels resource](https://developers.google.com/youtube/data/reference/rest/v3/channels)
- The channel resource's long-uploads status can show `disallowed` when the account is restricted, for example by a copyright or Community Guidelines strike. — [channels resource](https://developers.google.com/youtube/data/reference/rest/v3/channels)

### Inferences
- Feature-to-API map for the studio: automatable now = upload, schedule (`publishAt`), captions, playlists, Shorts thumbnail, AI disclosure flag, top-level comment, replies, hold or reject comments, stats, revenue, retention curve, traffic sources. Not automatable through official APIs = pin comment, related-video link, native A/B test, community posts (pilot only), strike and claim status.
- Quota budget: a fully dressed Short costs 1 upload-bucket unit plus about 500 general units (thumbnail 50 + captions 400 + playlist 50). With 10,000 general units a day, one project supports roughly 20 such Shorts a day; five channels at one to three Shorts a day fit in one project. Skipping caption upload (relying on automatic captions) drops the cost to about 100 units per Short.
- Because standing is not readable for ordinary channels, the practical health signals are indirect: revenue queries returning 403, a `disallowed` long-uploads status, `uploadLimitExceeded` errors, and sudden drops of Shorts-feed traffic in Analytics. Email alerts from YouTube remain the authoritative channel.
- A "pinned comment" feature has to be a top-level comment posted by the channel (which YouTube does not pin automatically) or a manual Studio step; the studio should not claim it pins comments.
- Running several Cloud projects to multiply quota for one studio would breach the Developer Policies; if more than 100 uploads a day are ever needed, the route is the audit and quota-extension form.

### Gaps
- The cost of `comments.insert` and `videos.update` could not be confirmed from search results (50 units each is the long-standing figure, unverified here).
- No documentation on video chapters through the API was surfaced. Chapters are conventionally created from timestamps in the description and are a long-form feature; no Shorts-relevant API was found.
- Whether the `status.containsSyntheticMedia` field has a dated revision-history entry was not confirmed (sources give March 2024 for the policy and 30 October 2024 for the field).
- No API field for YPP or monetization status of a channel or per-video "limited ads" status was found for ordinary (non-content-owner) accounts.
- One search summary noted a docs conflict saying `reports.query` now also requires the `youtube.readonly` scope; unverified.
- Analytics API quota limits were not researched.
- None of these Google pages could be opened; all API facts are from domain-restricted search summaries and should be re-checked in the live docs and the Cloud Console Quotas page.

## 4. Cross-posting the same vertical video to TikTok, Instagram Reels and Facebook Reels

### Takeaway
All three platforms have official posting APIs, but TikTok keeps every post private until the app passes an audit, and all three now carry an AI-disclosure flag in the API. Cross-posting must use a clean master file with no other platform's watermark, and direct payouts are weak for this studio: TikTok only pays on videos over one minute in a few countries, Facebook's programme is invite-only, and Instagram has no open revenue share.

### Cited Findings

TikTok Content Posting API
- **[Official]** All content posted by unaudited clients is restricted to private (SELF_ONLY) viewing; unaudited clients can serve up to 5 users in a 24-hour window, and those accounts must be set to private at the time of posting. — [TikTok Content Sharing Guidelines](https://developers.tiktok.com/docs/en/content-sharing-guidelines); [Direct Post reference](https://developers.tiktok.com/docs/en/content-posting-api-reference-direct-post)
- **[Official]** A per-creator daily cap applies to all clients, typically around 15 posts per day per creator account, shared across all API clients using Direct Post. — [TikTok Content Sharing Guidelines](https://developers.tiktok.com/docs/en/content-sharing-guidelines)
- **[Official]** Integrations must not superimpose brand names, logos, watermarks, promotional branding, links or promotional text on content shared to TikTok. — [TikTok Content Sharing Guidelines](https://developers.tiktok.com/docs/en/content-sharing-guidelines)
- **[Official]** The API has an `is_aigc` flag that marks a post as AI-generated and a `brand_content_toggle` for paid partnerships (Direct Post only). Placement of `is_aigc` inside `post_info` for video is reported by a third party. — [Photo post reference](https://developers.tiktok.com/docs/en/content-posting-api-reference-photo-post); [AdaptlyPost](https://adaptlypost.com/blog/tiktok-ai-generated-label)
- Audit review is reported to take several days to two weeks. — [AdaptlyPost](https://adaptlypost.com/blog/why-does-my-app-need-approval-post-tiktok)

Instagram (Graph API content publishing)
- **[Official]** Reels are published with the container flow: create a container with `media_type=REELS` and `video_url`, then `POST /{ig-user-id}/media_publish`. — [Instagram content publishing](https://developers.facebook.com/docs/instagram-platform/content-publishing/)
- **[Official]** The limit is 50 API-published posts per rolling 24 hours (one older Meta page still says 100), checkable through `GET /{ig-user-id}/content_publishing_limit`; containers are capped at 400 per rolling 24 hours. — [IG content publishing limit reference](https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/content_publishing_limit); [Instagram content publishing](https://developers.facebook.com/docs/instagram-platform/content-publishing/)
- **[Official]** Since a 22 June 2026 changelog entry, setting `is_ai_generated=true` on the media container applies the "AI info" label, and the flag can be read back on the media object. — [Instagram Platform changelog](https://developers.facebook.com/documentation/instagram-platform/changelog)

Facebook Reels API
- **[Official]** Reels are published to Facebook Pages only, through `POST /{page_id}/video_reels`, with a limit of 30 API-published Reels per 24-hour moving window. — [Reels Publishing API](https://developers.facebook.com/docs/video-api/guides/reels-publishing); [Metricool posting limits](https://help.metricool.com/daily-posting-limits-on-social-media-sh58j)

Watermark and originality penalties
- **[Official, 2021 onward]** Instagram said in February 2021 it would stop promoting Reels carrying another app's watermark; Adam Mosseri later clarified Instagram tries "not to recommend Reels with logos from other apps" while a creator's own logo is fine. — [Tubefilter, 10 Feb 2021](https://www.tubefilter.com/2021/02/10/instagram-reels-with-tiktok-watermark-less-discoverable/amp/); [Social Media Today](https://www.socialmediatoday.com/news/instagram-clarifies-that-including-your-own-logo-on-a-reel-is-ok/730852/)
- On 30 April 2026 Instagram extended its penalty: accounts that repost too much unoriginal, unenhanced content become ineligible for algorithmic recommendations. — [Tubefilter, 30 Apr 2026](https://tubefilter.com/2026/04/30/instagram-removes-algorithm-recommendations-repost-content-aggregator)
- YouTube has added a watermark to Shorts downloaded from Studio since August 2022 to discourage cross-posting of downloaded copies. — [TechCrunch, 18 Aug 2022](https://techcrunch.com/2022/08/18/youtube-shorts-will-start-adding-watermarks-to-discourage-cross-platform-sharing/amp/)
- TikTok can make an entire account temporarily ineligible for the For You feed if it repeatedly posts content that breaks For You feed standards. — [Yahoo Tech](https://www.yahoo.com/tech/tiktok-block-users-feed-repeatedly-155549425.html)

AI-content labelling rules
- **YouTube:** creators must disclose realistic altered or synthetic content; sources give March 2024 for introduction and 21 May 2025 for mandatory enforcement. YouTube has since moved to automatically detect and label significant photorealistic AI content whether or not the creator discloses it, with the label shown as an overlay on Shorts. — [Billo](https://billo.app/blog/ai-labeling/); [The Next Web](https://thenextweb.com/news/youtube-will-now-automatically-label-ai-generated-videos-whether-creators-disclose-them-or-not); [Music Business Worldwide](https://www.musicbusinessworldwide.com/youtube-will-now-automatically-detect-and-label-ai-videos/)
- One secondary blog dates the automatic-label announcement to 27 May 2026; unverified against a YouTube page. — [PaperEagle](https://papereagleai.com/news/youtube-automatic-ai-labels-disclosure.html)
- **TikTok:** requires disclosure of realistic AI-generated content, reads C2PA Content Credentials, and accepts the creator's own caption, watermark or sticker as a disclosure method. — [TikTok Community Guidelines, integrity and authenticity](https://www.tiktok.com/community-guidelines/integrity-authenticity/); [Billo](https://billo.app/blog/ai-labeling/)
- **Meta:** the "AI info" label is applied to realistic AI image, video or audio from C2PA signals or self-disclosure across Facebook, Instagram and Threads; fully AI-generated posts get a visible label, while AI-edited posts show it in the post menu. — [Billo](https://billo.app/blog/ai-labeling/); [Metricool](https://metricool.com/how-to-label-ai-content/)

Creator monetization thresholds
- **TikTok Creator Rewards Program:** 10,000 followers, 100,000 views in the last 30 days, age 18+, videos longer than one minute; reported as limited to the US, UK, France, Germany, Japan, South Korea and Brazil; reported payout roughly $0.40–$1.00 per 1,000 qualified views; one source says videos with watermarks are ineligible. — [TechCrunch, 11 Oct 2023](https://techcrunch.com/2023/10/11/tiktok-updates-effect-creator-rewards-lower-eligibility-requirements-new-payout-model-and-more); [Metricool](https://metricool.com/tiktok-creator-fund/); [ttcalculator.net](https://ttcalculator.net/learn/creator-rewards-program/)
- **Facebook Content Monetization:** reported as still invite-only in December 2026, paying on qualified views of public Reels, Stories, photos and text posts, with no published rate. — [Remuxe](https://remuxe.com/articles/facebook-content-monetization); [Creator Policy Log](https://creatorpolicylog.com/platforms/meta/)
- **Facebook Creator Fast Track (March 2026):** guaranteed monthly pay for three months plus immediate Content Monetization access for creators established elsewhere. Third-party reports give the bar as 20,000+ followers on Instagram, TikTok or YouTube and 30,000 video views in 60 days, with 15 eligible Reels on at least 10 days a month; US, Canada, UK and Australia. — [Meta Newsroom](https://about.fb.com/news/2026/03/creator-fast-track-grow-your-audience-earn-money-on-facebook/); [ClipSpeed](https://www.clipspeed.ai/blog/facebook-reels-monetization-2026.html)
- **Instagram:** no open revenue share for Reels; bonuses are limited-time and invite-only. One source reports a bar of 5 million views over three consecutive months, US and South Korea only. — [Creator Policy Log](https://creatorpolicylog.com/platforms/meta/)

### Inferences
- Publish every platform from the same clean render. Never download from one platform and re-upload to another, and keep the channel's own branding small enough that it cannot be mistaken for another app's logo.
- Set the AI flag on every platform from one internal "synthetic media" field: `status.containsSyntheticMedia` (YouTube), `is_aigc` (TikTok), `is_ai_generated` (Instagram). Automatic detection on YouTube means that an undisclosed AI video gets labelled anyway, so failing to disclose only adds risk.
- TikTok is the gating item: until the TikTok app audit passes, automated posts are private and capped at five users. Plan the audit early or route TikTok through an already audited scheduling vendor.
- Shorts under 60 seconds earn nothing from TikTok's rewards programme; cross-posting to TikTok is an audience play unless the studio also produces 60-second-plus cuts.
- Daily caps (TikTok about 15 per account, Instagram 50, Facebook 30) are far above this studio's needs.

### Gaps
- No explicit TikTok rule stating that another platform's watermark makes a video ineligible for the For You feed was found; only the developer guideline against adding watermarks and the general originality standards.
- Facebook Reels API parameters for AI labelling were not found.
- Meta and TikTok monetization thresholds come largely from third-party blogs; country lists and view bars should be checked on the platforms' own pages.
- Whether Instagram requires a professional account linked by Facebook Login for the AI label (one third-party claim) is unverified.
- TikTok's C2PA adoption date conflicts across sources (May 2024 versus January 2025).
- No `developers.tiktok.com` or `developers.facebook.com` page was opened.

## 5. Long-form strategy for Shorts-first channels, revenue per thousand views, and time to monetization

### Takeaway
Shorts earn roughly 3–14% of long-form revenue per thousand views (typically about $0.07–$0.20 per thousand engaged views against about $2–$19 for education and science long-form; all estimates from vendor datasets), and from 1 February 2027 new channels need 20 million Shorts views in 90 days or 8,000 long-form watch hours to join the ad-revenue tier. No study was found showing that compiling Shorts into long videos helps; compilations also sit close to YouTube's "mass-produced" enforcement line.

### Cited Findings

Partner Program thresholds (official)
- **[YT-official]** Current ad-revenue tier: 1,000 subscribers plus 4,000 qualified watch hours in 12 months or 10 million qualified Shorts views in 90 days. — [YouTube Help, YPP overview](https://support.google.com/youtube/answer/72851?rd=1)
- **[YT-official]** From 1 February 2027 new applicants need 1,000 subscribers plus 8,000 qualified watch hours in 365 days or 20 million qualified Shorts views in 90 days; existing partners are not removed. — [YouTube Help, Changes to the YPP](https://support.google.com/youtube/answer/12843009?hl=en); [YouTube Blog](https://blog.youtube/news-and-events/youtube-partner-program-updates-2027-new-opportunities-earn/); [Tubefilter, 10 Aug 2026](https://www.tubefilter.com/2026/08/10/youtube-partner-program-ad-eligibility-requirements-shorts/)
- **[YT-official]** From the same date, earning from the Shorts Creator Pool in a given month requires 10 million qualified Shorts views over the last 90 days; falling short does not remove a channel from the programme. — [YouTube Help, Shorts monetization policies](https://support.google.com/youtube/answer/12504220?hl=en); [Search Engine Journal](https://www.searchenginejournal.com/youtube-updates-partner-program-terms-shorts-payout-rules/585331/)
- **[YT-official]** New "active" definition: 1,000 qualified watch hours in 365 days, or 1 million qualified Shorts views in 90 days, or 2 long-form videos or 5 Shorts uploaded every 90 days; current partners must accept updated terms by 31 January 2027. — [YouTube Community post](https://support.google.com/youtube/thread/451804019/updates-to-the-youtube-partner-program-new-earning-opportunities-changes-to-eligibility?hl=en)
- **[YT-official]** The lower tier (fan funding and Shopping) stays at 500 subscribers, 3 public uploads in 90 days, and 3,000 watch hours in a year or 3 million Shorts views in 90 days. — [YouTube Help, expanded YPP](https://support.google.com/youtube/answer/13429240?amp=&hl=en)
- Watch hours and Shorts views are separate paths and never combine; Shorts watch time does not count toward long-form watch hours. — [Creator Policy Log](https://creatorpolicylog.com/guides/youtube-partner-program-changes-february-2027/)
- **[YT-official]** Shorts ad revenue is pooled monthly; creators get a share of the Creator Pool by their share of engaged views and keep 45% of their allocation, whether or not music was used. — [YouTube Help, Shorts monetization policies](https://support.google.com/youtube/answer/12504220?hl=en)

Revenue per thousand views (estimates)

| Metric | Range | Who and sample | Caveat |
|---|---|---|---|
| Shorts revenue per thousand, all niches | $0.02–$1.48; most niches $0.07–$0.20 | AIR Media-Tech, 274 channels, 13 niches, May 2025–May 2026, via the Analytics API — [AIR](https://air.io/en/air-data-findings/what-is-youtube-shorts-rpm-in-your-niche-in-2026) | Vendor; video-level findings rest on 17 channels |
| Shorts as share of long-form | 3–14% in almost every niche (music is the outlier at 41–60%) | Same — [AIR](https://air.io/en/air-data-findings/youtube-shorts-rpm-vs-long-form-how-much-do-shorts-earn-in-2026) | Shorts figure is per engaged view, so not strictly comparable |
| Education and science long-form | Median $10.22; middle half $2.31–$19.50; $14.97 (medium) to $18.23 (small channels) | AIR, 300 channels — [AIR](https://air.io/en/air-data-findings/youtube-monetization-statistics-2026) | Vendor |
| Education Shorts | $0.54–$1.44 implied | AIR extrapolation; its education sample had zero Shorts channels — [AIR](https://air.io/en/air-data-findings/youtube-shorts-rpm-vs-long-form-how-much-do-shorts-earn-in-2026) | Not measured |
| Gaming Shorts / Entertainment Shorts | $0.17 / $0.12 median | AIR — [AIR](https://air.io/en/air-data-findings/what-is-youtube-shorts-rpm-in-your-niche-in-2026) | Vendor |
| Generic Shorts vs long-form | $0.03–$0.10 vs $1–$30 | vidIQ, no niche breakdown — [vidIQ](https://vidiq.com/blog/post/youtube-shorts-monetization/) | Unsourced range |
| Education or how-to long-form | $2–$8 typical | Stan — [Stan](https://stan.store/blog/?p=4402) | Unsourced, well below AIR |
| Shorts, any length 10–60 s | About $0.06 | Galloway, April 2023 — [Digital Information World](https://www.digitalinformationworld.com/2023/04/paddy-galloway-decoded-youtube-shorts.html) | Early days of revenue sharing |

- AIR's break-even estimate: matching 1,000 long-form education views at $18 takes 12,500–33,000 Shorts views. — [AIR](https://air.io/en/air-data-findings/youtube-shorts-rpm-vs-long-form-how-much-do-shorts-earn-in-2026)
- In AIR's entertainment sample, irregular Shorts channels earned $559 a month against $2,979 for pure long-form channels. — [AIR](https://air.io/en/air-data-findings/what-is-youtube-shorts-rpm-in-your-niche-in-2026)
- Metricool 2026: despite long-form views rising 76% year on year, estimated ad revenue fell 55%, ad impressions 51% and monetized playbacks 59% in its sample. — [Metricool press release](https://metricool.com/press-release-youtube-study-2026/)

Does mixing or compiling help
- No study of Shorts compilations was found. The nearest evidence is Metricool (about five Shorts a month goes with 46% more views per long video; 35 or more goes with none) and Galloway (long-form converts more subscribers per view). — [Metricool newsletter](https://newsletter.metricool.com/p/still-trying-to-figure-out-youtube); [The Publish Press](https://news.thepublishpress.com/p/are-shorts-worth-it)
- YouTube promotes the opposite direction: a Short as a teaser that links to a long video through the related-video link. — [YouTube Blog](https://blog.youtube/creator-and-artist-stories/youtube-related-videos-traffic-guide/)

Time to monetization
- Self-reported sample of 76 Reddit creators: median about 6 months to 1,000 subscribers or monetization, middle half 2–12 months. Self-selected. — [YouMind](https://youmind.com/blog/how-many-videos-to-get-1000-subscribers-youtube-study)
- YouMind's modelled estimate for Shorts-heavy channels: median 13.3 months to first payout; in its 30-channel Shorts-heavy group at 1,000–1,300 subscribers, none was near 3 million or 10 million annual Shorts views. Modelled, Partner status unverified. — [YouMind](https://youmind.com/blog/youtube-rpm-by-country-and-first-month-earnings-at-1000-subscribers-study)
- vidIQ: of more than one million channels at the 1,000-subscriber mark, 89% get under 5,000 monthly views; reaching 1,000 subscribers does not mean the channel qualified. — [vidIQ](https://vidiq.com/blog/post/youtube-pay-1000-subscribers/)

### Inferences
- Arithmetic on the new rules (estimate): 20 million Shorts views in 90 days is about 222,000 engaged views a day per channel; the 10 million floor for Shorts payouts is about 111,000 a day. At $0.10–$0.20 per thousand, a channel sitting exactly at the 10 million floor earns roughly $1,000–$2,000 per 90 days. Five Shorts-only channels are therefore a slow and thin path to ad revenue.
- The 8,000-hour path is reachable only with long-form. For education, history and science niches, where long-form revenue per thousand is 50 to 150 times the Shorts figure in AIR's data, original long videos are where ad income comes from; Shorts are the discovery layer.
- A "compile the week's Shorts" long video is the cheapest long-form to automate but has no evidence behind it and resembles the repetitive, templated pattern the inauthentic-content policy targets. A safer automated long-form is a newly scripted 6–10 minute episode per topic, with Shorts cut from it and linked back by the related-video link.
- Plan on 6–14 months to first payout per channel as a rough, low-confidence range, and treat the lower 500-subscriber tier (3 million Shorts views in 90 days) as the first realistic milestone.

### Gaps
- No measured revenue per thousand for history, science or education Shorts exists in the sources found; the education Shorts figure is an extrapolation.
- No independent or audited time-to-monetization dataset was found, and none after the February 2027 threshold change.
- No Tubular or academic data on Shorts-to-long conversion rates was found; YouTube publishes none.
- The Digiday article comparing Shorts and long-form revenue was listed but its content was not retrieved.

## 6. Automations that carry policy or account risk

### Takeaway
The largest risk to this studio is not any single automation but the pattern: YouTube now terminates clusters of channels that share one AI template, and a termination on one channel extends to every channel the owner has. Fake engagement, sub4sub, repetitive automated comments, multi-project quota dodging and repeated re-uploads are explicitly prohibited or discouraged; VPN use has no documented policy consequence.

### Cited Findings

Mass production, multiple channels, upload volume
- **[YT-official, via secondary]** On 15 July 2025 YouTube renamed its "repetitious content" monetization rule "inauthentic content", covering mass-produced or repetitive material, including AI content made with generic templates without original insight, and repetitive content with low educational value. AI tooling itself is not the trigger. — [AIR policy timeline](https://air.io/en/monetization/youtube-monetization-policy-changes-2026-a-complete-dated-timeline); [LensPOV](https://lenspov.com/articles/youtube-ai-content-demonetization-2026)
- Review is at channel level: if the pattern is mass production, monetization can be removed from every video, and in serious cases the channel is removed. — [Umbrella Creators](https://umbrellacreators.com/blog/youtube-inauthentic-content-policy-edited-videos)
- January 2026: YouTube removed or gutted 16 of the 100 most-subscribed "AI slop" channels identified by Kapwing (about 4.7 billion lifetime views, 35 million subscribers); Tubefilter counted at least 18 deleted or hidden. A YouTube spokesperson said channels were terminated for spam policy breaches. — [Tubefilter, 29 Jan 2026](https://tubefilter.com/2026/01/29/youtube-ai-slop-channel-crackdown-bans/); [IBTimes UK](https://www.ibtimes.co.uk/youtube-cracks-down-ai-generated-content-1800213)
- Neal Mohan's January 2026 letter made reducing low-quality AI content a priority, building on existing spam and clickbait systems. — [Boing Boing, 28 Jan 2026](https://boingboing.net/2026/01/28/slop.html)
- A Google research paper describes a system (S-CTS) that terminated 50,000 clusters covering 130,000 channels in six months by detecting groups of accounts reusing the same AI-generated template and terminating whole clusters together. The figure comes from the paper as reported by one outlet, not from a YouTube announcement. — [Fstoppers](https://fstoppers.com/artificial-intelligence/how-google-machine-terminated-130000-ai-slop-youtube-channels-six-months-903645); [Outlook Respawn](https://respawn.outlookindia.com/gaming/gaming-news/google-ai-spam-system-terminated-130k-channels-in-six-months)
- Reporting in June 2026 says faceless human-made channels have been caught as collateral damage, and some creators now hire on-camera hosts. — [The Next Web, 15 Jun 2026](https://thenextweb.com/news/youtube-ai-slop-crackdown-faceless-creators-collateral-damage); [Digiday](https://digiday.com/media/youtubes-ai-slop-crackdown-has-creators-concerned-marketers-cheering/)
- Third-party guides say YouTube in July 2026 clarified inauthentic content into three categories: generic or repetitive content, unsatisfying content, and AI personas giving sensitive (health, legal, financial, political) advice while posing as human experts. — [AIR policy timeline](https://air.io/en/monetization/youtube-monetization-policy-changes-2026-a-complete-dated-timeline)
- Circumvention policy as described by guides: when one channel is terminated, the creator may not use, own or create other channels; existing and later channels are covered, and linked channels can be removed even if they posted nothing wrong. — [ChannelTerminated.com](https://channelterminated.com/reasons/circumvention/); [AIR](https://air.io/en/channel-protection/suspended-due-to-a-related-channel-why-one-youtube-suspension-takes-down-your-other-channels)
- **[YT-official]** Using multiple Google Cloud projects for the same service, or sharding, to get around quota is prohibited. — [Developer Policies guide](https://developers.google.com/youtube/terms/developer-policies-guide)
- High upload volume hits an unpublished per-channel cap (`uploadLimitExceeded`) that depends on region and channel history. — [postdaily.app](https://www.postdaily.app/blog/youtube-daily-upload-limit)
- **[YT-official]** Sherman: posting more is not penalised by the algorithm, but many low-quality clips can hurt. — [TechCrunch](https://techcrunch.com/2023/08/25/youtube-demystifies-the-shorts-algorithm-views-and-answers-other-creator-questions/)

Engagement automation
- **[YT-official]** The fake engagement policy bans anything that artificially increases views, likes, comments or other metrics by automated systems or by serving videos to unsuspecting viewers, and it names sub4sub as prohibited; asking viewers to subscribe, like or comment is allowed. — [YouTube Help, Fake engagement policy](https://support.google.com/youtube/answer/3399767?hl=en)
- **[YT-official]** Violations by someone the creator hired count as the creator's: any method that violates policy may lead to content removal or channel takedown. — [YouTube Help, Fake engagement policy](https://support.google.com/youtube/answer/3399767?hl=en)
- **[YT-official]** The spam policy covers large numbers of identical, untargeted or repetitive comments and applies to videos, descriptions, comments and every other feature. — [YouTube Help, Spam, deceptive practices and scams](https://support.google.com/youtube/answer/2801973)
- **[YT-official]** Enforcement: a warning, then strikes; three strikes in 90 days may end in termination, and a single severe case or a channel dedicated to violations can be terminated outright. — [YouTube Help, Spam, deceptive practices and scams](https://support.google.com/youtube/answer/2801973)
- Automated comment replies: secondary sources cite the API Developer Policies (section III.I.2) as requiring the user's prior specific and express consent for automated comment actions. Replies on the owner's own videos through the official API are described as permitted, while identical replies pasted across many comments, replying to every comment, or commenting on other people's videos are described as spam risks. — [CommentShark](https://www.commentshark.com/blog/youtube-comment-bot-tos-safe); [ReplyDial](https://replydial.com/blog/is-ai-reply-to-youtube-comments-allowed); [BetterSocials](https://bettersocials.ai/blog/can-youtube-flag-official-api-comment-bot-2026)

Re-uploads, traffic, VPN
- **[YT-official]** Deleting and re-uploading is "not a great strategy" (Sherman), and repeated re-uploads of the same Short could be treated as spam (summary of Ritchie, April 2024). — [TechCrunch](https://techcrunch.com/2023/08/25/youtube-demystifies-the-shorts-algorithm-views-and-answers-other-creator-questions/); [GoFaceless summary](https://www.gofaceless.ai/blog/should-you-delete-and-reupload-youtube-shorts)
- **[YT-official]** Invalid traffic leads to earnings being debited and can lead to monetization being disabled on any of the creator's accounts; publishers closed for invalid traffic are barred from further AdSense participation. — [YouTube Help, Invalid traffic](https://support.google.com/youtube/answer/10285842); [YouTube Help, AdSense disabled for invalid traffic](https://support.google.com/youtube/answer/14340193?hl=en)
- No Google or YouTube page was found stating that VPN or proxy use, or a location mismatch, by itself triggers an invalid-traffic flag or account action. — [YouTube Help, Invalid traffic](https://support.google.com/youtube/answer/10285842)

### Inferences
Risk register for the studio (inference from the findings above)

| Automation | Risk | Basis | Recommendation |
|---|---|---|---|
| Five channels from one shared template, voice, layout and prompt set | High | Cluster-level terminations of shared-template networks; channel-level inauthentic-content review | Distinct format, voice, visual identity, script structure and sourcing per channel; an originality auditor per video |
| Purchased views or subscribers, sub4sub, engagement pods | High, prohibited | Fake engagement policy | Never build |
| Mass commenting on other channels | High, prohibited | Spam policy | Never build |
| Auto-reply to every comment with templated text | Medium to high | Spam policy on repetitive comments | Reply selectively, with varied and specific text, on own videos only; rate-limit; keep a human-review or approval mode |
| Multiple Cloud projects to raise quota | High, prohibited | Developer Policies | One project; request an audit if more quota is needed |
| All channels under one Google account or one AdSense account | Medium (blast radius) | Circumvention policy applies to all of an owner's channels | Separate accounts do not evade the policy; the real mitigation is avoiding any strike-worthy content |
| Several Shorts a day on a new channel | Medium | Unpublished per-channel upload cap; mass-production pattern | Ramp slowly, at most one a day at first |
| Delete and re-upload underperformers | Medium | Staff statements | Do not automate; leave videos up |
| Undisclosed realistic AI content | Medium | Mandatory disclosure and automatic labelling | Always set the disclosure flag when applicable |
| AI "expert" personas on health, legal, finance or politics | High | July 2026 clarification (third-party report) | Keep study and career content clearly non-expert and sourced |
| VPN or proxy on the upload server | Unknown | No documented policy | Use a stable server location; do not rotate IPs |

- The study-and-career and everyday-science channels are the ones most exposed to the "sensitive advice" and "low educational value" language; they need fact sourcing and should not present a synthetic presenter as a human expert.
- "100% automated with no human in the loop" is itself the pattern the 2026 enforcement targets. A lightweight human approval step or a documented editorial layer per channel is a compliance feature, not a limitation.

### Gaps
- YouTube's own inauthentic-content and circumvention policy pages were not retrieved; wording is from third-party guides.
- The exact text of Developer Policies section III.I.2 on automated comment actions was not retrieved.
- No official statement on how many channels one person or one Google account may run, or on VPN use, was found.
- The 130,000-channel figure rests on one outlet's reading of a Google paper; YouTube has not confirmed it.
- Nothing was found on whether YouTube Studio's own AI reply suggestions are exposed through the API.

## 7. Other revenue a Shorts channel can automate or prepare for

### Takeaway
The realistic early revenue for a Shorts channel is the 500-subscriber tier (Shopping affiliate, Super Thanks, memberships), which stays unchanged in 2027 and can be reached with 3 million Shorts views in 90 days; none of these features was found to be controllable through the public Data API, so the studio can prepare for them but not fully automate them. Brand deals now run through "Creator Partnerships" (formerly BrandConnect), which requires Partner Program membership and no active strikes.

### Cited Findings
- **[YT-official]** On 25 March 2026 YouTube opened the Shopping affiliate programme to all Partner Program creators with at least 500 subscribers (previously 10,000); music and made-for-kids channels are excluded, and availability depends on country. — [YouTube Blog](https://blog.youtube/creator-and-artist-stories/youtube-shopping-expansion-500-subscribers/); [Metricool](https://metricool.com/youtube-shopping/)
- Sources disagree on the country list (26 for the affiliate programme in one, 14 as of September 2026 in another), and report that Amazon joined the programme for eligible US creators on 27 August 2026. — [CreatorBlade](https://creatorblade.com/blog/youtube-shopping-affiliate-2026-eligibility-countries)
- **[YT-official]** Super Thanks, channel memberships and Super Chat share one gate: 500 subscribers, 3 public uploads in 90 days, and 3,000 qualified long-form watch hours in 365 days or 3 million qualified Shorts views in 90 days; creators must be 18+, in an available country, and accept the Commerce Product Module. — [YouTube Help, How to earn money on YouTube](https://support.google.com/youtube/answer/72857?hl=en); [YouTube Help, expanded YPP](https://support.google.com/youtube/answer/13429240?amp=&hl=en)
- **[YT-official]** The February 2027 changes do not alter eligibility for fan funding, YouTube Creator Partnerships or YouTube Shopping. — [YouTube Community post](https://support.google.com/youtube/thread/451804019/updates-to-the-youtube-partner-program-new-earning-opportunities-changes-to-eligibility?hl=en)
- BrandConnect was folded into "Creator Partnerships" at YouTube's March 2026 NewFront and lives under Earn in Studio. Reported eligibility: 18+, in the Partner Program, in an available country, no active Community Guidelines strikes; the old 25,000-subscriber bar is reported gone. — [Creator Essentials](https://www.creatoressentials.com/glossary/youtube-creator-partnerships/); [Creaticalc](https://creaticalc.com/blog/youtube-creator-partnerships); [Wikipedia](https://en.wikipedia.org/wiki/YouTube_BrandConnect)
- One unverified source says the "Open Call" part is stricter (1,000–500,000 subscribers; US, UK and India) and may reject AI visuals. — [FacelessFuel](https://facelessfuel.com/youtube-creator-partnerships-requirements/)
- Since June 2026 any active Google Ads account in a Partner Program country can reportedly search for creators. — [PPC Land](https://ppc.land/brand-partner-access/)
- Links in Shorts descriptions and comments are reported as not clickable, which limits plain affiliate links on Shorts; the related-video link and Shopping product tags are the supported routes. — [clip-forge](https://clip-forge.io/blog/youtube-shorts-related-video-link-long-form)
- **[YT-official]** Tracks licensed through Creator Music can be used only in long-form videos, not in Shorts or live streams. — [YouTube Help, Creator Music FAQ](https://support.google.com/youtube/answer/11610609)
- Fan-funding revenue is visible to automation only through Analytics revenue metrics, which need the monetary scope and Partner Program membership. — [reports.query reference](https://developers.google.com/youtube/analytics/reference/reports/query)

### Inferences
- Preparation the studio can automate now: track each channel's progress to the 500-subscriber tier (subscribers, uploads in 90 days, engaged Shorts views in 90 days) from the Analytics API, and alert when a channel qualifies; keep strike-free standing, since Creator Partnerships requires it; build long videos with description links, where affiliate links do work.
- Product tagging, membership setup, Super Thanks settings and brand-deal responses appear to be Studio-only tasks; the plan should list them as manual steps triggered by an automated alert.
- Fictional micro-stories and strange-history channels have weak natural product fit; study-and-career and everyday-science have the clearest Shopping and affiliate fit (books, tools, courses), subject to the sensitive-advice caution in section 6.
- Because Open Call may reject AI visuals (single source), brand revenue for fully synthetic channels should be treated as uncertain.

### Gaps
- No evidence was found on whether the Data API exposes Shopping product tagging, memberships or Super Thanks configuration; none appeared in the API references surfaced, but absence was not confirmed.
- Nothing was found on licensing revenue (clip licensing, stock, syndication) for Shorts channels.
- No data on typical earnings from Super Thanks, memberships or Shopping affiliate for Shorts-only channels was found.
- The official Creator Partnerships help page was not retrieved; eligibility details are from third-party guides.
