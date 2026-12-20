# Category Optimization & SEO Implementation Plan — mrkhareji.ir (Site 1)

> **Status: PROPOSED — No changes authorized or executed.**
>
> Source: `categories/site_1_categories.json` (exported 2026-12-05)  
> Website: https://mrkhareji.ir  
> Scope: WooCommerce product categories, product assignments, navigation, URLs and SEO.

---

# 1. Executive summary

The objective is to reorganize the WooCommerce category structure to improve:

- Customer navigation and product discovery.
- Search engine crawlability and indexation.
- Category relevance for Persian search queries.
- Internal linking and breadcrumb consistency.
- Product classification and filtering.
- Long-term scalability as the store inventory grows.

The existing taxonomy has duplicate trees, misleading names, inconsistent hierarchy, unnecessary product assignments and empty category pages.

The proposed changes retain the existing category IDs wherever possible, avoiding unnecessary recreation of existing categories.

| Metric | Current | Proposed |
|---|---:|---:|
| Categories | 121 | Approximately 103 |
| Main departments | 8 + duplicate/general roots | 8 |
| Maximum hierarchy depth | 3 | 3 |
| Products | 163 | 163 |
| Products assigned to 2+ categories | 137 (84%) | One primary leaf category by default |
| Empty categories | 80 | Reviewed individually |
| Category descriptions | 0 of 121 | Unique descriptions for priority categories |
| Duplicate Iranian-products tree | Present | Removed |

Category counts are estimates based on the existing export. Final counts must be calculated from a fresh export before implementation.

**Main principles:**

1. One clear shopping intention per category.
2. One primary leaf category per product.
3. Secondary category assignments are permitted only when they genuinely improve product discovery.
4. No unnecessary category creation or retention.
5. Existing valuable URLs must be preserved or redirected.
6. Customer-facing navigation must be designed independently of technical taxonomy where appropriate.

---

# 2. Problems identified

## 2.1 Duplicate category structures

The `محصولات ایرانی` tree (548) recreates categories already present in the main taxonomy.

Its children include:

- استحمام
- خانه
- خانواده
- مراقبت مو
- مراقبت پوست

These categories have zero products and duplicate existing shopping destinations.

**Action:** Delete the duplicate tree after confirming that no products, menu links, external references or other dependencies rely on it.

## 2.2 Duplicate and inconsistent categories

Identified examples:

| Existing categories | Problem | Proposed solution |
|---|---|---|
| استحمام (547, 549) | Duplicate | Retain 547 |
| مراقبت پوست (538, 628) | Duplicate | Retain 538 |
| مراقبت مو (545, 629) | Duplicate | Retain 545 |
| خانه / بهداشت خانه | Duplicate concepts | Retain and rename 553 |
| خانواده / بهداشت خانواده | Duplicate concepts | Retain 550 |
| مراقبتی پوست (539) | Incorrect category name | Rename to مراقبت صورت |
| بدون دسته‌بندی (15, 578) | Duplicate uncategorized categories | Retain 15 |

## 2.3 Incorrect category names

The following categories do not accurately represent their products:

| ID | Current name | Proposed name |
|---|---|---|
| 617 | کنسروجات | مواد اولیه آشپزی |
| 616 | کمپوت و روغن | کنسرو و کمپوت |
| 558 | بیسکویت کودک | Delete after moving its products |
| 557 | بهداشتی و شوینده | Delete after verifying assignments |
| 587 | زیتون | Merge into روغن خوراکی |
| 644 | سایر قهوه‌های فوری | قهوه فوری |
| 672 | سایر سس‌ها | سس |
| 579 | دهانشوی | دهانشویه |
| 627 | مایع دستشویی | Keep name; correct slug and parent |
| 632 | مکمل ظرفشویی | Keep name; correct slug |

Category names must describe the actual products rather than broad or misleading product concepts.

## 2.4 Excessive product assignments

137 of 163 products currently belong to multiple categories.

This causes:
- Confusing category counts.
- Duplicate product appearances.
- Less predictable browsing.
- Difficult category maintenance.
- Unnecessary parent and sibling assignments.

The solution is not to enforce exactly one category in every possible situation.

Instead, each product should have:

- One primary leaf category.
- Optional secondary leaf categories when there is a legitimate additional shopping intention.
- Relevant product tags and attributes for other classifications.

