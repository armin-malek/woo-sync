# Category Optimization Plan — mrkhareji.ir (Site 1)

> **Status: PROPOSED — nothing has been changed on the site yet.**
> Source: `categories/site_1_categories.json` (exported 2026-12-05) · Site: https://mrkhareji.ir

---

## 1. Executive summary

| Item | Now | After plan |
|---|---|---|
| Categories | 121 | **103** (19 removed, 1 new) |
| Top-level categories | 36 | **9** (8 real + uncategorized) |
| Max depth | 3 | **3** |
| Products | 163 | 163 (products are never deleted) |
| Products in 2+ categories | **137 of 163 (84%)** | target: 1 leaf per product (Phase 2) |
| Empty categories | 80 | ≈65 |
| Category descriptions filled | 0 of 121 | 0 (SEO task, see §6) |

**The three biggest wins:** kill the duplicate "محصولات ایرانی" tree, fix the categories whose contents do not
match their names, and stop 84% of products from being listed in 2-6 categories at once.

---

## 2. What is wrong today (evidence)

1. **Two parallel taxonomies.** `محصولات ایرانی` (548) re-creates `استحمام`, `خانه`, `خانواده`,
   `مراقبت مو`, `مراقبت پوست` as empty clones. These pages compete with the real ones for the same
   keywords (cannibalization) and all have 0 products.
2. **Duplicate roots with duplicate names.** `استحمام` exists twice (547 and 549), `مراقبت پوست` twice
   (538 and 628), `مراقبت مو` twice (545 and 629), `خانه`/`بهداشت خانه`, `خانواده`/`بهداشت خانواده`,
   and `مراقبت پوست` has a nested clone called `مراقبتی پوست` (539).
3. **Names do not match contents.**
   - `کنسروجات` (617) contains baking powder, vanilla, yeast and broth extract — no cans.
   - `کمپوت و روغن` (616) is a grab-bag: معجون، ماکارونی، روغن، عصاره، بکینگ پودر، کمپوت، شیرعسل.
   - `بیسکویت کودک` (558) contains **corn flakes**.
   - `بهداشتی و شوینده` (557) contains sanitary pads, shaving razor and deodorant — personal care, not cleaning.
   - `زیتون` (587) contains olive **oil**.
   - `سایر قهوه‌های فوری` (644) and `سایر سس‌ها` (672) start with the useless word "سایر".
4. **Massive double-assignment.** 137 of 163 products sit in 2-6 categories. Example: corn flakes are in
   `بیسکویت کودک` + `بیسکویت و کیک` + `شکلات و آبنبات` + `کورن فلکس` + `محصولات کودک` + `مواد غذایی`.
   This inflates counts, creates duplicate internal links and confuses filters.
5. **Scattered food categories at root:** قهوه ترک، قهوه اسپرسو، شکلات، شکلات تلخ، تافی و آبنبات،
   بیسکویت و ویفر، ماکارونی و نودل، سایر سس‌ها، فلفل، کمپوت و روغن، غذای مادر و کودک، معجون,
   انواع بار و تنقلات مغذی.
6. **Two "uncategorized" categories:** `بدون دسته‌بندی` (15) and `دسته-بندی-نشده` (578).
7. **Bad slugs:** `مراقبت-پوست-2` (538), `شکلات-2` (669), `بهداشت-شخصی` for «مایع دستشویی» (627),
   `جرم-گیر-ظرفشویی` for «مکمل ظرفشویی» (632).
8. **Thin pages:** 80 of 121 categories are empty, and **all 121 descriptions are empty** — no category
   has any indexable text.

---

## 3. Proposed taxonomy

Final shape: 8 real roots + uncategorized, max depth 3, one obvious path per product.

