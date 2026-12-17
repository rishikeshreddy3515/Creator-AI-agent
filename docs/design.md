# design.md: Pages and structure only

No visual style here: no colors, fonts, spacing or imagery. Only pages, what each page holds, and how they connect. Hand this to the design engine.

## Global
- Signed-out: Landing, Sign up, Log in.
- Signed-in shell: persistent navigation with **Topics**, **Trends**, **Performance**, **Brand deals**, **Reports**, **Profile**; a notifications entry; account menu.
- Every list has an empty state that says what to do next, and an error state that says what failed and how to retry.

## 1. Landing
Sections: what it does (one line), how it works (persona, scan, score, pick), the two features, call to action to sign up.

## 2. Sign up / Log in
Fields: email, password. Links: forgot password, switch between sign up and log in.

## 3. Onboarding (persona)
One question per step with progress indicator. Questions cover: niche, audience, tone, goal (money, fame, growth, other), platforms, languages, topics to avoid. Final step: persona summary the creator can edit, then confirm.

## 4. Topics (home after login)
- Header: last updated time, agent status (running / paused), refresh.
- First block: top 10 topics, ready to shoot. Each item: title, hook, why it fits you, score out of 10, source trend count, format, actions Accept, Reject, Save.
- Second block: full ranked list of all scored ideas, highest to lowest score, paged. No score cutoff; the score is shown on every item.
- Filters: platform, format, score range. Sort toggle: score high to low (default) or newest.

## 5. Topic detail
Title, angle, hook, outline, score breakdown (relevance, virality, goal fit, novelty, feasibility), source videos with platform, views, age in days, and link. Actions: Accept, Reject, Mark as posted.

## 6. Trends
Table/grid of viral items from the last 6 days: platform, title, creator, views, engagement, age, region. Filters: platform, region, niche, days (max 6). Select an item to see detail and create an idea from it.

## 7. Performance
- List of accepted/posted drafts with status.
- Log result form: posted link, views, likes, comments, shares, watch time.
- Summary: what formats/topics worked, trend over time.

## 8. Brand deals
- List: brand, agency, price, GST, due date, status; filters by status; "due soon" and "overdue" groupings.
- Create/edit deal form: brand (pick or add), agency name and number, deal price, GST percent and computed GST, total, payment terms (preset or number of days), invoice date, due date (computed, editable), notes.
- Deal detail: summary, reminder schedule for creator and brand (edit), payment history, add payment, status change.

## 9. Brands
List of brands with contact, agency, total deals and revenue. Add/edit brand.

## 10. Reports
Revenue by month and quarter, best period and what drove it (brand, deal size, category), dips, year view for planning. Export option.

## 11. Profile and settings
Persona (edit/re-run questions), goal, platforms, email notification timing, account, sign out.

## 12. Notifications
List of reminders and agent events: new drafts ready, payment due soon, payment overdue. Mark read.

## Key flows
1. Sign up, onboarding, first topics ready, accept a topic, mark posted, log result.
2. Add brand deal, set terms in days, reminders scheduled, payment received, deal marked paid.
3. Open reports, find best quarter, see the dips to plan around.