Parent category assignments should not be added merely to inflate category counts. Parent archive pages should obtain their products through the hierarchy where the WooCommerce configuration supports it.

## 2.5 Poor category distribution

Food-related categories are scattered across the root level.

Examples:

- قهوه ترک
- قهوه اسپرسو
- شکلات
- شکلات تلخ
- تافی و آبنبات
- بیسکویت و ویفر
- ماکارونی و نودل
- فلفل
- کمپوت و روغن
- معجون

These should be organized under a coherent food department.

## 2.6 Empty category pages

80 categories currently have no products.

Empty categories are not automatically bad. Some represent legitimate future inventory.

However:

- Empty categories should not appear as prominent shopping destinations.
- Empty categories should not automatically be indexed.
- Categories without a realistic future purpose should be deleted.
- Categories planned for future inventory may remain hidden until stocked.

## 2.7 Incorrect slugs

Examples:

- `مراقبت-پوست-2`
- `شکلات-2`
- `بهداشت-شخصی` for مایع دستشویی
- `جرم-گیر-ظرفشویی` for مکمل ظرفشویی

Correct these only after documenting the existing URLs and preparing appropriate redirects.

---

# 3. Proposed final category structure

The final structure contains eight main departments.

Category IDs refer to existing WordPress categories. New categories will receive IDs generated by WordPress.

Product counts represent current direct assignments from the export, not guaranteed final counts.

## 3.1 مواد غذایی (541)

- صبحانه (NEW)
  - حلواشکری (472)
  - شکلات صبحانه (485)
  - عسل (415)
  - غلات صبحانه (418)
  - مربا (455)
  - کورن فلکس (618)
- آدامس (542)
- ادویه و چاشنی (544)
- بیسکویت، کیک و ویفر (559)
- تنقلات (568)
  - بار و تنقلات مغذی (671)
- روغن خوراکی (585)
- سس (672)
- شکلات و آبنبات (601)
  - شکلات تلخ (667)
- قهوه (611)
  - قهوه اسپرسو (670)
  - قهوه ترک (612)
  - قهوه فوری (644)
- ماکارونی و نودل (626)
- معجون (631)
- مواد اولیه آشپزی (617)
- نوشیدنی (639)
  - نوشیدنی غیر لبنی (640)
- پاستیل (561)
- چای (573)
- کنسرو و کمپوت (616)

## 3.2 محصولات کودک (555)

- بهداشت کودک (556)
  - پوشک بچه (567)
- غذای کودک (609)
  - سرلاک و پوره (595)
- شامپو بچه (597)
- شوینده کودک (602)
- شیر خشک (603)

**Removed:** بیسکویت کودک (558). Its current products are corn flakes and should be assigned to کورن فلکس (618). A dedicated baby-snacks category can be created later if actual inventory justifies it.

## 3.3 مراقبت پوست (538)

- مراقبت بدن (582)
  - روغن بدن (583)
  - لوسیون بدن (621)
  - وازلین (641)
- مراقبت صورت (539)
  - آبرسان پوست (540)
  - آرایش پاک کن (543)
  - ماسک صورت (623)
  - کرم ضدآفتاب (608)
  - کرم مرطوب کننده (614)

## 3.4 مراقبت مو (545)

- اسپری مو (546)
- روغن مو (584)
- سرم مو (596)
- شامپو خشک (599)
- شامپو مو (600)
- ماسک مو (624)
- نرم کننده مو (637)
- واکس مو (642)
- ژل مو (591)
- کرم مو (615)

## 3.5 لوازم استحمام (547)

- شامپو بدن (598)
- صابون (605)

## 3.6 بهداشت دهان و دندان (554)

- خمیردندان (576)
- دهانشویه (579)
- مسواک (630)
- نخ دندان (635)

## 3.7 بهداشت خانواده (550)

- بهداشت شخصی (NEW)
  - مایع دستشویی (627)
- بهداشت آقایان (551)
  - تیغ و یدک اصلاح (570)
  - رنگ مو مردانه (581)
  - ضد تعریق مردانه (607)
  - ژل و فوم اصلاح (593)
- بهداشت بانوان (552)
  - تیغ اصلاح بانوان (569)
  - رنگ مو بانوان (580)
  - ضد تعریق بانوان (606)
  - لوازم آرایشی (620)
  - موبر (633)
  - نوار بهداشتی (638)
  - ژل شست و شوی بانوان (588)