- **مواد غذایی** (`541`) — 143
  - صبحانه (`new`) — 0
    - حلواشکری (`472`) — 0
    - شکلات صبحانه (`485`) — 0
    - عسل (`415`) — 0
    - غلات صبحانه (`418`) — 0
    - مربا (`455`) — 0
    - کورن فلکس (`618`) — 8
  - آدامس (`542`) — 7
  - ادویه و چاشنی (`544`) — 1
  - بیسکویت، کیک و ویفر (`559`) — 12
  - تنقلات (`568`) — 37
    - بار و تنقلات مغذی (`671`) — 3
  - روغن خوراکی (`585`) — 2
  - سس (`672`) — 1
  - شکلات و آبنبات (`601`) — 59
    - شکلات تلخ (`667`) — 0
  - قهوه (`611`) — 30
    - قهوه اسپرسو (`670`) — 0
    - قهوه ترک (`612`) — 0
    - قهوه فوری (`644`) — 0
  - ماکارونی و نودل (`626`) — 0
  - معجون (`631`) — 3
  - مواد اولیه آشپزی (`617`) — 5
  - نوشیدنی (`639`) — 14
  - نوشیدنی غیر لبنی (`640`) — 1
  - پاستیل (`561`) — 12
  - چای (`573`) — 1
  - کنسرو و کمپوت (`616`) — 15
- **محصولات کودک** (`555`) — 4
  - بهداشت کودک (`556`) — 1
    - پوشک بچه (`567`) — 1
  - بیسکویت و اسنک کودک (`558`) — 2
  - شامپو بچه (`597`) — 0
  - شوینده کودک (`602`) — 0
  - شیر خشک (`603`) — 0
  - غذای کودک (`609`) — 6
    - سرلاک و پوره (`595`) — 1
- **مراقبت پوست** (`538`) — 1
  - مراقبت بدن (`582`) — 0
    - روغن بدن (`583`) — 0
    - لوسیون بدن (`621`) — 0
    - وازلین (`641`) — 0
  - مراقبت صورت (`539`) — 1
    - آبرسان پوست (`540`) — 1
    - آرایش پاک کن (`543`) — 0
    - ماسک صورت (`623`) — 0
    - کرم ضدآفتاب (`608`) — 0
    - کرم مرطوب کننده (`614`) — 1
- **مراقبت مو** (`545`) — 0
  - اسپری مو (`546`) — 0
  - روغن مو (`584`) — 0
  - سرم مو (`596`) — 0
  - شامپو خشک (`599`) — 0
  - شامپو مو (`600`) — 0
  - ماسک مو (`624`) — 0
  - نرم کننده مو (`637`) — 0
  - واکس مو (`642`) — 0
  - ژل مو (`591`) — 0
  - کرم مو (`615`) — 0
- **لوازم استحمام** (`547`) — 0
  - شامپو بدن (`598`) — 0
  - صابون (`605`) — 0
- **بهداشت دهان و دندان** (`554`) — 0
  - خمیردندان (`576`) — 0
  - دهانشویه (`579`) — 0
  - مسواک (`630`) — 0
  - نخ دندان (`635`) — 0
- **بهداشت خانواده** (`550`) — 4
  - بهداشت آقایان (`551`) — 3
    - تیغ و یدک اصلاح (`570`) — 1
    - رنگ مو مردانه (`581`) — 0
    - ضد تعریق مردانه (`607`) — 2
    - ژل و فوم اصلاح (`593`) — 0
  - بهداشت بانوان (`552`) — 1
    - تیغ اصلاح بانوان (`569`) — 0
    - رنگ مو بانوان (`580`) — 0
    - ضد تعریق بانوان (`606`) — 0
    - لوازم آرایشی (`620`) — 0
    - موبر (`633`) — 0
    - نوار بهداشتی (`638`) — 1
    - ژل شست و شوی بانوان (`588`) — 0
  - بهداشت زناشویی (`586`) — 0
    - ژل و اسپری (`592`) — 0
    - کاندوم (`613`) — 0
