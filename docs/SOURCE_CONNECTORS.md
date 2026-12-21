# Northstar v1.0 | Hiring signals and listings

LinkedIn hiring posts are the default entry point. Separate explicit requests and referrals from early indicators such as expansion or team growth. A hiring signal is never confirmation of a vacancy. Use the original link to check its date and availability. The public examples are static research from 14 December 2026. They do not count toward saved leads.

Search links open external sites on click, sending the displayed keywords and selected region. Board filters vary. Set the location on iimjobs. The app does not sign in to external services, crawl sites, send messages, monitor continuously or submit applications. Board searches still require user interaction. See the employer scanner below.

Paste a direct LinkedIn post or job, Naukri, Indeed or iimjobs URL with relevant text. Short links and tracking redirects are unsupported. Automatic classification is keyword based. Select the post type manually when needed. Source IDs prevent same-source duplicates. Cross-board reconciliation is pending. Unknown publication dates stay outside the 24 and 72 hour filters. Profile term highlights are exact substrings, not a match score.

After stopping the previous server with Ctrl+C run Northstar.cmd. The launcher backs up the existing database before revision 003 and reruns tests. GET and POST /api/v1/leads and PUT /api/v1/leads/{id} require the signed-in tenant. Saving a lead creates a private record. Changing stage never contacts anyone.

## Company jobs

The separate Python worker scans public employer job boards at startup and every six hours while the launcher is running. Manual requests are coalesced with a five-minute minimum between starts. The job scan never forwards candidate preferences to a provider. A successful full snapshot of the configured sources is atomically saved in .local/public-jobs.json. Last good rows persist when a provider fails. Check .local/discovery.log and the source panel for issues. Feed times and recorded job dates are stored in UTC.

The initial list in backend/northstar/discovery.py covers Greenhouse, Lever, Ashby and SmartRecruiters. India is selected from explicit country, city or location indicators. Global remote roles without Indian location evidence can be missed. Only listed public jobs are requested. No protected career pages or LinkedIn accounts are crawled. Company-hosted HTML outside these feeds is not monitored.

A job is current only if present on the latest successful board scan within 24 hours. A failed source, a missing job or an old snapshot requires rechecking. This does not test final application forms. Source-supplied application URLs take precedence. Some employers use a single listing page for details and applications. A manually researched list is clearly separate from scan totals.

Publication uses first_published on Greenhouse, publishedAt on Ashby (last publication), releasedDate on SmartRecruiters, and unknown on Lever. Updates, feed dates and first discovery never stand in for original publication. Same-board IDs and equal canonical URLs with compatible company, title and location are combined. Different requisition URLs stay separate even with similar titles.

## Signals

The author dropdown adds keywords only. It cannot authenticate a person's role. Local RSS or Atom files from authorised sources can be reviewed under Hiring signals. The browser checks up to 500 entries under 2 MB and shows matching excerpts without storing the file. Supported LinkedIn URLs can be copied to the review form. Dates from the file are not automatically attributed to the underlying post. No LinkedIn monitoring or mailbox subscription is running.

## Matching

Recomputed from the current profile for Company jobs. Weights in backend/northstar/matching.py are role 20, function 20, industry 15, years 15, location 10, compensation 10 and skills 10. No credit or penalty for criteria with missing evidence. Coverage is the assessed weight. Scores are normalised to that weight. A high match requires 80 points and 70 percent coverage. Skills count exact phrase hits up to three. Compensation recognises explicit LPA amounts only. The first years expression can refer to a specialism. The job board industry is an editorial tag. Treat scores as screening aids. Credentials and mandatory requirements need separate review.

## Northstar v1.0 | Employer expansion and alert review

The original 12 employer boards are joined by 10 additional targets, including three Workable boards. Workable uses its public accounts endpoint. Provider errors are visible in Source status. New entries are India-filtered. Workable creation timestamps never establish publication.

Job alerts is private. The initial cleaned JSON batch is bound at startup only if one pre-existing account matches the private original profile. If the checks fail the batch stays unassigned. Further .eml files in the per-profile folder are read when the user opens or refreshes Job alerts. Email subject, sender and links are filtered, but this does not authenticate senders or confirm vacancies. The importer handles supported HTML messages. It never signs into Gmail or polls it. A board URL and source ID identify repeats. Signals and alerts stay separate from public ATS totals. Alerts use text cues, not the full job description score.

Optional public post discovery accepts one Google Alerts Atom feed per account. Enter the full HTTPS alerts feed address under Job alerts. The worker checks each configured feed approximately every six hours. Only supported LinkedIn post links enter the results. It does not access LinkedIn sessions, verify author identities, or promise complete coverage. Direct employer feeds and the optional feed require internet access. The timestamp is the alert date. Disconnection retains past results.