- بهداشت زناشویی (586)
  - ژل و اسپری (592)
  - کاندوم (613)

The new personal hygiene parent provides a more appropriate destination for hand soap than household cleaning.

## 3.8 نظافت خانه (553)

- لکه‌بر سطوح (563)
- محصولات ظرفشویی (589)
  - قرص ماشین ظرفشویی (610)
  - مکمل ظرفشویی (632)
  - ژل ماشین ظرفشویی (590)
- محصولات لباسشویی (564)
  - جرم گیر لباسشویی (571)
  - لکه بر لباس (619)
  - مایع لباسشویی (594)
  - نرم کننده لباس (636)
  - پودر صابون (565)
  - پودر لباسشویی (566)
- پاک کننده سطوح (562)
  - شیشه پاکن (604)
  - لوله بازکن (622)

**Removed:** The second uncategorized category (578) and duplicate Iranian-products tree.

**Retained:** بدون دسته‌بندی (15), as the default system category, hidden from customer-facing navigation.

---

# 4. Change log and implementation operations

All operations must use existing category IDs where possible.

`merge` means move products to the destination first, verify the result, then delete the source.

`reparent` means change the category parent without creating a duplicate category.

`rename` means update the display name only.

`slug` means change the URL slug and implement the required redirect.

| ID | Current name | Proposed name | Action | Destination / reason |
|---|---|---|---|---|
| 560 | بیسکویت و ویفر | — | Merge | 559 بیسکویت، کیک و ویفر |
| 655 | تافی و آبنبات | — | Delete | Duplicate of 601 |
| 669 | شکلات | — | Delete | Duplicate of 601 |
| 648 | شکلات صبحانه و کرم بیسکویت | — | Merge | 485 شکلات صبحانه |
| 647 | فلفل | — | Merge | 544 ادویه و چاشنی |
| 671 | انواع بار و تنقلات مغذی | بار و تنقلات مغذی | Rename + reparent | 568 تنقلات |
| 667 | شکلات تلخ | شکلات تلخ | Reparent | 601 شکلات و آبنبات |
| 472 | حلواشکری | حلواشکری | Reparent | New صبحانه |
| 485 | شکلات صبحانه | شکلات صبحانه | Reparent | New صبحانه |
| 415 | عسل | عسل | Reparent | New صبحانه |
| 418 | غلات صبحانه | غلات صبحانه | Reparent | New صبحانه |
| 455 | مربا | مربا | Reparent | New صبحانه |
| 618 | کورن فلکس | کورن فلکس | Reparent | New صبحانه |
| 595 | سرلاک و پوره | سرلاک و پوره | Reparent | 609 غذای کودک |
| 670 | قهوه اسپرسو | قهوه اسپرسو | Reparent | 611 قهوه |
| 612 | قهوه ترک | قهوه ترک | Reparent | 611 قهوه |
| 644 | سایر قهوه‌های فوری | قهوه فوری | Rename + slug + reparent | 611 قهوه |
| 559 | بیسکویت و کیک | بیسکویت، کیک و ویفر | Rename | Includes wafer products |
| 585 | روغن ها | روغن خوراکی | Rename + slug | Food category |
| 587 | زیتون | — | Merge | 585 روغن خوراکی |
| 672 | سایر سس‌ها | سس | Rename + slug | مواد غذایی |
| 625 | ماکارونی | — | Merge | 626 ماکارونی و نودل |
| 626 | ماکارونی و نودل | ماکارونی و نودل | Reparent | مواد غذایی |
| 631 | معجون | معجون | Reparent | مواد غذایی |
| 617 | کنسروجات | مواد اولیه آشپزی | Rename + slug | مواد غذایی |
| 616 | کمپوت و روغن | کنسرو و کمپوت | Rename + slug | مواد غذایی |
| 567 | پوشک بچه | پوشک بچه | Reparent | 556 بهداشت کودک |
| 558 | بیسکویت کودک | — | Delete after product moves | Corn flakes move to 618 |
| 609 | غذای مادر و کودک | غذای کودک | Rename + reparent | 555 محصولات کودک |
| 538 | مراقبت پوست | مراقبت پوست | Slug | Replace duplicate slug |
| 651 | کرم آبرسان و مرطوب کننده | — | Merge | 614 کرم مرطوب کننده |
| 543 | آرایش پاک کن | آرایش پاک کن | Reparent | 539 مراقبت صورت |
| 608 | ضدآفتاب | کرم ضدآفتاب | Rename | 539 مراقبت صورت |
| 539 | مراقبتی پوست | مراقبت صورت | Rename + slug | 538 مراقبت پوست |
| 600 | شامپو مو | شامپو مو | Reparent | 545 مراقبت مو |
| 637 | نرم کننده مو | نرم کننده مو | Reparent | 545 مراقبت مو |
| 547 | استحمام | لوازم استحمام | Rename | Keep existing slug |
| 579 | دهانشوی | دهانشویه | Rename | Correct spelling |
| 557 | بهداشتی و شوینده | — | Delete after assignment audit | Duplicate assignments |
| 577 | خوشبو کننده | — | Delete | Empty and redundant |
| 586 | زناشویی | بهداشت زناشویی | Rename + reparent | 550 بهداشت خانواده |
| 572 | جرمگیر | — | Merge | 562 پاک کننده سطوح |
| 649 | شوینده ظروف | — | Merge | 589 محصولات ظرفشویی |
| 553 | بهداشت خانه | نظافت خانه | Rename | Main household department |
| 632 | مکمل ظرفشویی | مکمل ظرفشویی | Slug | Correct existing incorrect slug |
| 594 | ژل و مایع لباسشویی | مایع لباسشویی | Rename + slug | 564 محصولات لباسشویی |
| 563 | پاک کننده و لکه بر | لکه‌بر سطوح | Rename | Distinguish from laundry stain remover |
| 627 | مایع دستشویی | مایع دستشویی | Slug + reparent | New بهداشت شخصی |
| 562 | پاک کننده سطوح | پاک کننده سطوح | Reparent | 553 نظافت خانه |
| 578 | دسته-بندی-نشده | — | Delete | Duplicate uncategorized category |
| 548 | محصولات ایرانی | — | Delete | Duplicate tree |
| 549 | استحمام | — | Delete | Duplicate child |
| 574 | خانه | — | Delete | Duplicate child |
| 575 | خانواده | — | Delete | Duplicate child |
| 629 | مراقبت مو | — | Delete | Duplicate child |
| 628 | مراقبت پوست | — | Delete | Duplicate child |
| 604 | شیشه پاکن | شیشه پاکن | Reparent | 562 پاک کننده سطوح |
| 622 | لوله بازکن | لوله بازکن | Reparent | 562 پاک کننده سطوح |