- **نظافت خانه** (`553`) — 2
  - لکه‌بر سطوح (`563`) — 0
  - مایع دستشویی (`627`) — 0
  - محصولات ظرفشویی (`589`) — 2
    - قرص ماشین ظرفشویی (`610`) — 0
    - مکمل ظرفشویی (`632`) — 0
    - ژل ماشین ظرفشویی (`590`) — 2
  - محصولات لباسشویی (`564`) — 0
    - جرم گیر لباسشویی (`571`) — 0
    - لکه بر لباس (`619`) — 0
    - مایع لباسشویی (`594`) — 0
    - نرم کننده لباس (`636`) — 0
    - پودر صابون (`565`) — 0
    - پودر لباسشویی (`566`) — 0
  - پاک کننده سطوح (`562`) — 0
    - شیشه پاکن (`604`) — 0
    - لوله بازکن (`622`) — 0
- **بدون دسته‌بندی** (`15`) — 0 (system default, hidden from menus)

**New category:** `صبحانه` (`new`) under `مواد غذایی` — this restores the role of category 412, which was
deleted from the site and left 5 orphans (`عسل`, `غلات صبحانه`, `مربا`, `حلواشکری`, `شکلات صبحانه`).

---

## 4. Change log

`merge` = move products to the target, then delete the source. `delete` = remove only if it still has 0
products at apply time (the script aborts otherwise). Product counts are the current direct assignments;
merges move those products to the target category.

