# Northstar feed reader 1.1.0

Load this folder as an unpacked extension in Chrome (Manage extensions → Developer mode → Load unpacked). For upgrades use Reload on the reader card. Refresh both existing tabs. Keep one signed-in Northstar board at http://127.0.0.1:8102/ in the same Chrome profile as LinkedIn.

While you browse the LinkedIn feed, posts or content search, the reader screens visible English-language posts for hiring intent and operations or CX leadership. Healthcare gets additional weight. Northstar checks location wording, recency, job-seeker and closure signals, dismissals and duplicates. A match is a review lead, not a verified vacancy. Relative ages are estimated conservatively. Some layouts lack dates, text or links.

If prompted, choose the LinkedIn post menu, Copy link to post, then View post in the confirmation. Expand truncated text. The reader will use the original post address. It never reads the clipboard or cookies, navigates, applies or sends outreach. Candidate text (up to 5000 characters), the post URL and estimated time go to the local board, where saved leads may sync to your connected workbook. There is no persistent extension queue. Keep the post visible during retries. A saved result requires a board confirmation. Check Discovery → LinkedIn posts → Refresh saved posts. Use Add post for manual review.

This browser feature stops when Chrome closes. It is separate from scheduled public searches. Disable or remove it via Manage extensions. For regression checks run node tests/feed_reader.cjs from the project root.