## 4.1 New categories

Two new categories are required:

| New category | Parent | Purpose |
|---|---|---|
| صبحانه | 541 مواد غذایی | Organize breakfast products |
| بهداشت شخصی | 550 بهداشت خانواده | Provide a correct destination for hand soap and future personal hygiene products |

New category IDs must be retrieved after creation.

## 4.2 Product moves

Product moves must be additive: assign the destination first, verify the assignment, then remove the incorrect source assignment.

| Source | Products | Destination |
|---|---|---|
| 616 کمپوت و روغن | 3 × معجون | 631 معجون |
| 616 | 4 × روغن (3 زیتون + 1 ذرت) | 585 روغن خوراکی |
| 616 | 1 × ماکارونی | 626 ماکارونی و نودل |
| 616 | 5 × مواد اولیه (2 عصاره + بکینگ پودر + وانیل + خمیرمایه) | 617 مواد اولیه آشپزی |
| 616 | 1 × شیرعسل | Pending individual product review |
| 616 | 1 × کمپوت آناناس | Remains in 616 |
| 558 بیسکویت کودک | 2 × کورن فلکس | 618 کورن فلکس |
| 587 زیتون | 1 × روغن زیتون | 585 روغن خوراکی |
| 625 ماکارونی | 1 × ماکارونی | 626 ماکارونی و نودل |
| 648 شکلات صبحانه و کرم بیسکویت | 1 × نوتلا | 485 شکلات صبحانه |

The شیرعسل product must not be assigned based on assumptions. Inspect its actual product description and packaging before selecting the destination.

---

# 5. Phase 2 — Product assignment cleanup

This phase is separate from the structural category changes.

## 5.1 Current distribution

| Category assignments per product | Products |
|---|---:|
| Exactly 1 | 26 |
| 2 | 78 |
| 3 | 42 |
| 4 | 15 |
| 6 | 2 |
| Total | 163 |

## 5.2 New classification rules