| ID | Branch | Current name | New name | Parent / target (now → new) | Slug | Action | Products | Why |
|---|---|---|---|---|---|---|---|---|
| 560 | 1. مواد غذایی | بیسکویت و ویفر | ↳ بیسکویت و کیک | — → بیسکویت و کیک | `بیسکویت-و-ویفر` → — | merge | 0 | Empty duplicate of 559. |
| 655 | 1. مواد غذایی | تافی و آبنبات | — (delete) | — → — | `تافی-و-آبنبات` → — | delete | 0 | Empty and redundant with 601 شکلات و آبنبات. |
| 669 | 1. مواد غذایی | شکلات | — (delete) | — → — | `شکلات-2` → — | delete | 0 | Empty duplicate of 601 with the ugly slug 'شکلات-2'. |
| 648 | 1. مواد غذایی | شکلات صبحانه و کرم بیسکویت | ↳ شکلات صبحانه | — → شکلات صبحانه | `شکلات-صبحانه-و-کرم-بیسکویت` → — | merge | 1 | 1 product moves to 485 شکلات صبحانه. |
| 647 | 1. مواد غذایی | فلفل | ↳ ادویه و چاشنی | — → ادویه و چاشنی | `فلفل` → — | merge | 0 | Empty; pepper belongs to ادویه و چاشنی. |
| 671 | 1. مواد غذایی | انواع بار و تنقلات مغذی | **بار و تنقلات مغذی** | — → **تنقلات** | `انواع-بار-و-تنقلات-مغذی` | rename+reparent | 3 | Cereal bars are snacks; drop 'انواع'. |
| 667 | 1. مواد غذایی | شکلات تلخ | شکلات تلخ | — → **شکلات و آبنبات** | `شکلات-تلخ` | reparent | 0 | Flavor facet under chocolate. |
| 472 | 1. مواد غذایی | حلواشکری | حلواشکری | <deleted 412> → **NEW صبحانه** | `حلواشکری` | reparent | 0 | Restore to breakfast parent (old parent 412 was deleted). See D7. |
| 485 | 1. مواد غذایی | شکلات صبحانه | شکلات صبحانه | <deleted 412> → **NEW صبحانه** | `شکلات-صبحانه` | reparent | 0 | Restore to breakfast parent; absorbs 648. |
| 415 | 1. مواد غذایی | عسل | عسل | <deleted 412> → **NEW صبحانه** | `عسل` | reparent | 0 | Restore to breakfast parent (old parent 412 was deleted). |
| 418 | 1. مواد غذایی | غلات صبحانه | غلات صبحانه | <deleted 412> → **NEW صبحانه** | `غلات-صبحانه` | reparent | 0 | Restore to breakfast parent (old parent 412 was deleted). |
| 455 | 1. مواد غذایی | مربا | مربا | <deleted 412> → **NEW صبحانه** | `مربا` | reparent | 0 | Restore to breakfast parent (old parent 412 was deleted). |
| 618 | 1. مواد غذایی | کورن فلکس | کورن فلکس | مواد غذایی → **NEW صبحانه** | `کورن-فلکس` | reparent | 8 | Corn flakes are breakfast cereal; sibling of 418 at depth 3. |
| 595 | — | سرلاک و پوره | سرلاک و پوره | محصولات کودک → **غذای کودک** | `سرلاک-و-پوره` | reparent | 1 | Baby purees grouped under baby food. |
| 670 | 1. مواد غذایی | قهوه اسپرسو | قهوه اسپرسو | — → **قهوه** | `قهوه-اسپرسو` | reparent | 0 | Espresso is a coffee type. |
| 612 | 1. مواد غذایی | قهوه ترک | قهوه ترک | — → **قهوه** | `قهوه-ترک` | reparent | 0 | Turkish coffee is a coffee type. |
| 644 | 1. مواد غذایی | سایر قهوه‌های فوری | **قهوه فوری** | — → **قهوه** | `سایر-قهوههای-فوری` → `قهوه-فوری` | rename+slug+reparent | 0 | Drop the weak 'سایر' prefix; group under قهوه. |
| 559 | 1. مواد غذایی | بیسکویت و کیک | **بیسکویت، کیک و ویفر** | مواد غذایی | `بیسکویت-و-کیک` | rename | 12 | Absorbs 560 so 'ویفر' is covered by the name. |
| 585 | 1. مواد غذایی | روغن ها | **روغن خوراکی** | مواد غذایی | `روغن-ها` → `روغن-خوراکی` | rename+slug | 2 | Absorbs 587 (which contains olive oil, not olives). |
| 587 | 1. مواد غذایی | زیتون | ↳ روغن ها | مواد غذایی → روغن ها | `زیتون` → — | merge | 1 | Contains olive oil, not olives; 1 product moves to 585. |
| 672 | 1. مواد غذایی | سایر سس‌ها | **سس** | — → **مواد غذایی** | `سایر-سسها` → `سس` | rename+slug+reparent | 1 | Drop 'سایر'; one clear keyword. |
| 625 | 1. مواد غذایی | ماکارونی | ↳ ماکارونی و نودل | مواد غذایی → ماکارونی و نودل | `ماکارونی` → — | merge | 1 | 1 product moves to 626 'ماکارونی و نودل'. |
| 626 | 1. مواد غذایی | ماکارونی و نودل | ماکارونی و نودل | — → **مواد غذایی** | `ماکارونی-و-نودل` | reparent | 0 | Canonical pasta category; absorbs 625. |
| 631 | 1. مواد غذایی | معجون | معجون | — → **مواد غذایی** | `معجون` | reparent | 3 | Herbal mixtures/pastes; keep the searchable name. |
| 617 | 1. مواد غذایی | کنسروجات | **مواد اولیه آشپزی** | مواد غذایی | `کنسروجات` → `مواد-اولیه-آشپزی` | rename+slug | 5 | Contents are baking powder, vanilla, yeast and broth extract - not canned goods. |
| 616 | 1. مواد غذایی | کمپوت و روغن | **کنسرو و کمپوت** | — → **مواد غذایی** | `کمپوت-و-روغن` → `کنسرو-و-کمپوت` | rename+slug+reparent | 15 | Currently a grab-bag (معجون، ماکارونی، روغن، مواد اولیه). Keep the 1 compote; move the other 14 products. |
| 567 | 2. کودک | پوشک بچه | پوشک بچه | محصولات کودک → **بهداشت کودک** | `پوشک-بچه` | reparent | 1 | Diapers belong under baby hygiene. |
| 558 | 2. کودک | بیسکویت کودک | **بیسکویت و اسنک کودک** | محصولات کودک | `بیسکویت-کودک` | rename | 2 | Its 2 products are corn flakes, not baby biscuits; move them to 618. Category kept for future snacks. |
| 609 | 2. کودک | غذای مادر و کودک | **غذای کودک** | — → **محصولات کودک** | `غذای-مادر-و-کودک` | rename+reparent | 6 | Move under baby products; absorbs 595 as a child. |
| 538 | 3. پوست | مراقبت پوست | مراقبت پوست | — | `مراقبت-پوست-2` → `مراقبت-پوست` | slug | 1 | Current slug is the duplicate 'مراقبت-پوست-2'; the clean slug is free once 628 is deleted. |
| 651 | 3. پوست | کرم آبرسان و مرطوب کننده | ↳ کرم مرطوب کننده | — → کرم مرطوب کننده | `کرم-آبرسان-و-مرطوب-کننده` → — | merge | 0 | Empty duplicate of 614 کرم مرطوب کننده. |
| 543 | 3. پوست | آرایش پاک کن | آرایش پاک کن | مراقبت پوست → **مراقبت صورت** | `آرایش-پاک-کن` | reparent | 0 | Makeup remover belongs to face care, not the skin-care root. |
| 608 | 3. پوست | ضدآفتاب | **کرم ضدآفتاب** | مراقبت صورت | `ضدآفتاب` | rename | 0 | Adds the product-type keyword. |
| 539 | 3. پوست | مراقبتی پوست | **مراقبت صورت** | مراقبت پوست | `مراقبتی-پوست` → `مراقبت-صورت` | rename+slug | 1 | 'مراقبتی پوست' is a duplicate/typo name nested inside مراقبت پوست. Refocus as face care. |
| 600 | 4. مو | شامپو مو | شامپو مو | لوازم استحمام → **مراقبت مو** | `شامپو-مو` | reparent | 0 | Shampoo belongs to hair care, not bathing. |
| 637 | 4. مو | نرم کننده مو | نرم کننده مو | لوازم استحمام → **مراقبت مو** | `نرم-کننده-مو` | reparent | 0 | Conditioner belongs to hair care. |
| 547 | 5. استحمام | استحمام | **لوازم استحمام** | — | `استحمام` | rename | 0 | Adds the searched keyword 'لوازم'; existing slug kept. |
| 579 | 6. دهان و دندان | دهانشوی | **دهانشویه** | بهداشت دهان و دندان | `دهانشوی` | rename | 0 | Correct spelling; higher search volume. |
| 557 | 7. خانواده | بهداشتی و شوینده | — (delete) | — → — | `بهداشتی-و-شوینده` → — | delete | 4 | Its 4 products are already assigned to 550/551/552. Duplicate/thin page. |
| 577 | 7. خانواده | خوشبو کننده | — (delete) | — → — | `خوشبو-کننده` → — | delete | 0 | Empty; deodorant is already covered by 606/607. |
| 586 | 7. خانواده | زناشویی | **بهداشت زناشویی** | — → **بهداشت خانواده** | `زناشویی` | rename+reparent | 0 | Belongs under family health, not as a separate root. |
| 572 | 8. خانه | جرمگیر | ↳ پاک کننده سطوح | — → پاک کننده سطوح | `جرمگیر` → — | merge | 0 | Empty, ambiguous duplicate of 562/571. |
| 649 | 8. خانه | شوینده ظروف | ↳ محصولات ظرفشویی | — → محصولات ظرفشویی | `شوینده-ظروف` → — | merge | 0 | Empty duplicate of 589 محصولات ظرفشویی. |
| 553 | 8. خانه | بهداشت خانه | **نظافت خانه** | — | `بهداشت-خانه` | rename | 2 | 'نظافت خانه' is the higher-demand search phrase; slug unchanged. |
| 632 | 8. خانه | مکمل ظرفشویی | مکمل ظرفشویی | محصولات ظرفشویی | `جرم-گیر-ظرفشویی` → `مکمل-ظرفشویی` | slug | 0 | Slug said 'جرم-گیر-ظرفشویی' but the category is rinse aid/salt. |
| 594 | 8. خانه | ژل و مایع لباسشویی | **مایع لباسشویی** | محصولات لباسشویی | `ژل-و-مایع-لباسشویی` → `مایع-لباسشویی` | rename+slug | 0 | Simpler, keyword-focused name. |
| 563 | 8. خانه | پاک کننده و لکه بر | **لکه‌بر سطوح** | نظافت خانه | `پاک-کننده-و-لکه-بر` | rename | 0 | Distinguishes it from 619 'لکه بر لباس'. |
| 627 | 8. خانه | مایع دستشویی | مایع دستشویی | — → **نظافت خانه** | `بهداشت-شخصی` → `مایع-دستشویی` | slug+reparent | 0 | Name and slug were mismatched (slug was بهداشت-شخصی). Parent decision: D5. |
| 562 | 8. خانه | پاک کننده سطوح | پاک کننده سطوح | — → **نظافت خانه** | `پاک-کننده-سطوح` | reparent | 0 | Surface cleaner belongs under home care. |
| 578 | 9. عمومی | دسته-بندی-نشده | — (delete) | — → — | `دسته-بندی-نشده` → — | delete | 0 | Second 'uncategorized' category; duplicate of 15. |
| 548 | 9. عمومی | محصولات ایرانی | — (delete) | — → — | `محصولات-ایرانی` → — | delete | 0 | Origin-based duplicate of the whole hygiene tree. Subtree has 0 products. |
| 549 | 9. عمومی | استحمام | — (delete) | محصولات ایرانی → — | `استحمام-محصولات-ایرانی` → — | delete | 0 | Empty duplicate child of محصولات ایرانی. |
| 574 | 9. عمومی | خانه | — (delete) | محصولات ایرانی → — | `خانه` → — | delete | 0 | Empty duplicate of بهداشت خانه under محصولات ایرانی. |
| 575 | 9. عمومی | خانواده | — (delete) | محصولات ایرانی → — | `خانواده` → — | delete | 0 | Empty duplicate of بهداشت خانواده under محصولات ایرانی. |
| 629 | 9. عمومی | مراقبت مو | — (delete) | محصولات ایرانی → — | `مراقبت-مو-محصولات-ایرانی` → — | delete | 0 | Empty duplicate of مراقبت مو. |
| 628 | 9. عمومی | مراقبت پوست | — (delete) | محصولات ایرانی → — | `مراقبت-پوست` → — | delete | 0 | Empty duplicate of مراقبت پوست; blocks the clean slug. |
| 604 | — | شیشه پاکن | شیشه پاکن | — → **پاک کننده سطوح** | `شیشه-پاکن` | reparent | 0 | Glass cleaner belongs under surface cleaners. |
| 622 | — | لوله بازکن | لوله بازکن | — → **پاک کننده سطوح** | `لوله-بازکن` | reparent | 0 | Drain opener belongs under surface/plumbing cleaners. |