Every product must have one primary leaf category.

Additional category assignments are allowed only if they provide a legitimate alternative browsing path.

Examples:

| Product | Primary category | Secondary category |
|---|---|---|
| Corn flakes | کورن فلکس | None by default |
| Baby puree | سرلاک و پوره | None by default |
| Dishwasher gel | ژل ماشین ظرفشویی | None by default |
| Olive oil | روغن خوراکی | None by default |
| Nutella | شکلات صبحانه | None by default |
| Men's deodorant | ضد تعریق مردانه | None by default |

Products should not remain assigned to their ancestors simply because those categories exist.

However, if the WooCommerce theme or navigation requires parent assignments, verify archive behavior before removing them.

## 5.3 Required individual product audit

Before changing assignments, generate a report containing:

- Product ID.
- Product name.
- Current category IDs.
- Current category names.
- Proposed primary category.
- Proposed secondary categories, if applicable.
- Reason for every change.
- Unresolved classification issues.

Do not classify products based exclusively on category names. Use product names, descriptions, brands and actual product contents.

## 5.4 Phase 2 acceptance criteria

- All 163 products remain intact.
- Every published product has a valid primary category.
- No product is assigned to an unrelated category.
- Legitimate secondary assignments are preserved.
- No category changes result in orphaned products.
- Product archive listings remain functional.

---

# 6. SEO implementation plan

## 6.1 Category titles and metadata

Every important category should have a unique Persian SEO title and meta description.

Examples of recommended titles:

| Category | Suggested SEO title |
|---|---|
| مواد غذایی | خرید مواد غذایی و خوراکی با قیمت مناسب |
| صبحانه | خرید محصولات صبحانه؛ عسل، مربا و غلات |
| قهوه | خرید قهوه ترک، اسپرسو و قهوه فوری |
| شکلات و آبنبات | خرید انواع شکلات و آبنبات |
| مراقبت پوست | خرید محصولات مراقبت پوست و صورت |
| مراقبت مو | خرید محصولات مراقبت و تقویت مو |
| محصولات کودک | خرید محصولات کودک و لوازم بهداشتی |
| بهداشت دهان و دندان | خرید محصولات بهداشت دهان و دندان |
| نظافت خانه | خرید شوینده و محصولات نظافت خانه |

These are initial suggestions. Final metadata must reflect actual inventory, search intent and keyword research.

Avoid generating identical templates for every category.

## 6.2 Category descriptions

Descriptions should help customers understand what they can buy.

Priority categories:

1. مواد غذایی
2. صبحانه
3. قهوه
4. شکلات و آبنبات
5. تنقلات
6. محصولات کودک
7. مراقبت پوست
8. مراقبت مو
9. بهداشت خانواده
10. نظافت خانه

Recommended description structure:

- A short introduction explaining the category.
- What product types are available.
- Links to relevant subcategories.
- Useful purchasing advice when appropriate.
- Relevant brand or product information when supported by inventory.

Do not enforce a fixed 150–300-word requirement.

A short, useful description is better than an unnecessarily long SEO paragraph.

Descriptions must be unique, natural Persian and free from keyword stuffing.

## 6.3 Category URL preservation

Before changing any category:

1. Export its current URL.
2. Export its current parent.
3. Export its existing slug.
4. Determine its actual public URL using WordPress.
5. Determine its new public URL.
6. Generate a direct 301 redirect if the URL changes.

Do not assume the website's permalink structure from category names.

The examples below are illustrative and must be verified against actual WordPress URLs.

| Old URL example | New URL example |
|---|---|
| `/product-category/عسل/` | `/product-category/مواد-غذایی/صبحانه/عسل/` |
| `/product-category/غلات-صبحانه/` | `/product-category/مواد-غذایی/صبحانه/غلات-صبحانه/` |
| `/product-category/مربا/` | `/product-category/مواد-غذایی/صبحانه/مربا/` |
| `/product-category/حلواشکری/` | `/product-category/مواد-غذایی/صبحانه/حلواشکری/` |
| `/product-category/شکلات-صبحانه/` | `/product-category/مواد-غذایی/صبحانه/شکلات-صبحانه/` |
| `/product-category/مراقبت-پوست-2/` | `/product-category/مراقبت-پوست/` |
| `/product-category/مراقبت-پوست-2/مراقبتی-پوست/` | `/product-category/مراقبت-پوست/مراقبت-صورت/` |
| `/product-category/بهداشت-خانه/پاک-کننده-سطوح/` | `/product-category/نظافت-خانه/پاک-کننده-سطوح/` |

The actual mapping must be generated from the live site.

## 6.4 Google Search Console audit

Before deleting or redirecting categories, retrieve available Search Console information.

For each existing category URL, collect:

- Clicks.
- Impressions.
- Average position.
- Search queries.
- Indexation status.
- Available backlink information.

Classify URLs into:

1. Valuable pages to preserve.
2. Pages to consolidate through 301 redirects.
3. Pages with no meaningful SEO value.
4. Pages requiring additional investigation.

Do not delete or redirect a category with existing search value without reviewing its destination and relevance.

## 6.5 Canonicals and sitemap

After implementation:

- Verify self-referencing canonical URLs on indexable category pages.
- Remove deleted category URLs from the XML sitemap.
- Ensure new category URLs are included where appropriate.
- Update internal links.
- Update breadcrumbs.
- Verify that redirected URLs do not remain in internal navigation.
- Check for redirect chains and redirect loops.

## 6.6 Empty categories and indexation

Apply the following policy:

| Category condition | Navigation | Indexation |
|---|---|---|
| Has products and useful content | Visible | Index |
| Has products but little content | Visible | Review content |
| Empty but planned for future inventory | Hidden | Noindex |
| Empty and unnecessary | Delete | Redirect if appropriate |
| Duplicate category | Remove | Redirect or consolidate |

Do not blindly noindex every category with a low product count. A category with one product can still be useful if it satisfies a distinct search intent.

## 6.7 Faceted navigation

Review WooCommerce filters and their URL behavior.

Prevent unnecessary combinations of:

- Price.
- Brand.
- Attributes.
- Product availability.
- Sorting.
- Other filters.

from generating large numbers of indexable duplicate or low-value URLs.

Keep useful category landing pages indexable while controlling unnecessary filter combinations.

---

# 7. Customer experience and navigation

The WordPress category hierarchy and the customer-facing menu do not need to be identical.

The objective is to help customers find products quickly without exposing the entire technical taxonomy.

## 7.1 Main navigation

Recommended main menu:

1. مواد غذایی
2. محصولات کودک
3. مراقبت پوست
4. مراقبت مو
5. لوازم استحمام
6. بهداشت دهان و دندان
7. بهداشت خانواده
8. نظافت خانه

## 7.2 Category landing pages

Important parent categories should provide:

- A clear category title.
- A short introduction.
- Links to important subcategories.
- Product listings.
- Relevant product filters.
- Sorting options.
- Breadcrumb navigation.

For example, the قهوه landing page should make it easy to browse:

- قهوه ترک
- قهوه اسپرسو
- قهوه فوری

Customers should not have to open multiple unrelated category pages to discover the available types.

## 7.3 Product filters

Where supported by actual product data, implement filters such as:

- برند
- نوع محصول
- حجم یا وزن
- قیمت
- موجودی

Use product attributes for reusable filters rather than creating a separate category for every variation.

## 7.4 Breadcrumbs

Example:

`خانه ← مواد غذایی ← قهوه ← قهوه ترک`

Breadcrumbs must follow the actual category hierarchy and link to valid destinations.

Products assigned to secondary categories must still have a predictable primary breadcrumb path.

---

# 8. Empty category management

The remaining empty categories must be reviewed individually.

Use these rules:

**Keep:**
- Categories with realistic upcoming inventory.
- Categories that represent a meaningful and distinct shopping intention.
- Categories with existing SEO value that should be preserved.

**Hide temporarily:**
- Categories that are planned but currently have no products.
- Categories that should not appear in customer navigation until stocked.

**Delete:**
- Duplicate categories.
- Categories with no distinct purpose.
- Categories that are unlikely to receive relevant inventory.

The following categories should receive particular attention:

- شامپو خشک
- ژل مو
- ماسک مو
- شامپو بچه
- شیر خشک
- خمیردندان
- دهانشویه
- مسواک
- نخ دندان

These are legitimate category concepts, so their current lack of products is not by itself a reason for deletion.

---

# 9. Risks and safeguards