### Product moves included in applying this plan

Moves are additive (add the target category, then remove the source); products are never deleted.

| From | Products | To |
|---|---|---|
| 616 کمپوت و روغن | 3 × معجون | 631 معجون |
| 616 | 4 × روغن (3 زیتون + 1 ذرت) | 585 روغن خوراکی |
| 616 | 1 × ماکارونی | 626 ماکارونی و نودل |
| 616 | 5 × مواد اولیه (۲ عصاره + بکینگ پودر + وانیل + خمیرمایه) | 617 مواد اولیه آشپزی |
| 616 | 1 × شیرعسل | 485 شکلات صبحانه (or 639 نوشیدنی — D4) |
| 616 | 1 × کمپوت آناناس | stays in 616 (کنسرو و کمپوت) |
| 558 بیسکویت کودک | 2 × کورن فلکس | 618 کورن فلکس |
| 587 زیتون | 1 × روغن زیتون | 585 روغن خوراکی (merge) |
| 625 ماکارونی | 1 × ماکارونی | 626 (merge) |
| 648 شکلات صبحانه و کرم بیسکویت | 1 × نوتلا | 485 شکلات صبحانه (merge) |

---

## 5. Phase 2 — product assignment cleanup (recommended)

| Metric | Value |
|---|---|
| Products | 163 |
| In exactly 1 category | 26 |
| In 2 categories | 78 |
| In 3 categories | 42 |
| In 4 categories | 15 |
| In 6 categories | 2 |

**Rule:** every product should live in **one leaf category** only. Ancestor and duplicate assignments are
removed; breadcrumbs and menus still show the full hierarchy, so nothing is lost.

Concrete fixes that come out of this:

- Corn flakes: remove from 558, 559, 601, 555, 541 → keep only `کورن فلکس` (618).
- Baby purees: keep only the leaf under `غذای کودک` (609); remove from 555 and 541.
- Dishwasher gel: keep only `ژل ماشین ظرفشویی` (590); remove from 553 and 589.
- Hygiene items: keep only `بهداشت آقایان`/`بهداشت بانوان` leaves; remove from 550 and 557.
- Olive oil: keep only `روغن خوراکی` (585); remove from 616.
- Nutella: keep only `شکلات صبحانه` (485); remove from 568/601 if present.

Phase 2 touches ~137 products (one PUT each) and removes roughly 250-300 redundant assignments.
It is optional, but it is the single biggest quality/SEO improvement in this plan.

---

## 6. SEO plan

1. **Remove duplicate pages** (the `محصولات ایرانی` subtree and the duplicate roots). Fewer, stronger
   pages instead of two weak ones per keyword.
2. **One intent per category.** Names now match contents, so category pages can rank for the term in their
   title instead of confusing users and crawlers.
3. **Keyword-first names:** `دهانشویه`، `روغن خوراکی`، `قهوه فوری`، `سس`، `بار و تنقلات مغذی`،
   `لوازم استحمام`، `نظافت خانه`, `کرم ضدآفتاب`، `غذای کودک`.