| Risk | Required safeguard |
|---|---|
| Product loss | Export all products and category relationships |
| Broken category URLs | Generate and test redirects before deployment |
| Search ranking loss | Audit Search Console before consolidation |
| Duplicate redirects | Check for existing redirects |
| Redirect chains | Redirect directly to the final URL |
| Incorrect product classification | Audit products individually |
| Empty product categories | Run orphan and assignment checks |
| Incorrect breadcrumbs | Verify actual primary category paths |
| Broken menus | Test all customer-facing navigation |
| Duplicate slugs | Check slug uniqueness before updates |
| Failed API requests | Log every operation and response |
| Partial execution | Maintain a transaction/operation log |
| Irreversible changes | Preserve a complete backup and rollback mapping |

## 9.1 Backup requirements

Before any modification, export:

1. All categories, including IDs, names, slugs and parent IDs.
2. All 163 products.
3. Product-to-category relationships.
4. Existing product and category URLs.
5. Existing SEO metadata.
6. Existing menu configuration.
7. Existing redirects, where accessible.

Preserve the exports independently of the live WordPress database.

## 9.2 Rollback requirements

The implementation must record every change.

The rollback procedure should restore:

- Original category names.
- Original slugs.
- Original parent IDs.
- Deleted categories where necessary.
- Product assignments.
- Menu configuration.
- Redirect configuration.

A category deletion must not be considered reversible merely because its name is known. Its original ID and metadata must be preserved.

---

# 10. Implementation workflow

Implementation must happen in controlled phases.

## Phase 1 — Fresh data collection

1. Export categories.
2. Export all 163 products.
3. Export product assignments.
4. Export current URLs.
5. Retrieve Search Console data if available.
6. Check current menus and breadcrumbs.
7. Produce a complete backup.

No modifications during this phase.

## Phase 2 — Revised dry-run

Generate a report containing:

- Before/after category trees.
- All category IDs.
- New category IDs after creation, where applicable.
- Every rename.
- Every reparent operation.
- Every merge.
- Every deletion.
- Every product move.
- Every unresolved classification.
- Every old/new URL.
- Every required redirect.
- SEO metadata recommendations.

The dry-run must verify that the planned operations do not create duplicate slugs or orphaned products.

## Phase 3 — Category restructuring

Apply operations in this order:

1. Create `صبحانه`.
2. Create `بهداشت شخصی`.
3. Perform category renames.
4. Correct slugs.
5. Reparent categories.
6. Move products from incorrect categories.
7. Verify merge destinations.
8. Delete duplicate merge sources.
9. Delete duplicate category trees.
10. Update navigation and breadcrumbs.

Do not delete a source category until its products and dependencies have been verified.

## Phase 4 — Product assignment cleanup

1. Audit every product.
2. Set its primary leaf category.
3. Preserve legitimate secondary categories.
4. Remove unnecessary assignments.
5. Verify product counts.
6. Check for orphaned published products.

## Phase 5 — SEO implementation

1. Apply category titles and meta descriptions.
2. Write useful descriptions for priority categories.
3. Configure canonical URLs.
4. Apply 301 redirects.
5. Update sitemap.
6. Update internal links.
7. Configure empty-category indexation.
8. Review filter URL indexation.

## Phase 6 — Verification

Verify:

- All 163 products still exist.
- All published products have valid category assignments.
- The eight main departments work.
- No duplicate categories remain.
- No broken category URLs remain.
- All old URLs have appropriate destinations.
- No redirect loops or chains exist.
- Breadcrumbs are correct.
- Category archives load correctly.
- Filters and sorting work.
- Menus work on desktop and mobile.
- Sitemap contains the correct URLs.
- Canonical URLs are correct.

## Phase 7 — Final report

Provide a final before/after comparison:

| Metric | Before | After |
|---|---:|---:|
| Categories | 121 | Actual |
| Duplicate categories | Actual | 0 |
| Main departments | Actual | 8 |
| Products | 163 | 163 |
| Products without primary category | Actual | 0 |
| Unnecessary assignments | 137 multi-category products | Actual |
| Broken category URLs | Actual | 0 |
| Redirects created | 0 | Actual |
| SEO metadata coverage | 0 descriptions | Actual |

Also provide:

- List of successful operations.
- List of failed operations.
- List of unresolved products.
- Redirect testing results.
- Remaining empty categories.
- SEO configuration summary.

---

# 11. Categories that remain unchanged

Unless the fresh export or product audit reveals a problem, retain these existing categories and IDs:

- آبرسان پوست (540)
- آدامس (542)
- ادویه و چاشنی (544)
- اسپری مو (546)
- بدون دسته‌بندی (15)
- بهداشت آقایان (551)
- بهداشت بانوان (552)
- بهداشت خانواده (550)
- بهداشت دهان و دندان (554)
- بهداشت کودک (556)
- تنقلات (568)
- تیغ اصلاح بانوان (569)
- تیغ و یدک اصلاح (570)
- جرم گیر لباسشویی (571)
- خمیردندان (576)
- رنگ مو بانوان (580)
- رنگ مو مردانه (581)
- روغن بدن (583)
- روغن مو (584)
- سرم مو (596)
- شامپو بدن (598)
- شامپو بچه (597)
- شامپو خشک (599)
- شوینده کودک (602)
- شکلات و آبنبات (601)
- شیر خشک (603)
- صابون (605)
- ضد تعریق بانوان (606)
- ضد تعریق مردانه (607)
- قرص ماشین ظرفشویی (610)
- قهوه (611)
- لوازم آرایشی (620)
- لوسیون بدن (621)
- لکه بر لباس (619)
- ماسک صورت (623)
- ماسک مو (624)
- محصولات ظرفشویی (589)
- محصولات لباسشویی (564)
- محصولات کودک (555)
- مراقبت بدن (582)
- مراقبت مو (545)
- مسواک (630)
- مواد غذایی (541)
- موبر (633)
- نخ دندان (635)
- نرم کننده لباس (636)
- نوار بهداشتی (638)
- نوشیدنی (639)
- نوشیدنی غیر لبنی (640)
- وازلین (641)
- واکس مو (642)
- پاستیل (561)
- پودر صابون (565)
- پودر لباسشویی (566)
- چای (573)
- ژل شست و شوی بانوان (588)
- ژل ماشین ظرفشویی (590)
- ژل مو (591)
- ژل و اسپری (592)
- ژل و فوم اصلاح (593)
- کاندوم (613)
- کرم مرطوب کننده (614)
- کرم مو (615)

Their parent relationships may change according to Section 3, but their existing category IDs should be preserved.

---

# 12. Decisions and approval checklist

The following decisions should be approved before implementation.

| ID | Decision | Recommendation |
|---|---|---|
| D1 | Delete duplicate محصولات ایرانی tree? | Yes |
| D2 | Create صبحانه? | Yes |
| D3 | Rename کنسروجات to مواد اولیه آشپزی? | Yes |
| D4 | Repurpose کمپوت و روغن to کنسرو و کمپوت? | Yes, after individual product review |
| D5 | Move مایع دستشویی under بهداشت شخصی? | Yes |
| D6 | Delete empty duplicate categories? | Yes, after dependency checks |
| D7 | Place حلواشکری under صبحانه? | Yes |
| D8 | Use one primary leaf category per product? | Yes, allow meaningful secondary assignments |
| D9 | Approve slug changes and 301 redirects? | Yes, after URL and Search Console audit |
| D10 | Approve remaining category renames? | Yes |
| D11 | Create separate بهداشت شخصی parent? | Yes |
| D12 | Delete بیسکویت کودک after moving its products? | Yes |
| D13 | Keep legitimate empty future categories hidden and noindexed? | Yes |
| D14 | Audit all 163 product assignments before bulk updates? | Yes |
| D15 | Redesign customer-facing category navigation? | Yes |

---

# 13. Final implementation constraints

The agent must follow these constraints:

1. Do not execute changes until the revised dry-run is reviewed and explicitly approved.
2. Do not delete products.
3. Preserve existing category IDs whenever possible.
4. Do not guess product classifications.
5. Do not delete categories with unverified product assignments.
6. Do not change URLs without an old-to-new mapping.
7. Do not generate unnecessary SEO text just to reach a word count.
8. Do not force products into multiple categories.
9. Do not automatically delete legitimate future categories.
10. Do not treat category restructuring as a substitute for useful content and internal linking.
11. Do not modify unrelated WordPress settings, plugins, themes or product information.
12. Log every API request and verify its response.
13. Stop and report unexpected API errors rather than continuing with potentially inconsistent changes.

**Final objective:** A clean, scalable WooCommerce taxonomy that makes products easy to discover, category pages useful to customers, and the website easier for search engines to crawl and understand.

**Current status: PROPOSED — Awaiting approval of the revised dry-run report.**