4. **Clean slugs** for the 10 broken ones (see table). Keep every other slug unchanged to protect existing URLs.
5. **URL changes need redirects.** 42 category URLs change (reparenting and slug fixes).
   If the stack does not auto-redirect old term URLs, add 301s. Examples:

- `/product-category/عسل/` → `/product-category/مواد-غذایی/صبحانه/عسل/`
- `/product-category/غلات-صبحانه/` → `/product-category/مواد-غذایی/صبحانه/غلات-صبحانه/`
- `/product-category/مربا/` → `/product-category/مواد-غذایی/صبحانه/مربا/`
- `/product-category/حلواشکری/` → `/product-category/مواد-غذایی/صبحانه/حلواشکری/`
- `/product-category/شکلات-صبحانه/` → `/product-category/مواد-غذایی/صبحانه/شکلات-صبحانه/`
- `/product-category/مراقبت-پوست-2/` → `/product-category/مراقبت-پوست/`
- `/product-category/مراقبت-پوست-2/مراقبتی-پوست/` → `/product-category/مراقبت-پوست/مراقبت-صورت/`
- `/product-category/مراقبت-پوست-2/مراقبتی-پوست/آبرسان-پوست/` → `/product-category/مراقبت-پوست/مراقبت-صورت/آبرسان-پوست/`
- `/product-category/مراقبت-پوست-2/آرایش-پاک-کن/` → `/product-category/مراقبت-پوست/مراقبت-صورت/آرایش-پاک-کن/`
- `/product-category/پاک-کننده-سطوح/` → `/product-category/بهداشت-خانه/پاک-کننده-سطوح/`
- `/product-category/محصولات-کودک/پوشک-بچه/` → `/product-category/محصولات-کودک/بهداشت-کودک/پوشک-بچه/`
- `/product-category/مراقبت-پوست-2/مراقبت-بدن/` → `/product-category/مراقبت-پوست/مراقبت-بدن/`

6. **Write descriptions.** All 121 categories are empty. Priority: مواد غذایی، شکلات و آبنبات، قهوه،
   تنقلات، محصولات کودک، مراقبت پوست، مراقبت مو، نظافت خانه. 150-300 words + the main keyword once in
   the first sentence is enough.
7. **Noindex empty categories** (or keep them out of the menu) until they have products. After the plan ~65
   categories are still empty, which is normal for future sub-brands, but they should not be indexed as thin pages.
8. **Keep hierarchy depth ≤ 3** so breadcrumbs stay short and crawl depth stays flat.

---

## 7. Risks and safeguards

| Risk | Safeguard |
|---|---|
| Reparenting changes category URLs | Dry-run lists every changed URL; add 301 redirects before/with the change |
| Deleting a category could orphan a product | Script refuses to delete/merge any category whose products are not already in another category |
| Renaming changes nothing about URLs | Names and slugs are handled separately; most names change with the slug untouched |
| External links to old category slugs | 301 map generated from the dry-run |
| Irreversible changes | Fresh full export of categories **and** products before applying (`*.json` backup in `categories/`) |

---

## 8. How it will be applied (after your approval)

1. Fresh backup export: categories + all 163 products (IDs, names, categories).
2. Dry-run report: exact POST/PUT/DELETE calls, before/after tree, changed URLs, product moves.
3. Apply in this order: create `صبحانه` → renames/slug fixes → reparenting → merges (move products, then delete)
   → deletions.
4. Verify: final counts, orphan check, depth check, sample URLs, redirect map.
5. Phase 2 (if approved): one PUT per product to collapse to a single leaf category.
6. Report with before/after table and the remaining empty categories.

Estimated API calls: 1 create, ~40 updates, 19 deletions (11 deletes + 8 merge sources), plus 137 product updates for Phase 2.

---

## 9. Decisions I need from you

| # | Decision | My recommendation |
|---|---|---|
| D1 | Delete the whole `محصولات ایرانی` subtree (548, 549, 574, 575, 628, 629)? | Yes — 0 products, pure duplicate |
| D2 | Create a new `صبحانه` parent for the 5 orphans? | Yes — restores deleted category 412's role |
| D3 | Rename `کنسروجات` (617) → `مواد اولیه آشپزی`? | Yes — contents are baking supplies |
| D4 | Repurpose `کمپوت و روغن` (616) → `کنسرو و کمپوت` and move 14 products? | Yes — it is a grab-bag today |
| D5 | `مایع دستشویی` (627) under `نظافت خانه` or `لوازم استحمام`? | نظافت خانه |
| D6 | Delete empty/redundant 557, 577, 578, 655, 669 (+ empty merges 560, 572, 647, 649, 651)? The product-moving merges 587, 625, 648 are in §4. | Yes — no products lost |
| D7 | `حلواشکری` (472) under `صبحانه` or `تنقلات`? | صبحانه |
| D8 | Run Phase 2 (one leaf category per product, 137 products)? | Yes — biggest SEO win |
| D9 | Approve the 10 slug changes + 301 redirects? | Yes — wrong/duplicate slugs only |
| D10 | Approve the remaining renames (`لوازم استحمام`, `نظافت خانه`, `بهداشت زناشویی`, `مراقبت صورت`, ...)? | Yes |

Reply with the decision numbers you accept (e.g. "D1-D10 yes, except D5 = استحمام") and I will apply it.

---

## 10. Categories that stay unchanged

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
