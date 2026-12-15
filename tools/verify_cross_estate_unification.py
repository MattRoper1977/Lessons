Warning: truncated output (original token count: 193170)
Total output lines: 5807

#!/usr/bin/env python3
"""Verify the Made by Matt Lessons/Apps cross-estate hub contract.

Sentinel: mbm-cross-estate-unification-lessons-apps-2026-08-08
The verifier is intentionally narrow: it protects the common platform shell,
Matt's existing hub wording/logo, URL casing, local/offline shell assets and the
fact that no standalone lesson or studio is changed by this release.
"""
from __future__ import annotations

import argparse
import hashlib
import html as html_module
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

SENTINEL = "mbm-cross-estate-unification-lessons-apps-2026-08-08"
# These pin the bytes THIS repository serves. They are not the cross-estate
# check — that is the --canonical comparison below, which holds these same two
# files against the site repository byte for byte. The distinction is the whole
# reason this table moved in both repositories within one day: the pins cannot
# detect divergence, because each copy of this gate pins its own local bytes and
# is green about them. Three versions coexisted, every pin green — Lessons
# ccfb0fd9/0841046b, Apps e3eb9b83/0958a73a, site b520cf36/095a29e6.
#
# This file is byte-identical in Lessons and Apps, which tools/pin_manifests.py
# documents and asserts after any re-pin. It had stopped being so: the two
# copies pinned different platform digests, and that assertion would have fired
# on the next deliberate manifest change with a message about the wrong thing.
# Both repositories now serve the same canonical bytes, so the table is the same
# in both and this comment can be too. Keep it that way — if the copies ever
# need to disagree, pin_manifests.py needs to learn that first.
#
# How the drift survived, with dates. 2026-08-13 (91a16b8) brought Lessons to
# the canonical copy and pinned ccfb0fd9 / 0841046b. The site then moved twice —
# 6bdeafa on 08-14 and bc67b82 on 08-15 — and nothing in either repository
# changed at either moment, so no path filter fired and both gates stayed green
# behind. The schedule that would have noticed is what theme-parity.yml already
# has, and what this workflow gained in the same pass as this comment.
#
# What 6bdeafa was matters. It inverted adultFeaturesAllowed() to fail closed:
# the account link, the create-account link, the mailing link and the footer
# mailing CTA now need a page to say data-mbm-adult-features="on", where before
# they appeared unless a page said "off". In both repositories index.html is the
# only page that loads mbm-platform.js, and neither declares the marker, so the
# two copies were affected differently and both were measured in Chromium:
#
#   Lessons  before  1440x900 acct=1 mail=2 register=1, mbm-account.js x2
#                     390x844 acct=0 mail=1 register=0, mbm-account.js x2
#            after   0/0/0/0 at both, details 12/14, cards 504, aria-live 2,
#                    pageerrors 0, 404s 0 unchanged
#   Apps     before  0/0/0/0 at both viewports already — the fail-closed reader
#            after   had reached that copy, so the sync changed no metric there
CANONICAL_HASHES = {
    # SW2-T5R1: reviewed inert vocabulary; no component styling changes.
    "assets/mbm-tokens.css": "2e78ad7348ee7beaafda1f33ff5b112e7fd121654d7a9d39fc1ec681dee00019",
    "assets/mbm-platform.css": "b520cf36a9c87af618e03ea534b66c261e8fd05e70d8eb5634f323aee9310698",
    "assets/mbm-platform.js": "095a29e61f8d7d549a5b58dd1aa1dd74b885416ebb09291ddb218d90ea740c28",
    "assets/mbm-theme.js": "5d711139ee95f2a9814917c516ffe674fbd52fd0b42c8fd6e22a1efbc19f002b",
    "assets/mbm-hub.css": "1643f51bcfe7f89923e908cf4f79b36a80d8bfa767779ab1c9cebe2e1a8b513c"
}

# assets/mbm-theme.js is not maintained here. It is generated from the site
# repository's theme.js by tools/sync_theme.py, and is that file verbatim with
# one header line in front. The checks below assert that exact concatenation
# rather than plain byte-identity: equally strict — a byte either side of the
# header still fails — but it lets the copy carry, at the top of itself, the
# notice telling the next person where to edit and what to run.
THEME_COPY = "assets/mbm-theme.js"
GENERATED_HEADER = (
    "/* GENERATED from madebymatt.github.io/theme.js — edit there, run "
    "tools/sync_theme.py. Hand edits will be reverted. */\n"
).encode("utf-8")
SYNC_COMMAND = "python3 tools/sync_theme.py   (in the mattroper1977.github.io checkout)"

PRIMARY_ROUTES = ["/games/", "/Lessons/", "/Matt-s-Apps-/", "/tools/", "/resources/"]
MORE_ROUTES = ["/stats/", "/members/", "/#about", "/privacy/"]
# apps.json is no longer forbidden from changing — it is PINNED.
#
# The old rule was "the source manifest must not change at all". That made adding
# a studio impossible: a studio add IS an apps.json edit, and it also touches
# index.html (AUDMAP + the no-JS lead count), which puts this workflow's path
# filter in play — so the gate fired and refused. A guardrail that forbids the
# repository's ordinary business is not protecting anything.
#
# Retiring the protection outright was the alternative, and it was rejected:
# apps.json would have become silently unguarded. Instead it follows the pattern
# the shared assets here already use and that tools/sync_theme.py established — a
# pinned digest that a TOOL moves in the same run as the deliberate change. Add a
# studio, run tools/pin_apps_manifest.py, and the pin moves in the same commit as
# the manifest: visible in the diff, reviewable, deliberate. Edit apps.json
# without running it and this goes red.
#
# resources.json keeps the blanket rule. Only apps.json was ruled on.
MANIFEST_PINS = {
    "apps.json": "cdd7516c4b02f343ab86b2297b29f6bf0e25db5af07b1c07d5e387614bf97b57",
    # Ruled onto the pin 2026-08-12 (Ruling 3): the deck install is a
    # resources.json edit, and the blanket rule forbade it the same way it
    # once forbade studio adds. Same pattern, same tool, same commit rule.
    "resources.json": "fca91fb12a8ae291f0a9ace237eb58674e4a2f6d9a92c879a1094913501dee94"
}
PIN_COMMAND = "python3 tools/pin_manifests.py   (from either checkout — it writes both gate copies or neither)"

# Explicit education catalogue release, 2026-09-05. Matt authorised a new
# browsing design, so the old Lessons wording comparison must permit exactly
# the reviewed result. These pins do not exempt a directory or a lesson: every
# named byte set is checked, including additions, on every Lessons gate run.
# Apps retains its original authored-wording comparison. This block is updated
# in both gate copies by tools/catalogue/pin_catalogue_contract.py after review.
# SW2 A hub wording explicitly approved by Matt, 2026-09-14; manifest/tool bytes stay pinned. Names flight N1 (2026-11-21, ruling thread): only the place leaves the maker line and footer.
APPS_HUB_REVIEWED_WORDING_SHA256 = "a199b801acd0b9ec09a2c42309f857d02cc3e253e79b6a496f8256ac80d2f8b7"

# BEGIN REVIEWED CATALOGUE PINS
CATALOGUE_PINS = {
    "visible_body_sha256": "65c630ee60d2fac8a0392b7e1a7326acd5ad8d7f6b4de746838fd9ded04b93e8",
    "files": {
        "_sownb/CALENDAR_SPINE.json": "607ebb2e358b4c872de473444bdee1cd112677759af392e68137ecfb7023e489",
        "_sx3/SX3_PASSES_LEDGER.md": "5ea492a8cbc2d6f1108ceedeec6d0b80bc662467183f30e69850e7cfd2c0cc25",
        "tools/sx3/pre_ci_catalogue_sweep.sh": "9848b9e4e9ccab0bd8225d26d7ffa4683c59c249bff688f33c5d665671d9f818",
        "assets/catalogue/display-titles.json": "1aeb2476f0dad53484551775f71a64bddbb39ce4a082e09499f2685f7d3ade71",
        "tools/catalogue/build_display_titles.py": "02c273ff45b553708e6cd770d6ecb0647d925548be911c6b7fe1370061f458e8",
        "tools/catalogue/check_display_titles.cjs": "ef27c6fabcafd05015ba988ee99b0906cabe1a519c1049635ee92b7e7c361ce1",
        "tools/catalogue/check_display_titles_browser.cjs": "0c193780f901cf4d3b7013819a7488567bf7ce40a75d05dbe43c7a6971877344",
        "tools/verify_lessons_chips.mjs": "e417afd94ae4f3a450caab2edf4b6c41d14e4588f070d0ad822263e30a86cf39",
        # Re-cut 2026-11-22 (ruling thread 22 November): PUBLISHED re-derived by tools/sw2/pin_published_digests.py --write from the
        # Site cb5654dd admission registry (lessons "" fddec24e, subject.html 081595ee, apps "" 5009ba10), each equal to the live page
        # measured the same hour; digest taken from the edited file, never typed.
        # Re-cut 2026-11-24 (flight 76, ruling thread): PUBLISHED re-derived by tools/sw2/pin_published_digests.py --write from the
        # Site bfe2e1cf admission registry (lessons "" 1612c51d, subject.html 50cff51a, apps "" dc2cb381), each equal to the live page
        # measured the same hour; the live-proof job had been red on every Lessons push since #939 on 23 Nov. Digest taken from the
        # edited file, never typed.
        # Re-cut 2026-12-04 (ruling thread 4 Dec): PUBLISHED re-derived by tools/sw2/pin_published_digests.py --write from the
        # Site 8d8602b8 admission registry (lessons "" fa2735a9, subject.html d6ad63b0, apps "" 59e95fad). The Lessons pair equals a
        # rebuild at builder 8d8602b8 from Lessons 455295ad and the live page measured the same hour. The pages moved with #976
        # (public words on the hubs), first published by flight 98 (#984, d8467791) under Site #846; live-proof had been red on
        # every Lessons push since. Digest taken from the edited file, never typed.
        "tools/sw2/check_tokens_inert.cjs": "014470984b380b797ca9656606e3bf8c9960cc149caee98233b557daf3304cc3",
        # RECONCILE 2026-11-24 (ruling thread 24 Nov): lesson-order.json rebuilt by tools/catalogue/build_lesson_order.py; five
        # stale sourceSha256 values left by b072c487 (#854) now equal their pages. Digest taken from the rebuilt file, never typed.
        "assets/catalogue/lesson-order.json": "7ebbc3007103521bc208a96588e74358140e66be9f11cc2e4796ed962811025b",
        "tools/catalogue/build_lesson_order.py": "67358d5f5852f2085e3fda5baaa53328ddb176fe0bc7545b161172b79049ed14",
        "tools/ux2/hub_gates.mjs": "3d3120df94b1789041370c4045fbcc983635af0b30a0705447f18371bed98944",
        "index.html": "b211e88512d4774e2f593af47f0d3c25a9e3c9222372b9536d235968b7091c85",
        "Science/index.html": "37a3791bf7a8c208e8f9023e39c22cff34a8d6df91e5ef6c349f0a5f27fe990d",
        "Humanities/index.html": "ec66de6066f453b0f5f3d45099568123dc72db449999b7284e554e8d7feb5ea7",
        "humanities.html": "2a850f3ff6e8e90a68a47dbb342f075c7de254727da177102ead66de3d0f6419",
        "pack.html": "42935782c353525d28b9263a90a8c48e4b5ca764226444edfa68d6f664862be1",
        "assets/catalogue/pack.js": "48396bdf604a2eeb3e63f5ab18988fb2c87d0260586a18dd2f53824af3cd03de",
        "assets/catalogue/pack.css": "ba6c5c84bcff84c023f2f10ac345a159f48ea97b2e8eb542cb3e56435204d63a",
        "assets/catalogue/pack-notes.json": "f0a440b51785ecedb045666f1a5e44c082ff6f91786940636495837639609ec2",
        "tools/sw2/pack_notes.py": "a81a187002a69bcecca28c9c3130f546e1aae279d5af92cf750a6f9fb04c8fe6",
        "tools/sw2/stamp_pack_page.py": "7d751c25a0a00a1602388537df236c0f79dee6facd31be15fc6e7bce38512149",
        "tools/sw2/check_pack_page.cjs": "89f6a087381c5a34342dc5738f67ad0a3d9f4bc8cfb684da451125617a606235",
        "subject.html": "008bf0194413c1b5e4932a006d67f0a3e700a68fa2629b97ae82549cfff6af8e",
        "assets/catalogue/hub.js": "adcc40c3d75a752ed7bc520edc45cd6ab61295a00b7136eff7d965c786c7b8c7",
        "assets/catalogue/hub.css": "1f9ac46a1d7876963e5d143e18d8375f798a1344d16c806e3b14fb1d8e145d64",
        "data/calendar-spine.json": "d199474b13c9d340add2c87165396d83712b0f1c9f8bd03b7b12e8fdf6af0d61",
        "Humanities/David_Cover_Autumn1_W3-W7/index.html": "4e25eb9ca8f9f93c720d88d945f3d6d79580f3362a88698fe7af75d146f01e96",
        "assets/catalogue/catalogue.css": "59abee137c41a8a015e42cf0b32d20b7f4e5fc8e3d236a1cd735322386bf8569",
        "assets/catalogue/catalogue.js": "a0fd3efc8356377effad7249be7222984ce92947a8143259148851dc399de5c7",
        "assets/catalogue/lesson-navigation.js": "42e579bbef3940c24ca4360319290820305a777330b8bff79152b2cb6aa077e3",
        "assets/catalogue/science-shelf.css": "b2b1eb328662d841add139ccfff107f985f17373f1ee82b8762475663097ab60",
        "assets/catalogue/science-shelf.js": "a59fe0c988a5de7d614afc6a36d7dacf14c6e3fa92c732740442e4914d00f356",
        "assets/catalogue/terms-and-styles.json": "d3aa2262ebe80b3d8df42599299564c43d1e4087e8f81ed17984e3c0419bf60d",
        "assets/catalogue/science-shelf.json": "6bfcac8579a72f8413e158b49460a8b853f284b8dc64bd4da4442c37e92edadf",
        "assets/catalogue/humanities-shelf.json": "c6601c6bc7416fb023b9679cd19dae258776ec997036c4126a78168d04fe3220",
        "tools/catalogue/build_catalogue.py": "249e82b795e0fa5f1eaeb7afd00883a963d63742b50b783fa88f808737ab230d",
        "tools/catalogue/build_science_shelf.py": "396b6aeb7cb3cabe037b7af27877ae7a090e5aa1bce284409e400549d5204c24",
        "tools/catalogue/build_humanities_shelf.py": "428b4b9ecb1491f366d02217ae9f82f8b8b938f709b30c3257ad9596f6822d0f",
        "tools/catalogue/build_science_hub.py": "80ae85ac153f1a4721c27dd53cdc74ef45127b6e86d2a1cfdd54bd97129b543f",
        "assets/catalogue/science-hub-bindings.json": "510e1a73fbb2f914d6373442300a3671b4a008c664582e3abd22517fdebf27e2",
        "tools/catalogue/check_catalogue_static.py": "5eb7b3ebd11fbfceb9f8c812ec8b7dc5a02b3b162c0f78982f4e7afb6f4eb589",
        "tools/catalogue/check_catalogue_dom.cjs": "877ab8515ba5cbcbd8be32c52cfed067707b675d239250bdf2a68134382798c8",
        "tools/catalogue/verify_education_navigation.cjs": "0479adfa36d2af88f61e51fc76a3b8b2c863648d3399048f053fd1be38607e55",
        "tools/catalogue/sync_shelf_card_titles.py": "d5e8fd850e5ac6340f0d1550ea2992fc03ef1fff8deeec144c73685042feaf7f",
        "tools/catalogue/HUMANITIES_STRAND.json": "0c00314b0db786028006f70eb04d1c9b0e93dcf686496c18c71a6e716d0af160",
        "tools/catalogue/hub_sections.py": "3b201e96e05a124d47c6b5b1063c0df25d2b5c5cf4505aad7494663c7e92a90e",
        "assets/catalogue/shelf-base.css": "15d7b64ad06b9b27c5f03e91da30ba35c4ca01c1b12b1208b06bfefe5e6ff4e0",
        "assets/catalogue/humanities-hub-bindings.json": "07670c69e75e0f1352c90d26c9548cee670f4244e10e23ccf120834005afdfcd",
        "tools/catalogue/restamp_evidence_sha256.py": "bfa35a1f979746d471d5af08152e20017bb20a1655490340c74ff6209652827a",
        "Science/Build/START_HERE.html": "acac26140f5aeef22292e6ce3831fa61aaf5e62432cc3998b340918c8bfaee7f",
        "Science/Grow/START_HERE.html": "d2bec305dec3212215c6f599cad3925c571f9a34ca6e85268893c8ed142170dd",
        "Science/Launch/START_HERE.html": "10b46e7cf26e3aa4b7f1fb4758a039bcbec7000bc2ec8d30dfe3ce0e0b966353",
        "tools/catalogue/SHELF_SELECTION.json": "3e93eba98592d24a6d568d33cf7b4b683007603f7340370c4a390d49ee118d88",
        "tools/catalogue/HUMANITIES_SELECTION.json": "7b0d10d56a29868fab298b139679ca2999210bebfdcaa4f53fd55f7f22f2f9be",
        "tools/easter/science_original_browser.cjs": "aae28a4166d41546cbe5b0acd0866eeaf5e6f47cd5b1949fc48ecb2d4c79a1ec",
        "tools/science_pack/browser_checks.cjs": "058c9bc1f06c876f2994a23d467d83fced683c6355eb92d0ef43986d3e28d72d",
        "tools/prepare_served_publications.py": "c52ffe6cbbc7bb6e056eb3eb27f0bb9a36bb34d2aa86e5d3e02a63aa3653d3a1",
        "tools/test_served_publications.py": "02f9cd6defc7949c3198470ca28c8476c904adc54344884180b843ba48b8a88b",
        "tools/verify_served.mjs": "96eddcc5a76979e552f6c8c46da240113ccf414361eabdc704146831ad633cc8",
        "tools/test_verify_served.mjs": "2786e345a401f27a4ec29e4af95b3363ea01b9fa99e470bf4413281db0fbb257",
        "_sx2/DECISIONS.md": "98959aafb9360877134158427865aabf69aeab094b499b58c31451fec9aca93e",
        "tools/ux2/resource_sizes.py": "2e8d36613fb39e3114c2006337771ddc9c724f9b6333a6e05cfed4e646e4224b",
        "tools/ux2/s1m_published_input_proof.py": "95b82480a9fdbb607fcaf3077d1e58dc1e9a5eafd96581fdbec281c979de1d10",
        ".github/workflows/s1m-published-input-proof.yml": "fcc9f4c6b6a550873bda92346bb73e47d9ec0cfe95664a8eec66d0e7947dfb76",
        ".github/workflows/watch-main.yml": "23fddcf64a59529d98dc0e786663a12fceb92279cb1ca15254ee98896d6b1fa5",
        ".github/workflows/v6fin-w7-r1-r7.yml": "e7c3ff84c2f72d9e24797e318827b78a582f0d5b2b64399bb0a44502482bcff2",
        "tools/verify_v6fin_w7_r1_r7.py": "73fc89a3f9c034ce8ad45b22b443b7bfe0da448ee1fff02c46c62e07790822ff",
        "_sx3/FENCE.json": "03541f944d0ea861a32c476034553b4ce3d43acf89edc5264f3808b4079e9c5a",
        "_sci/HELD.md": "2443f349c9cf1784e1e91ed1e93851e04cd50795403a5c1310c07946aeedd07e",
        "_sx3/RELEASE_LEDGER.md": "85605383b75547480a21388ed9003ac2ccde89b34373a45454595c2d9e0102a1",
        "_sci/WEEK_TOKEN_DISAGREEMENTS.md": "2ece32469fe9212d22dad5cfe7741b7f6cd06bba5429cbe74cb52185161c2858",
        "_passhumd5/CHECKS.md": "53128441515e578baf2e756bf9e49186d0ad95ddc44675f8f02104d393a79d83",
        "_passhumd5/build_text_index.py": "6239cbfed4f5a6b239655de67bd20aa4bd377205806ab479a23578a85b5eacd0",
        "_passhumd5/scan_gvocab.py": "01baaadc2d96cc06e7b458dc19b9734d96d84291e2d1b5c8ab43b08ec43edb58",
        "_passhumd5/p0_cell_map.py": "82d5786ba53cceedf35565ddebee3462c5e33a82536e4376ec73f635539a9158",
        "_passhumd5/CELL_MAP.md": "7c99de6f4ebae890cf2bf989bfae0298fbd3202dd41365a674e079d7e41c57e8",
        "_passhumd5/RETIRE_LIST.md": "70712b696a228d8656eda29fe495ac3084b38b008cbcdf84b0c6ea94c696cdd5",
        "_passhumd5/P0_SOURCES.md": "32b199b75456b911a71eec8469a4731883b831d1689cd3068f42c8012a48ff0c",
        "Science/Launch/Autumn2_W7_2026-27/SCI_L_A2_W7L1_Topics_2_3_Assessment_Introduce.html": "9130c85767d735e19fbc7b9e0dd1b314bd5db58f7e828f39bf35976f26741d7a",
        "Science/Launch/Autumn2_W7_2026-27/SCI_L_A2_W7L2_Topics_2_3_Assessment_Explore.html": "cae2d988234b575f7b9c97d0b6907dda83fcb513ed00e6a4e40ca23ee7ff59f5",
        "Science/Launch/Autumn2_W7_2026-27/SCI_L_A2_W7L3_Topics_2_3_Assessment_Do.html": "45b168db37157559bd29fb8c0b89582d3db97e0772f7a64f6cca40ebd0466928",
        "Science/Launch/W14-W15_2026-27/SCI_L_W14L1_Genetic_Condition_Research_Introduce.html": "3026dec2f838802ce76cfecb2919dfc665f097b4e03e47f12bbfeb7c664258a2",
        "Science/Launch/W14-W15_2026-27/SCI_L_W14L2_Genetic_Condition_Source_Evidence_Explore.html": "e7d58d365b6f9e694f41d656602013715214ec66d097b2039e1fc5978b3afb30",
        "Science/Launch/W14-W15_2026-27/SCI_L_W14L3_Genetic_Condition_Presentation_Do.html": "a87e9f650c2ab23de5361c97fdb6612817b793c7609392656255a7f3fd15cba0",
        "Science/Launch/W8-W13_2026-27/SCI_L_W13L3_Inheritance_Probability_Do.html": "2e53abf3402d40c00e9931e97a498376689e092143def2b5ef9ac032b3434582",
        "Science/Launch/W8-W13_2026-27/SCI_L_W9L1_Cell_Cycle_Introduce.html": "c0b48159102b3cebf72fcd91deccaf49bd9a2083d49b3fc2e9df43892971a436",
        "Science/Launch/W8-W13_2026-27/SCI_L_W9L2_Mitosis_Sequence_Explore.html": "73b82303adacbbfd2f8945514a62fe09805b3cf7ab905a88b11900bd1abd6f78",
        "Science/Launch/W8-W13_2026-27/SCI_L_W9L3_Identical_Daughter_Cells_Do.html": "df5087e190937e8df9213f037023fc77d4c20f5b351ecbfb5884f1fcc90e9ea6",
        "Science/Launch/W8-W13_2026-27/SCI_L_W9_Copy_separate_divide_Classic.html": "280856e8f64319de2e19b0f7766ab954c7138adb27bd5678fa08a52899a42e33",
        "Science/Launch/W8-W13_2026-27/SCI_L_W10L1_Growth_And_Differentiation_Introduce.html": "340c86768c9f6fe8a0bfecb5082aae28710842b27ce302a655b8e6d34ea3e860",
        "Science/Launch/W8-W13_2026-27/SCI_L_W10L2_Stem_Cells_And_Meristems_Explore.html": "3f4955539b7f6861d6ac7388aaf06491e182e9c906d58d448cab5ce94b5a92c9",
        "Science/Launch/W8-W13_2026-27/SCI_L_W10L3_Growth_Stem_Cell_Data_Application_Do.html": "567e92ad6b30eef8c38d9ba34e125334b6c4b0580502341e940c74be2b74c6ef",
        "Science/Launch/W8-W13_2026-27/SCI_L_W11L1_Stem_Cell_Evidence_Introduce.html": "39494550b4d70cb3b21c8c48439bc72f0d2d8b89190e4be6d2be3be6a19fcf38",
        "Science/Launch/W8-W13_2026-27/SCI_L_W11L2_Benefit_Risk_Uncertainty_Explore.html": "3a8d4a33ae5aabe7d5acf1c4aca3d20de8927f6cccd8753818527f1d0f55dfd6",
        "Science/Launch/W8-W13_2026-27/SCI_L_W11L3_Stem_Cell_Discuss_Do.html": "f349213fee22df9d180cf18a31b9b920d28cd4c6dba6e07ce906e85e15288e3d",
        "Science/Launch/W8-W13_2026-27/SCI_L_W12L1_DNA_Hierarchy_Introduce.html": "f01bd523431528632da86bbd9c02c38c6edfe47bffd764f2c4c2c69411fb3752",
        "Science/Launch/W8-W13_2026-27/SCI_L_W12L2_DNA_Structure_Explore.html": "e7aca0789b0a111e0efc5631a6c1d9409ed2dcb2686693e3528a56d2154f99d1",
        "Science/Launch/W8-W13_2026-27/SCI_L_W12L3_Fruit_DNA_Evidence_Do.html": "6e2fff14cfb09c791f80bda13d6386df6d447b3a754db3e2211556f2ba6dec8c",
        "Science/Launch/W8-W13_2026-27/SCI_L_W12_Zoom_into_genetic_information_Classic.html": "058defef68f87f80bed2f6d41ec15fca48b9808021fde468606155cbf8c526a7",
        "Science/Launch/W8-W13_2026-27/SCI_L_W13L1_Alleles_Genotype_Phenotype_Introduce.html": "4d0c893510792f08f75472fce3c2ed234299cab1db4129d93861ec2b5322d61d",
        "Science/Launch/W8-W13_2026-27/SCI_L_W13L2_Punnett_Square_Explore.html": "aba9608d6f10df7f63ae5a6bd0ce63af012dc6389f3708cf747ea19ea844ad12",
        "Science/Grow/W8-W13_2026-27/SCI_G_W10A_Solar_System_Research_Explore.html": "eae7aa0751ba8ffd84a27a316b9e9af1e6e56d94704097b8e5ec7cd0fcaf73a1",
        "Science/Grow/W8-W13_2026-27/SCI_G_W10B_Solar_System_Presentation_Do.html": "18c99f9225f39ec3e6e4d5aecfc94ab8cf208fd2e398e2dfe12f7b2dfb2c31c6",
        "Science/Grow/W8-W13_2026-27/SCI_G_W11A_Global_Warming_Explore.html": "5f9f9c657e4e28808275fc8dd0869224455cf21d2903ea377c3406b3cca7a8e7",
        "Science/Grow/W8-W13_2026-27/SCI_G_W11B_Climate_Action_Do.html": "5ef530499159bcb9ce80a063e110ce4047545f7a70444080afda495b2c7fa7dc",
        "Science/Grow/W8-W13_2026-27/SCI_G_W12A_Science_Connections_Explore.html": "ca2448cb5fc5c946694e844298b53291dbc7872377c443afe90318b7d42ce944",
        "Science/Grow/W8-W13_2026-27/SCI_G_W12B_Science_Answer_Lab_Do.html": "4ce4be0d9399e88b600e31c1eac960a93b2f1601f733e17aed2cfdbcb88a3b43",
        "Science/Grow/W8-W13_2026-27/SCI_G_W12_Follow_the_warming_chain_Classic.html": "0453527f763eeed83f1c45f9a53b02834b2700c12b373a6dad0db1b9269cb43e",
        "Science/Grow/W8-W13_2026-27/SCI_G_W13A_Rover_Rescue_Plan_Explore.html": "40d80695974510bc6d90a2daa6e25741780076cf43637d11f42b581b600c0ceb",
        "Science/Grow/W8-W13_2026-27/SCI_G_W13B_Rover_Rescue_Investigation_Do.html": "94e0f4685d789407d127a2c5c031676aa62277d75365f681ad217172550d1a77",
        "Science/Grow/W8-W13_2026-27/SCI_G_W9A_Spherical_Bodies_Explore.html": "861655ebad796f048961dd3fbb7d7b37c4fa19b124b3b22dadb7b19b0d2facc0",
        "Science/Grow/W8-W13_2026-27/SCI_G_W9B_Spherical_Bodies_Do.html": "4ad909faa2bc690cdb530cdd02555b2c216c27d5a4a8f2986e4e29814dbce984",
        "Science/Grow/W8-W13_2026-27/SCI_G_W9_Turn_Earth_explain_the_sky_Classic.html": "178c695fe2dc166a80abfd26e41174e28ecfa39d4700db0870d7ee27bbffd6e8",
        "Science/Build/W8-W13_2026-27/SCI_B_W12_Give_a_rock_a_job_Classic.html": "509f38056bd09e903c70b0426ac55ab7ff73f7da10261a97eec11d49d7b27d1c",
        ".github/workflows/glv3-verify.yml": "4bf27ca7471a21359e35d1bc7277c5fa0adeb5f31a47c769f192165796037088",
        "_glv3/tools/verify_change_boundary.py": "550242f1ad181fd1aa4c87a6ae411c9e7adcb398e99e1213dca7c810e0242d6b",
        "_glv3/tools/browser_verify.mjs": "737ad30f297e061407161743f017614179cc6c56f1c9a3904bbe7c98df38c888",
        "_glv3/tools/chip_gate.mjs": "6e5d07c0c4a4855442c09c4c6ae259acfbbe123c8bbb9e643eb21c980c562a67",
        "_glv3/tools/catalogue_membership.mjs": "4d7ab03e23ee0d3c3fc934f4f0a901afc61169754db099f4f5c24dd9cce058ec",
        "tools/humanities_resources/SOURCE_MANIFEST.json": "48aa195f72eb9ea7f41a70a272b96365a896c0b271a468c2f5a1ad29ccbc3f3e",
        "tools/humanities_resources/DOWNLOAD_MANIFEST.json": "fd0a9349db9824e2d03fa816d96a8eae2c974c22e33c03223dd72e85e17f2190",
        "tools/humanities_resources/CONTENT.json": "2e59238d307a882bf8b6fe5880df96a505d8a90dcc7f8550f11637881b7ed0ce",
        "tools/humanities_resources/ORIGINAL_MEMBER_MANIFEST.json": "c4ce9e5a0a5d966ee31f401ae476a2dc10a43aa8dc749e09b2cef87b745db073",
        "tools/humanities_resources/build_resources.py": "89f7f111f5d8fee773924a67130db81207c086b3c07baa963e50d0b5e072af54",
        "tools/humanities_resources/check_resources.py": "ec5383e3a34cbff999f190b0014a4a73e00a3a29e2714498f7620fd638dc2aa5",
        "tools/humanities_resources/resource.css": "1aed9aaca0d73a4b200c4e5d0977e73f4e906c747d7340c7a62f4197a8344bae",
        "tools/humanities_resources/resource.js": "ad40afed95490bfcce92dc062da46e1b27bcb96bdc80e37eabdfe02bf6ffc446",
        "tools/catalogue/TERM_AND_STYLE_EVIDENCE.json": "18ec9935c0c605c5711d2afe942e544b0f01eb6ab87c4e372a3d1838d47add9f",
        "tools/catalogue/TERM_REVIEW.json": "202e6fb09a1b163114d806f085e4712f9bfde4d1a55a89fcef4392d24a366847",
        "tools/catalogue/SCIENCE_WEEK_BINDINGS.json": "9fa98ad78b0bd3c3f3ee15f88a7b2fd40eea810e6c9fb65ee93b3c5192888071",
        "primary/year5/science/autumn/forces/Lesson8_ExploreGravity.html": "20047720bf1d309055abdf232d341b6fd99b833631efa0bcbfb3dabed9671196",
        "primary/year5/science/autumn/forces/Y5_Forces_SoW_and_Plans.docx": "ca36cfd92f1c768ea66f0eb748d47e6227f67569f77b5472d0da13d03f92f2e6",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_HUM_W1_People_Special_To_Me.html": "030be544f76147106e1a7f817ddca11142fcbaef168c28ef2397316a069f384a",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_HUM_W2_A_Special_Book_A_Special_Place.html": "7589b8190c24a8810f558a2b2f550e9a899f9d5df0a5ad0e3fd26d931b6947ff",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_HUM_W2_People_Who_Help_Us.html": "7b90dbfb9e82e1a4d20dda3703e68086c5367643bd3b58c8533e97836dc80521",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_HUM_W8_A_Festival_Of_Light.html": "a91c419bde53ffefe77b17db0e8ebb9973b4df447690c6a41a94c76210a654f5",
        "Humanities/BUILD_W14-W20_2026-27/BUILD_HUM_W14_Festivals_Display_and_Reflection.html": "bf14c15092537d25d1b067d5cc32bba8b5ded673e2d8247b352b0431c8abbe59",
        "Humanities/BUILD_W14-W20_2026-27/BUILD_HUM_W15_My_Week_Timeline_and_Caring_Stories.html": "97e71086dcda835b431f9cf94d545f802429faabbb0bd76d26a30987c70ae8fc",
        "_sx3/CHASSIS_CONTRACT.md": "7bcbd67432df1edcedcccacffbeae56b16ab933cea6dd6ada761a263781930d8",
        "_hum/EVIDENCE_LIMB_CENSUS.md": "43870031ec3c0059fb03ed16180a40d630b2eec63a4fa29cbafd3ccee7415e4d",
        "tools/hum/evidence_limb_census.py": "5d360d643641dd27784f5ef06c850ef20b424d112e6de1a98d1d5768c2ef69e4",
        "Humanities/GROW_W1-W8_2026-27/GROW_HUM_W1_Beliefs_And_Worldviews_Around_Us.html": "19bbe9d6e0befebdbd502e83d42962f498bd66f0fd56809cd183a30b4339882f",
        "Humanities/GROW_W1-W8_2026-27/GROW_HUM_W1_Migration_On_A_Timeline.html": "dbf44fe5be6e352cd6210d1b7426c15bfd4e00dd6f02a9f1643ab41d90ee75ce",
        "Humanities/GROW_W1-W8_2026-27/GROW_HUM_W2_How_Beliefs_Shape_Who_We_Are.html": "585b7c4a5b8b197b698e1a25753098b8d899b8e5866e6c6d1327aa2a82f6eeac",
        "Humanities/GROW_W1-W8_2026-27/GROW_HUM_W2_Reading_A_Migration_Source.html": "2c505b209aaf25af14425d63dfc648939257a8f3bade68fd3226296b7da80287",
        "Humanities/GROW_W1-W8_2026-27/GROW_HUM_W3_Why_People_Moved_And_What_Changed.html": "5a389f52fac689814f978804cfa9e1213d9b16df21c74f3219bea27df2edffb2",
        "Humanities/GROW_W1-W8_2026-27/GROW_HUM_W4_Diverse_British_History.html": "1f13e87e4f3f11233b417cf1e05c038e83de2bec3d8c49bfd092b9c5527c7b4f",
        "Humanities/GROW_W1-W8_2026-27/GROW_HUM_W5_Was_It_Significant.html": "9ac862ecd06d8438d8f8a1b4a4a112f5fc95e7136a19226080c6e52c2583fcd8",
        "Humanities/GROW_W1-W8_2026-27/GROW_HUM_W6_Planning_An_Account.html": "a09c410a1b04098e91327b523c04d4877b40343e3c2f01e41c66f65d01002708",
        "Humanities/GROW_W1-W8_2026-27/GROW_HUM_W7_Writing_And_Marking_The_Account.html": "015a5514cc1145a35084834d470f3138a0b41359d43c6e7385a539a81fc36e0c",
        "Humanities/GROW_W1-W8_2026-27/GROW_HUM_W8_Finding_Places_In_An_Atlas.html": "6739b5cb8d059f972012844f20d6a49249b5bec231cc018285675a44dcdca7be",
        "Humanities/GROW_W1-W8_2026-27/GROW_Humanities_W4_Explore_Hanukkah_And_The_Theme_Of_Light.html": "cd82d9e3ba3bddc820e4e6980338f8055d42e4f7c4279532d4eb6a2d78605f10",
        "Humanities/GROW_W1-W8_2026-27/GROW_Humanities_W5_Explore_Christmas_And_Christian_Belief.html": "e21ff0ff140cdff349c3e6f8dc5bc314be9e8d6be05d888cb8008382b5a85daf",
        "_hum/LOOP_CONTRACT.md": "c2574700e93b178c32138a27ba05c5496f3f8f83736154ab1c86b71f552bd08d",
        "tools/hum/loop_adapter.py": "8f4d7cf3435af81286a0fa8ac40e527fd08dab35aba4cf9ca4b69c99e2f17d58",
        "tools/hum/deck_dom.py": "98cf5f472ef46d2b015779d61bc98b49190066018b2fca79b5e893b88bada4ab",
        "tools/hum/STAGE_IDENTITY_RULE.md": "19a8e7883ee47e9d5a4c39effbf912e906d6c91454e3ec67ef182801b8382a51",
        "tools/hum/render_proof.cjs": "35aee6aa2d3b11367c310258160c7e01dabc41913e767968f88c27f6f8ec899a",
        "tools/hum/verify_loop.py": "83b87724d4d9ca22ea55513f99e0df8d7f5dfded247b242a4c3be56693e77dac",
        "tools/hum/fixtures/aut1_twelve_stage_v1_base.html": "ab9f6abd62ef33df3bad621267aec70a5ccad6f765de71d623e55f13f0a5e2c5",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_HUM_W1_Belief_Identity_And_Belonging.html": "9e7622bbf1d552bb71ded11ec4bd99a97ae9aee4d1378ad8bc4932247a3773d3",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_HUM_W1_Migration_And_Identity_In_Modern_Britain.html": "b965d521d918cd24408059c8d940966c16c138f2a8c40fc51860e2f8d67ea9c3",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_HUM_W2_Cause_And_Consequence_Of_Migration.html": "c49b62b36952fbe4da9cbd19dfc7401a628ecbc423451a188fa3fd9b55d8dd0a",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_HUM_W2_Two_Worldviews_Side_By_Side.html": "7e104b814657bc838060f688d89724b789346fa9a45700653765cefeacd4160b",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_HUM_W3_Can_this_record_prove_it_Classic.html": "d92ef8c4d64b20914294b4abe120033a9ab873cb32bd3aa4299c35dcb01dd33d",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_HUM_W3_Evaluating_A_Digital_Archive_Source.html": "a385de10b4db2e5a5370ed24db214bd0ec0ade59d2604eae12b51d3d74091204",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_HUM_W4_A_Timeline_Of_Twentieth_Century_Britain.html": "24f7ea8a63f02f88a291a59b65db8c878e8ae85a32d831b79736b31113d10559",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_HUM_W5_Who_Shaped_Britain.html": "0a1a646dda79dd7db040af551128294caef16fba6e3e90a4dae233d99b34fa7e",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_HUM_W6_A_Structured_Account_From_Evidence.html": "51dbd935c3212d7b7d6ac852b2ec47323ec0b1ab8ef2508748f07cf9b9a16a2d",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_HUM_W7_Source_Based_Assessment.html": "a42f61b9de0ed5b9d89ab18cdde017dff34dd789b43219011a5a563ad7cdab87",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_HUM_W8_Maps_Symbols_And_Grid_References.html": "7dcb2d67927b3d74376f4e1c822aac82d036210af59e94cecd8647ef8d6fe7de",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_Humanities_W4_Festivals_Shared_Values_Day_Of_Peace.html": "2495d9a762c6d434c5d1cbac3b0ac63d8f7562b2f38a98d863d0e3d201f16239",
        "Humanities/GROW_W1-W8_2026-27/GROW_Humanities_W6_Compare_Festivals_Of_Light_Respectfully.html": "d4da31012106415fca6641fcd1d5bcdd7e9213cef98897dcab972f0602d850e4",
        "Humanities/GROW_W1-W8_2026-27/GROW_Humanities_W7_Reflect_On_Remembrance_And_Shared_Values.html": "3fe17c6e46638def69dfd72132605e4540f289f272cc87ca2d9408c7525a5cfa",
        "Humanities/GROW_W15-W20_2026-27/GROW_HUM_W15_Rights_Timeline_and_Belief_Resilience.html": "dd22c4d6f96f00a9f6a1174672c2145dafa34171d1148f65b0c68b1c4b1dae03",
        "Humanities/GROW_W15-W20_2026-27/GROW_HUM_W16_Sources_Campaigns_And_Hope.html": "8acbafb35b90a104d1aad179c188d5e29e4c99e5a35db033daa7087d8edeb07e",
        "Humanities/GROW_W9-W14_2026-27/GROW_HUM_W10_Connected_World_OUTSTANDING_V3_1.html": "a4b6d63afdc7d3a7ec81d4f3ba8b095b75f55b1d6d6e4e534d0f93b1566bb596",
        "Humanities/GROW_W9-W14_2026-27/GROW_HUM_W11_Light_Across_the_Map_OUTSTANDING_V3_1.html": "3ddc21faaf0d98be4304ad63bd8c659b556676288fc0c4ac89b55c622b543a64",
        "Humanities/GROW_W9-W14_2026-27/GROW_HUM_W12_Compare_With_Care_OUTSTANDING_V3_1.html": "3fcb995013519cafcc155e7ad11c3cde94913149dd8362233a3c67e418c0c583",
        "Humanities/GROW_W9-W14_2026-27/GROW_HUM_W13_Belonging_Briefing_OUTSTANDING_V3_1.html": "a8fc4a21540e85c6ff00ecc04fcfcdcf27ffaa3b2017022ee99ed7d5299f5170",
        "Humanities/GROW_W9-W14_2026-27/GROW_HUM_W14_Map_and_Belonging_Challenge_OUTSTANDING_V3_1.html": "6935c53274bf191f7cfd0c62c0c03bae85e60e44c00b85f0abfa19b4dd81aafa",
        "Humanities/GROW_W9-W14_2026-27/GROW_HUM_W9_Pinpoint_the_Place_OUTSTANDING_V3_1.html": "69a9285e4e671645754b80c8fd1624d699977504cfa40aacf770acf51a465024",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_Humanities_W5_Structured_Explain_Response.html": "adaa425bab46005aef4cf6c6d6997760ff75818965a7461af2f145c974016762",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_Humanities_W6_Remembrance_Peace_Across_Beliefs.html": "b0e93d11cd494ec361058214da3193f2721cd6531fbbc99af4a0b3c888dad351",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_Humanities_W7_Belief_Identity_Assessment.html": "1b2c8e41fe9e740614b0685c6ab594614518acd15788905282d84cbe7d1e239b",
        "Humanities/LAUNCH_W15-W20_2026-27/LAUNCH_HUM_W15_Conflict_Causes_and_Ethical_Decisions.html": "36aad344c9e91f5c1fc4aeb28c111fee64864868e28ee7dd36252d0c6caa1047",
        "Humanities/LAUNCH_W15-W20_2026-27/LAUNCH_HUM_W16_Steps_In_Law_And_What_Comes_After.html": "1b2b12b93d4bf4583aca5356151b2c469d7ee3ba93d502d6a943686cb93a0b42",
        "Humanities/LAUNCH_W9-W14_2026-27/LAUNCH_HUM_W10_Settlement_And_Urbanisation.html": "127026a754e180800e9202a552f938b2af446730bc5e533f2aeb822b12692e64",
        "Humanities/LAUNCH_W9-W14_2026-27/LAUNCH_HUM_W11_Local_Fieldwork_Collect_Data.html": "3f83f53d6a8b7a02d397aa554f6a59977a04c9a1beb3bfa532949f23ed4eef92",
        "Humanities/LAUNCH_W9-W14_2026-27/LAUNCH_HUM_W12_Fieldwork_Data_Graphs.html": "4018cf72fb54cad4c3d6e21d4dcbdec6117554331546fefbd4b756684cc83a8f",
        "Humanities/LAUNCH_W9-W14_2026-27/LAUNCH_HUM_W13_Contrasting_Places.html": "66517aec3c3bf97dc4eb536535aaf009bfb8b91a0f0088b04c7d6d1418fcafbf",
        "Humanities/LAUNCH_W9-W14_2026-27/LAUNCH_HUM_W14_Fieldwork_Enquiry_Write_Up.html": "1e200c6fa11000e66d7e529135876de9c2481ab107f4cf1a68cdc77691f21994",
        "Humanities/LAUNCH_W9-W14_2026-27/LAUNCH_HUM_W9_GIS_Layers_Reading_Place.html": "8544e086b5e4a6c611982f289fb697626731041eb1cbbd77a4f3e454928aba61",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_HUM_W3_Places_In_My_Community.html": "1ed894d2443de648e0deb5aaf4615c6b92b0735abc27c109947a3c31c137d5e6",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_HUM_W4_Then_And_Now.html": "a794d0c8095c8b8a29619335db783ced6742da4bde938161312908eb78c34a04",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_HUM_W5_Same_And_Different.html": "7e8bbd4524445a76e3f22ea8eab447ba4ab7b7d5f44704e74b7633bef2e5f8a3",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_HUM_W6_Our_Class_Map.html": "3ed142de2819ad74040c4ec8a55038225e41f98671a82c018f0a1c4f3a36b5be",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_HUM_W7_A_place_in_the_group_Classic.html": "cf3e2f57f2b4d098f3e55a348579bf60547da0d2b0c1aca90d3118816c0d05be",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_HUM_W7_Groups_We_Belong_To.html": "3dc05abc16c9baa2cb2978226d0f047d84fc8f2583fe2ba3da9d9a5a20ccf063",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_Humanities_W4_Show_Respect_When_Handling_Special_Objects.html": "3b884a498d58b04130fe97ecfae52b60ad8c13687d4b82c8581c5a9c7f89670a",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_Humanities_W5_Notice_Similarities_Between_People_S_Beliefs.html": "701831c9205b4756b9397a583370b68f774110bcc11863380622eb816a1bd91a",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_Humanities_W6_Reflect_Quietly_On_Belonging_Day_Of_Peace.html": "788f671f8221b03e2358371e620cba251f03879c7ac223aaec265118b6cd2665",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_Humanities_W7_Share_A_Special_To_Me_Object_With.html": "be33baa63d4523febdbd0c4f6826efe272b68958c3be44b560a349b0ebd05266",
        "_sownb/vb/evidence/a2r/classic_v2_fixture_minutes.json": "110b377332e73395c6f2f2505674e25d71f329c77f2d00cefda6d0c4c9166c63",
        "_sownb/vb/evidence/a2r/fixtures/classic_v2_v1_base.html": "c9ec2ea5fcd7a7b1c370b4e7680a0580a4f69b33b6e6a7023b648988924dfece",
        "_sownb/vb/tools/classic_v2_contract_selftest.py": "1a571a20066abf020bbbba9ec7a6b99a28c627f04cc3165687ac87eae91c979c",
        "_sownb/vb/tools/reshell_classic_v2_contract.py": "ebf77751927f961453f73607e700378729865e44342642cf80817c2a703856c1",
        "Humanities/BUILD_W14-W20_2026-27/BUILD_HUM_W16_Then_And_Now_And_What_Is_Fair.html": "8513df51ec2501cbfe57d63892347c235cf101cfb6fe63eebf868079470b7dd5",
        "tools/hum/admit_transaction.py": "af6d1bece8f0219c316d2f13ca79573a1c9d2a7be299511ba95396bd1fc769e2",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W01/BUILD_SU1_W01_Knowledge_Organiser.html": "556d3d5d29e29c0f25f27d0892bb17c67ba9647e77551486586a0473a40d01d0",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W01/BUILD_SU1_W01_Lesson.html": "f9bdec1a3d49c8fb542f7b02cfa104141e2be8fb1f20bc33c8f6d55a155c4b61",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W01/BUILD_SU1_W01_Pupil_Resources.html": "a17b507c6283060aebd135e10bf7ccc5e2b22cb2a3b152ba4b127dcb9a9cf94c",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W02/BUILD_SU1_W02_Knowledge_Organiser.html": "2ea53fb30d70a48967f945ba2d4d1136c378561cd18ab8d848b4282e2da91367",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W02/BUILD_SU1_W02_Lesson.html": "f5eea0753a495ae58ccff58e0735267213311a758ce88eef4c1e7658edd019df",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W02/BUILD_SU1_W02_Pupil_Resources.html": "89990eb982ab3deb714ceb90bc58d4095aa52149d22b2e8a8092e85d1408dca2",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W03/BUILD_SU1_W03_Knowledge_Organiser.html": "824bd892a835fdc21cd5a005eb9900f8b4871fc892ebd88c87515cf0186cb561",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W03/BUILD_SU1_W03_Lesson.html": "27d31db816e1182bacceb64617aa12c34a51fd5bd36352e8af20cff6625a37f8",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W03/BUILD_SU1_W03_Pupil_Resources.html": "100ab6a30ce901bbc8fb3fada5584070512cbcbcc942b9346dd08c4ac1e277f2",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W04/BUILD_SU1_W04_Knowledge_Organiser.html": "42803ade88d4545eae2d737d3a5dbe6b434e8606289e92a914b153cb0824c994",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W04/BUILD_SU1_W04_Lesson.html": "bb4774e6f3884bb28e60e04b53e389352d99676fa32be5f7c772920b445f15a3",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W04/BUILD_SU1_W04_Pupil_Resources.html": "0f857523e0fc30079aa29ce4692ef0c9d3fc8acbea81c7a100517940fcd4858b",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W05/BUILD_SU1_W05_Knowledge_Organiser.html": "06b68734e46fd57805bf935d4b29215e6722cf8279ee646ae6cb20bbc9acb16a",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W05/BUILD_SU1_W05_Lesson.html": "7b8a8b230e7f14179dba20d940c77e62d21c3e5394cf1151bb519ce01d08fae9",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W05/BUILD_SU1_W05_Pupil_Resources.html": "01ca55af085df21e5098f50624e4f46d6261cad627f0e7400714e0723e4be1f8",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W06/BUILD_SU1_W06_Knowledge_Organiser.html": "bd6d34df7c9686981de13f28d708790df9e436462784fbe3e66d0ff446a58d50",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W06/BUILD_SU1_W06_Lesson.html": "75cea8d6a9ce58156a66638e390393c9fb652709daf9de4a6563e3c422936f55",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W06/BUILD_SU1_W06_Pupil_Resources.html": "5d5ec53e4dd803b6553815487ba543d540b975676d3ec9cccbec3959908c4dae",
        "Humanities/BUILD_W27-W39_2026-27/START_HERE.html": "96e3afcf562a827dd2b235d022748b5b53b59adff43d64d5dae3c39e3ea830cc",
        "Humanities/BUILD_W27-W39_2026-27/Sources_and_checks.html": "dac061e62f58aae8c7c803ae3bc55155a85544a20873c61a6953bff154f7318b",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W01/GROW_SU1_W01_Knowledge_Organiser.html": "304f7b59f07602dcea6463a35491591047cdb7bca7d14a2ec8c56e2c24e3803d",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W01/GROW_SU1_W01_Lesson.html": "a786070e48b2c3fb8fd0fc976a9d690e13f68f431291e1bbed6fc387c85b2e67",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W01/GROW_SU1_W01_Pupil_Resources.html": "7c13f8cabbc820a97de601ff128bb6153f99821051053edd9893b07f183b4306",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W02/GROW_SU1_W02_Knowledge_Organiser.html": "a42bbd596ed226d5899f138011467a9cf3839fb86b2f9eea5b19eba8e13c6ae7",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W02/GROW_SU1_W02_Lesson.html": "cbdc67e1e498f464f65cb66a7343133a98822441f7068b355d81c9d7ae50ef14",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W02/GROW_SU1_W02_Pupil_Resources.html": "e87732ae765b20646256cddfb5716cecb70fc04d708c7d63f5ff695021bd5701",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W03/GROW_SU1_W03_Knowledge_Organiser.html": "065bdd2a52f0fc5ab531e884fffad40c0367acd1b003932a160b903aba0356b3",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W03/GROW_SU1_W03_Lesson.html": "cf482ade46f87249adbab42b9e0a2998fea140179de1cff5f779466fdce3e5e6",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W03/GROW_SU1_W03_Pupil_Resources.html": "c0ec815f418dfaef8e1f99e2e4adabf0bac2b3db1edede34bd2cdd473da16fb8",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W03/Sources_and_checks.html": "5ac92240747e170ba0614f7b3d75b75821807a35cd80070469d14d39f7c58cd8",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W04/GROW_SU1_W04_Knowledge_Organiser.html": "1f30e9fbc0857fb5034bf2a0865f3117dc533812992c13c44ac3de38720a0069",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W04/GROW_SU1_W04_Lesson.html": "63ac556c4567a2188c253c8986448d0f2c762bf528880cbd2102d1acd4257c00",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W04/GROW_SU1_W04_Pupil_Resources.html": "9f1dc7c4b3541e25828b5bc2d989ab6e473e2e2fcc1e6e56bacc34677b458f18",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W04/Sources_and_checks.html": "0dfd4a4c0735cd9a5ab1a3afccf041acbfc3a03f73665312a41fa43390eb9136",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W05/GROW_SU1_W05_Knowledge_Organiser.html": "b3b9079ae07d5fd47c126db1a2ac8d83fee82b921afef61d17fab7262bf6a7bf",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W05/GROW_SU1_W05_Lesson.html": "0268feebdb8b404c16d392626ba2bb99d636f4f67f09ef68687079c085cee9af",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W05/GROW_SU1_W05_Pupil_Resources.html": "5f7e4d6dbcfab0e85dc5651a98e7fd63a542bc1c34f453c21397b4e95b8d3991",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W05/Sources_and_checks.html": "138d10b4b93fc3fdf1ebba492a2792fd7965f9b1ee609e65baa87628a486c30d",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W06/GROW_SU1_W06_Knowledge_Organiser.html": "b2e73fd5f74e5f36c546aa6bcdc464a2ba8e8d47a0351fcd6e3d77c17c8c1531",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W06/GROW_SU1_W06_Lesson.html": "84cc8979fde68076a8254971942a8c43d60c61adde9cc0830466a976273cff0f",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W06/GROW_SU1_W06_Pupil_Resources.html": "09f8fb65218fc8cf4ceea14efcbd7d33addba1dc1d629913db16612ae75a52ea",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W06/Sources_and_checks.html": "6402d0a62614985befaabdcdd2296e651f5a81658084d6211242400db7116964",
        "Humanities/GROW_W27-W39_2026-27/START_HERE.html": "7d653c761494c58a997c9984850da495c8040348d1c09c1473e2a840cba2be27",
        "Humanities/GROW_W27-W39_2026-27/Sources_and_checks.html": "587e8e655bf20804a54d3fda8139564bfb7c73b1b3eeba5fe15ac975765baa79",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W01/BUILD_SU1_W01_Captioned_Model.mp4": "a49c4ba757e05244a3514a3fa95944d0686fb787d8a5a6a1f8d34caeef2c822d",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W01/BUILD_SU1_W01_Editable_Pack.docx": "6ed8f2a9403b24efa1068b9d2f34d48352ceece1ccd554287ae3be2ba5ea8ad1",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W01/BUILD_SU1_W01_Editable_Slides.pptx": "55696d71a8f85a7c51eed236fb648ab322ad31772a0b97308208bd7dc7554274",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W01/BUILD_SU1_W01_Knowledge_Organiser.pdf": "3daa27fc23d55e11c050cc80665b3ae8d7afe07b843bbbae13a66fe4d04b1be8",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W01/BUILD_SU1_W01_Model_Transcript.txt": "0a5582edc851ba73edd8010282a5b966322d7209b5f4eb68cc4dd28f4f20aa26",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W01/BUILD_SU1_W01_Pupil_Resources.pdf": "ef9c078c786c8f828ee92a0d26d55bb81a9206fb87e71f1eb4d33f1dbaf04334",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W01/BUILD_SU1_W01_Teacher_Notes.docx": "569f30e0367ea2b0d56d6bc35fabd3fc7f8f5d517618afbc41fba434bd98ef9c",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W01/BUILD_SU1_W01_Teacher_Notes.pdf": "660424e70b03bdfb4a99dfdacd6d0d368e481956c29cf5ff03a8fd452e952dd7",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W02/BUILD_SU1_W02_Captioned_Model.mp4": "aefe389da403522dcbdf8f3fdb5067c7bdf90a0ff8ff1fb7707f7804eac9de18",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W02/BUILD_SU1_W02_Editable_Pack.docx": "3ca9c85ed15c49f849a38c066ea9d9dad6993f7197b961f3a3a07b40728c3449",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W02/BUILD_SU1_W02_Editable_Slides.pptx": "bdbc13726a469708737943d55ac42b1b8a6d9c5afc75f7d58474c226db5849a1",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W02/BUILD_SU1_W02_Knowledge_Organiser.docx": "c280a9c60d299c49427d067329a6c6c7b4b67e66122fcf498d414cf35da37a95",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W02/BUILD_SU1_W02_Knowledge_Organiser.pdf": "13fb289b374621031981d67670ff54d58cad2ee40ce62ccaef8093f5ffc6c6dc",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W02/BUILD_SU1_W02_Model_Transcript.txt": "203f07e34a2b8e06806cedd2df91f9e7d3889d5e0f7348d0e5deb33a1c957245",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W02/BUILD_SU1_W02_Pupil_Resources.pdf": "73a25ee9cbcd769fdcad9c23d2bca097a8e2144b920d17507963dcde75c65baf",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W02/BUILD_SU1_W02_Teacher_Notes.docx": "9fd8098e68579ac79cb48a67042b4e9df58be7ac71a2e42a0a679ef62f7796df",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W02/BUILD_SU1_W02_Teacher_Notes.pdf": "60ce50216826925f6e9f37c6335669a8a85b4e4e8277364ea6a19290f8f70bc8",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W03/BUILD_SU1_W03_Captioned_Model.mp4": "c2f09c83692227219577ce6da71884fa427d2f1567d9a722e30512023ef6735f",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W03/BUILD_SU1_W03_Editable_Pack.docx": "522d69b4d5693c405fec238f2e3e2309a181314c4ad7b3be3e427f56af8855f3",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W03/BUILD_SU1_W03_Editable_Slides.pptx": "74281d8a8811acbee06099eed71dbf2f1619f51979017c0241730a69db5e4150",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W03/BUILD_SU1_W03_Knowledge_Organiser.docx": "f010a05f5973d8ee45ce8b348eb1e07047b63918619bad0a6df36edda4ef4075",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W03/BUILD_SU1_W03_Knowledge_Organiser.pdf": "25adc43c8f95c59ae8139469fcc79df20b6a014b9495b5284abbce46197a4e48",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W03/BUILD_SU1_W03_Model_Transcript.txt": "bf30e462ac86ee97e36404754708d83b3688762731b2b33335c5dade468c64d9",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W03/BUILD_SU1_W03_Pupil_Resources.pdf": "82a4622a2b5f0eb855e5d99cdba40bfe11ac394ce055053d9c0f19babd94aaee",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W03/BUILD_SU1_W03_Teacher_Notes.docx": "16af5aee924e359d46d78b30c7e842026535136ea7cfada7f8d929d1e97d25ea",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W03/BUILD_SU1_W03_Teacher_Notes.pdf": "8dafd0b5027e75ceea48cc8a9a90fdeb9376298460ee326d2a393dfa864e481a",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W04/BUILD_SU1_W04_Captioned_Model.mp4": "c259e240dc8ab049852558ae887a621644bcc2692de039426eeec1f2b6a50f5e",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W04/BUILD_SU1_W04_Editable_Pack.docx": "8fb76522ba846e2b602633575d72edbc2203fee376b65ea6e5ec3234c07d543f",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W04/BUILD_SU1_W04_Editable_Slides.pptx": "e0dfa0a10fcffd565acb1bd9324ea33acc530452b5a9bfb8845473db00a9d610",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W04/BUILD_SU1_W04_Knowledge_Organiser.docx": "122d646d18541619a90c7f61cedbf96445f058e7c3e8ad55a2bb5cbed561be11",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W04/BUILD_SU1_W04_Knowledge_Organiser.pdf": "6213cb311cafc889bb1b9e5956b6673b9e3f3b12f44c12245be2c2a7a4d1f4d6",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W04/BUILD_SU1_W04_Model_Transcript.txt": "7ac7aae40c72f99169b41d5fb45fdd554d8977bd6d0c7772df81ac22809adf36",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W04/BUILD_SU1_W04_Practice_Tally.svg": "94034da923f5d9146a4a2341541253b0714d0d27844ec98f9d3180a57e48b967",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W04/BUILD_SU1_W04_Pupil_Resources.pdf": "3995c584a62c7a6bc38158f4758f57271e99e24aa6fcdfa461c7a36d6f06236d",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W04/BUILD_SU1_W04_Teacher_Notes.docx": "72c5991f0390d01cdeff7498231204d654bd6616645aacdb689646ef9df3ae41",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W04/BUILD_SU1_W04_Teacher_Notes.pdf": "17c13e10b988bafea45dc4b2aa6981fde1ab1a0d75024ef574ac0ebbe68b882e",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W05/BUILD_SU1_W05_Captioned_Model.mp4": "e696a534b55d4b9a58a037932b73d0c968d8c76c476e186f157da27da504189f",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W05/BUILD_SU1_W05_Editable_Pack.docx": "6a79174faf73053d2efa818f034eb6a15d80835e608ade7ab343f06348029328",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W05/BUILD_SU1_W05_Editable_Slides.pptx": "72a819fe5fbd0ecf792cb8c3997b8e35f2556b7ac5c3f0d9aaf48b9bbcaaa361",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W05/BUILD_SU1_W05_Knowledge_Organiser.docx": "ef4723cbfcb9aac416468f7e7f43a20f30dc2fe5c31f665895bfdbb4d8883432",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W05/BUILD_SU1_W05_Knowledge_Organiser.pdf": "491165f98896cf3f2bf2d4f07c0b6ed9e808b8604c61ce950c7382c32382139a",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W05/BUILD_SU1_W05_Model_Transcript.txt": "e5b3c5579cbe1e410c9cb11c5b41c7088b2b163d1d101115f50d54d0592daf45",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W05/BUILD_SU1_W05_Pupil_Resources.pdf": "5f29131193e4bfa0f5ff97fa47b8518e2f584e66a53108b99eea384ad23bba2b",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W05/BUILD_SU1_W05_Pupil_World_Map.svg": "22c4a9d78cbf38e3d9dc3291d0032a4890df689ad7fcb5593266ad428574c1f9",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W05/BUILD_SU1_W05_Teacher_Notes.docx": "c8eb207cd3098236ef3a8b56b1f93ff9388beea6d6ebccc532b2308131b72840",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W05/BUILD_SU1_W05_Teacher_Notes.pdf": "e655c98552d4e5f705d38b0228ed2724cd6cc3fa4e1f765915bcc2f0b02f9398",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W05/BUILD_SU1_W05_World_Map.svg": "f86615266f079ae5c60ab50f7762f24e1de1bfae2ffdb566c8420217dc98e561",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W06/BUILD_SU1_W06_Captioned_Model.mp4": "a7aa4c9b569f5fdd09cef8389d4195852a7e9574e0babbdf59bad7a6a70b2b2a",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W06/BUILD_SU1_W06_Demonstration_Plan.svg": "cbac5d90dd0305a0a838a6173a386abda7721a26704152ed98498ade8a5935ad",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W06/BUILD_SU1_W06_Editable_Pack.docx": "34dc7859d2f68a8fe1e7c7c4f3c73207b28051acc7d105f8781f70241476508e",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W06/BUILD_SU1_W06_Editable_Slides.pptx": "afaa9f7f9d3fd7a9f1ebf5c004761a7a954652acce122d2b7381f49e46247a68",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W06/BUILD_SU1_W06_Knowledge_Organiser.docx": "228a659f355e9100c93a2f5b70c339fa19723ead4ebcb53d4e87433a71d4538b",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W06/BUILD_SU1_W06_Knowledge_Organiser.pdf": "825f40a0d538f66d5c6c6af77c8dc226f142af54e44a618d052a4c6c264f2b0d",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W06/BUILD_SU1_W06_Model_Transcript.txt": "e1c1f74d81fe103898e7d7439236c576f533813cdfabb7666a06d0ff6898a764",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W06/BUILD_SU1_W06_Pupil_Resources.pdf": "92df33a81f1105227c33e9c9140bf275e082897b41a82d4dc5e3f20d5da853bc",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W06/BUILD_SU1_W06_Teacher_Notes.docx": "25bd0713adc765ea1b2ba23b0d261d15b30311c0341ea52ef07256b18a54cb32",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W06/BUILD_SU1_W06_Teacher_Notes.pdf": "ecad0575cfff37006a5a48fcc4e0ec342fdc4148fd7ea98560fde01df6e6f3ec",
        "Humanities/BUILD_W27-W39_2026-27/README.md": "2fd481ec81e118a654e5eaf55aac4049664cb52550fa92495873163d6f5d952d",
        "Humanities/BUILD_W27-W39_2026-27/SHA256SUMS.txt": "d20040b4ef79cf5d9630c6387c05240d1b66ec2d4a26526845697f08f872e643",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W01/GROW_SU1_W01_Captioned_Model.mp4": "e310d66789da2ce297adaec86d1860648226ddbad161e4d9d8bdffa0256556b7",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W01/GROW_SU1_W01_Editable_Pack.docx": "5466c946c712d50eb6398d44c30e2a8e05c08aa3a3f8571ac7aeeb03aae5f05d",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W01/GROW_SU1_W01_Editable_Slides.pptx": "c73f7dc6ac3365023441453d2b1a11fb00a91cdfcd5158aaa2b28bddd2b745d2",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W01/GROW_SU1_W01_Knowledge_Organiser.pdf": "e9fb62db511970e67ef733db42f3400c1109791459c63b35aa09fd01fdcd2edb",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W01/GROW_SU1_W01_Model_Transcript.txt": "7daba73404e158c3a27ce63040e2e16350c9e321878b234216bc3b34c3720af2",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W01/GROW_SU1_W01_Pupil_Resources.pdf": "ed937f8fd08d4c8487898f121dc2c6ccf2aaf163da9652f4b444dff8612e51b4",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W01/GROW_SU1_W01_Teacher_Notes.docx": "de7fc5f5d3761000bfdccb6ae8bed28e6f15b7ac62c6b7919c74b499b2687450",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W01/GROW_SU1_W01_Teacher_Notes.pdf": "c9d13c951e445f844e3fbbef61d7091c5db6f29b6ed9ad0f1389e10e60c29a91",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W02/GROW_SU1_W02_Captioned_Model.mp4": "cf538f4d0cdabdc128615e3711c4ae0984995388fd7a122aa648ad706fca2482",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W02/GROW_SU1_W02_Editable_Pack.docx": "fb486dcd75590e9f9c23359ce356610ee365801609fd848835cfae7f3f17bf88",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W02/GROW_SU1_W02_Editable_Slides.pptx": "d742146b1f2df4450a25410a1e74d459eac974993d99a1605eac5a1e79dee397",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W02/GROW_SU1_W02_Knowledge_Organiser.pdf": "5911144fabbda2ea7d80f9884bfdc19c8c75fa107534b437b77991715c43d19a",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W02/GROW_SU1_W02_Model_Transcript.txt": "8435ef18ce6ae1b4e7e9697f74d9d462048d8175a518005324588aec2120033f",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W02/GROW_SU1_W02_Pupil_Resources.pdf": "6eaf5093236d52339271db4458316b86811621ebcdae37413ec41fa1bf59c315",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W02/GROW_SU1_W02_Teacher_Notes.docx": "15a6cdfe01c337ef18ce429c7734f0164f848c27382d56935112de49a43cd314",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W02/GROW_SU1_W02_Teacher_Notes.pdf": "0a357c099a7a5dde6a3a642644c73646d2489ddf1c29ec73e52100d2c37e454a",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W03/GROW_SU1_W03_Captioned_Model.mp4": "32ddd8a8b2827e1ff94dec0ef249ad5a992db4184d0d81ca07d95eeb7346c2ea",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W03/GROW_SU1_W03_Data.csv": "5f559be976495304aa10bcbecac68016f37d689898b8c5b18ce63dc8a6da170e",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W03/GROW_SU1_W03_Data.xlsx": "62e4eeb037894b92700b7aa2de1b21218c4885c2082bdcc3f7ad562e89a8df43",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W03/GROW_SU1_W03_Editable_Pack.docx": "337647fb9eef9a262a572136a4419e7f0fc6080fe550070396c05bfdc06e7786",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W03/GROW_SU1_W03_Editable_Slides.pptx": "c0e33bb052e622b74a215b763cc715f7b6c2ddae47ecd1c4e5f1d4cedf163433",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W03/GROW_SU1_W03_Knowledge_Organiser.pdf": "d64d6a1a877cd8ede4f8ba01b836f1c29f90206d8f7a6435362bcc610fcdf0ca",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W03/GROW_SU1_W03_Model_Transcript.txt": "306323f65b1bf79cda9e25108eab5667f575d0d0171eccf21e80bfaf734e46a0",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W03/GROW_SU1_W03_Pupil_Resources.pdf": "a93fe8291336793dd2e58e3428de866995f79866bce1591135ff9f6421e27d3a",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W03/GROW_SU1_W03_Teacher_Notes.docx": "ced287a00733310763fd4928bf25b3a6c301133673fcaf0472c22cfc5a8992a1",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W03/GROW_SU1_W03_Teacher_Notes.pdf": "7694fc2e0996163b75642b3c994a119a1b7b8b55076ac0a1b8eac05379577e39",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W03/Teaching_Visual_1.png": "fcf5b9b21a64d2a33ed2791b79548a8569fe5f2773e162a7829f3919598a39d1",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W03/Teaching_Visual_1.svg": "aa9cc0f1dd96a80b43d633f2183660f6a06550bc7bd274bf62ae06dc2a011f14",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W03/Visual_Resource.png": "fcf5b9b21a64d2a33ed2791b79548a8569fe5f2773e162a7829f3919598a39d1",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W04/GROW_SU1_W04_Captioned_Model.mp4": "8e412b8c6776fbd63d4873e6d7bff4c134257a67460cbbc607f746f258db9051",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W04/GROW_SU1_W04_Editable_Pack.docx": "64a36272ea6537a6e07d45b42adcf98ed1fe4f2f11df2019c6beccbabb359afa",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W04/GROW_SU1_W04_Editable_Slides.pptx": "0b98905870b9d3b05bfee9bc8c98799ca4d261bbb53fef342189351f8ee9e96e",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W04/GROW_SU1_W04_Knowledge_Organiser.pdf": "a082099cc88a581929d3bfae894b7805d2281f3577e639ae7675825ed828c7da",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W04/GROW_SU1_W04_Model_Transcript.txt": "74bae108b11069e663ce8e46712bb953ae2807c692adb6fc8f1237fd12cf4d67",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W04/GROW_SU1_W04_Pupil_Resources.pdf": "9e4517ccf154b1878db73176364272bc8fc694f4dc96a47a06ec839437f68ba0",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W04/GROW_SU1_W04_Teacher_Notes.docx": "4a42b3f7b45eba3504ce60a4949e4e2c011a4f3d4b3ed24d8f188f3fe0dd2400",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W04/GROW_SU1_W04_Teacher_Notes.pdf": "74c5dbb52a7e6b4a296ec8962533e9b12db7bbeed7c3f0f2fbff071c1e38e0cc",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W04/Teaching_Visual_1.png": "adcc6cdd025c8fc4fd983d6494d492def017b4452cbd2ca4b742eb0088a715e2",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W04/Teaching_Visual_1.svg": "be31bc16d7b27d9567b896da60856a96f5897d0901d9caccee17812fd601aaa5",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W04/Visual_Resource.png": "adcc6cdd025c8fc4fd983d6494d492def017b4452cbd2ca4b742eb0088a715e2",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W05/GROW_SU1_W05_Captioned_Model.mp4": "3275427de80711dec50885848a78e1a4708ac3cbbe5d6b3cc7f6c2087868ffd3",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W05/GROW_SU1_W05_Editable_Pack.docx": "0df2e9d8be026b3266c3a6bc6f1f1735b73eb1356b174bf213f8d2f21b463f6f",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W05/GROW_SU1_W05_Editable_Slides.pptx": "b4937b4671933ec45d5ea6f66befdc215239393d3fdce96faaa622db913219d6",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W05/GROW_SU1_W05_Knowledge_Organiser.pdf": "2b6da725212837d58574d9f2bb24ec7c7a74087fe1e653b7d5eabf4f6136f2f0",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W05/GROW_SU1_W05_Model_Transcript.txt": "c1deac7c6f1ae8a591a5eff027682e4875043d6978d12a16be0026085f95a80b",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W05/GROW_SU1_W05_Pupil_Resources.pdf": "01ead805b20c1a318638d7fe4903bf70721e8b207344045b6be3d95ca297d7e8",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W05/GROW_SU1_W05_Teacher_Notes.docx": "de2ffa1f5b728a15a638dc9429a7ae67f8c8c528b23c50b38d7806912410a4db",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W05/GROW_SU1_W05_Teacher_Notes.pdf": "9475a6cc5a4850a9075b660bd61c3db5d2d3fe58ce11ab3a35926110574d6036",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W05/Teaching_Visual_1.png": "e3e41a4918f05e792c2214855d18a6c6f89f2b7a7a424c3a4d701b7a3f2342a6",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W05/Teaching_Visual_1.svg": "9013971a1fb9b36164e851fa1f1ce9e47f95a62d3d79e8bfd632602a18681bb3",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W05/Visual_Resource.png": "e3e41a4918f05e792c2214855d18a6c6f89f2b7a7a424c3a4d701b7a3f2342a6",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W06/GROW_SU1_W06_Captioned_Model.mp4": "4e599e746cd0a6716a04213ae3475ec99f7e7528fc6695f24f196c349639f699",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W06/GROW_SU1_W06_Editable_Pack.docx": "c281ed3c373a714ae2809edcf67ee6442da55a9ca0679941e42feeb7a014f6b5",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W06/GROW_SU1_W06_Editable_Slides.pptx": "dd22a0b91a6a3783411f1680f48b1a61870e34a35fce3fe74f8d1fb478a4ce1b",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W06/GROW_SU1_W06_Knowledge_Organiser.pdf": "fdefe7ca13cf4cdfc4099e47180b52819c62a1de2fc2702eb09590d5222237f8",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W06/GROW_SU1_W06_Model_Transcript.txt": "91bcb7bb53a628057b05f910f375a8c92ce736ba7665ac2566b10caa9f706c7d",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W06/GROW_SU1_W06_Pupil_Resources.pdf": "23f5aa2f1b86a115ac8f6248e031841303818f886734b8c13ef94bbb441074c9",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W06/GROW_SU1_W06_Teacher_Notes.docx": "91410acf142e6f84af8054d95fa8dfcd68c377ed601cd7b2b50a2e829c0bd817",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W06/GROW_SU1_W06_Teacher_Notes.pdf": "91f34763b34b940c0c8874405755c8a53d0ba6c01512981e328fdf82e43b8a8a",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W06/Teaching_Visual_1.png": "a4697b29bafed2a52207dbe3c95c0c4bf15002da406b41148a926369f0a2dc30",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W06/Teaching_Visual_1.svg": "79e075b98bbde373e9ad8a02616874c2acfee940b34c4794f6d2f9940fbf949f",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W06/Visual_Resource.png": "a4697b29bafed2a52207dbe3c95c0c4bf15002da406b41148a926369f0a2dc30",
        "Humanities/GROW_W27-W39_2026-27/README.md": "d636efe503812cdf675d140b93568cf5f22136521eb2039ee8189e6dff47e3b5",
        "Humanities/GROW_W27-W39_2026-27/SHA256SUMS.txt": "7b59594b27b8d5369b90b726784f70275f2238130d8e10c3461c7f6abd5472f2",
        "Humanities/BUILD_W27-W39_2026-27/CHANGELOG.txt": "2733da52983532a309738468a0b7e9902025cb9e18018059f5c33a39fd538a62",
        "Humanities/GROW_W27-W39_2026-27/CHANGELOG.txt": "68feec6a79029a747bba6a78aab55c196e13a21631c2cfa068f3be1e20f0f2bc",
        "Humanities/LAUNCH_W27-W39_2026-27/CHANGELOG.txt": "9b409ef65c4e2fde23a6174ff711f3dee859db7f2d24424839dd2944c7796935",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W01/LAUNCH_SU1_W01_Captioned_Model.mp4": "223fee075c5b8295242c95a66edd11b701b73edc160ca9fc73d7a7da48c8c2ee",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W01/LAUNCH_SU1_W01_Data.csv": "5e4aac3913e5d2aeb549870cd8855766ef31af63213e65cbf1c3fd6dba4209d1",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W01/LAUNCH_SU1_W01_Data.xlsx": "15eb1241e17839a5754e406e6087f7ab171b0bce55f26f7a3545bc82df0b5772",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W01/LAUNCH_SU1_W01_Editable_Pack.docx": "ad8151480497d68c85e7072243a229769ce931b8526992bc6675c7175f57a47c",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W01/LAUNCH_SU1_W01_Editable_Slides.pptx": "c4d844c0e02c62ddaf7112a9e7f87be69df6ea85ba175face8af12e39b2969f7",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W01/LAUNCH_SU1_W01_Knowledge_Organiser.html": "7be6562956e16fd2d72bc8b0659e7e91fa2edd79f42ffb485b119b1da7ddfd46",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W01/LAUNCH_SU1_W01_Knowledge_Organiser.pdf": "4272e713b1440d08b964fa134082c6f4a7b83d156cb667eaa18aaa36f52b6a5d",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W01/LAUNCH_SU1_W01_Lesson.html": "d688631fd70176aa795c40376add227c8c111ec64971b9031b6badaa8714e45d",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W01/LAUNCH_SU1_W01_Model_Transcript.txt": "1ebe141e3ecf64c80ed84f03969ccbac792685bf42f8c27c85d65f1c9c5a6006",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W01/LAUNCH_SU1_W01_Pupil_Resources.html": "3dd0da529309e3f63495194be6906c54aacf05b207e8075a1845902d383e316f",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W01/LAUNCH_SU1_W01_Pupil_Resources.pdf": "bb2eda97f3173bb2c650f2c37dfdab59b19f359da8b4f97b8a1ee0a36f82c830",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W01/LAUNCH_SU1_W01_Teacher_Notes.docx": "3d26ce25a7eaa60eb64cd857c3d7bb7249eb313ac67a8f2abaed4472a73e151e",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W01/LAUNCH_SU1_W01_Teacher_Notes.pdf": "d13c473f5004bdd2d68c7920e8db1a55f8808c408183b89c92132e179c9b08bc",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W01/Sources_and_checks.html": "29877c91d17404473b4012869c22b7a3ea84ad5be63120e5049cee3d479a0a32",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W01/Teaching_Visual_1.png": "1f125a3fad70fc5b1303f1e90596bec66a17d0f3ffaf965b77fe4d9d23bfac53",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W01/Teaching_Visual_1.svg": "9b0309453187d70ee18be143aeb638b8009049bda219c2ac5fd16a5f9601a74c",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W01/Visual_Resource.png": "1f125a3fad70fc5b1303f1e90596bec66a17d0f3ffaf965b77fe4d9d23bfac53",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W02/LAUNCH_SU1_W02_Captioned_Model.mp4": "66ae4faa850eac033ece7508948b58c931204044049a977823763a15d8b95380",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W02/LAUNCH_SU1_W02_Editable_Pack.docx": "f351577d6e32e7c7bfb880b324d663ee66e00f0271e0975b6b7e54ae6a1aba68",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W02/LAUNCH_SU1_W02_Editable_Slides.pptx": "d18837edbc8a2f2a5403d4e83f36ad1c9a240aabae762d23b994861ff8f2cf00",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W02/LAUNCH_SU1_W02_Knowledge_Organiser.html": "2940b779de567a8aac8deaa4b0ee410694a0f9ae652daaa4805cc0cdcf817c6e",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W02/LAUNCH_SU1_W02_Knowledge_Organiser.pdf": "a8abba765492b6eec4b6df3be34f7dc5cafab6823336ad36e501daf9bb638184",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W02/LAUNCH_SU1_W02_Lesson.html": "466debb38ce5e6acdbcdc3a1d08f4189eb2f0b7b49d1555ab6c92cae41108289",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W02/LAUNCH_SU1_W02_Model_Transcript.txt": "fa24d4d6d533fb4d393e7a8061c1ec14c6540544c898d283d2ba6da1ba28637f",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W02/LAUNCH_SU1_W02_Pupil_Resources.html": "6607f47e85e8c21914661812faaa7b3092327884cda7612666a347dde61b3743",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W02/LAUNCH_SU1_W02_Pupil_Resources.pdf": "19eb93934978239d0927dc1ac9768dc50c06fe66f4ab74f70078f3889be3e79c",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W02/LAUNCH_SU1_W02_Teacher_Notes.docx": "3ea2071c070e1f13cf5618926848d6983d5ce73cf522f6cd03aef03dd7faa2ba",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W02/LAUNCH_SU1_W02_Teacher_Notes.pdf": "3e425c737a8298b9607cf5005c3dad835910aa858dcf761a0697456a4539baa3",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W02/Sources_and_checks.html": "3bfdb8be74a4931b03c73c3d6f623e1af7933f948181e612be70858ef7cdcbe0",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W02/Teaching_Visual_1.png": "b1ba8d8834e6668a033a1f05ef85cf53e3c7c9f341476366f668041e57c465a7",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W02/Teaching_Visual_1.svg": "9ebb881a715d28f33e1a825d4e36ee585a213396b911c07bed0ee28a1454fc5c",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W02/Visual_Resource.png": "b1ba8d8834e6668a033a1f05ef85cf53e3c7c9f341476366f668041e57c465a7",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W03/LAUNCH_SU1_W03_Captioned_Model.mp4": "28029edfcb191f301c417937cf059eefafc5e37ef4166b79b787663789c8397c",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W03/LAUNCH_SU1_W03_Editable_Pack.docx": "156a197301265b180b8a8ac81e23042dad26104eb78e756925f1611fe459b90f",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W03/LAUNCH_SU1_W03_Editable_Slides.pptx": "3f8b693b0ecd2cd64b50a6ca531df68be9b9e0c6d7b1b71c0bc1d8cf02bade32",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W03/LAUNCH_SU1_W03_Knowledge_Organiser.html": "4e6f5a54ad4a590444c1d21b055054a82094f9fa5a55aa4a1af96c61acc1793b",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W03/LAUNCH_SU1_W03_Knowledge_Organiser.pdf": "9bb9741a001e3b02d5ae9e33d9a08ce3f646f023e2cb9f2db63c31a73782621f",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W03/LAUNCH_SU1_W03_Lesson.html": "14e6c922028e16b3aa377ca54ab1a83a308e7dca68a712891c285e7287bd2dff",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W03/LAUNCH_SU1_W03_Model_Transcript.txt": "c63e32b9009b68a1ce4248430b0068b701325b19963db321cbeb80eab69d2fba",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W03/LAUNCH_SU1_W03_Pupil_Resources.html": "9ae1089bfd801b77430d72897651eaba4410d7363d5eede82db6bfbd7e659f98",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W03/LAUNCH_SU1_W03_Pupil_Resources.pdf": "80cdef02da770dbd7d8f3d9da97682329cf84c202419b864fed3d95857c24de2",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W03/LAUNCH_SU1_W03_Teacher_Notes.docx": "84551fd800990f995721c64c6a149b88c04aee97d7a77312cc9f8c731507598c",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W03/LAUNCH_SU1_W03_Teacher_Notes.pdf": "d2eb8bfaaccf013cc10af3f91ab2ec30a87dc9b748c1342d40dcfa9e8225c9d5",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W03/Sources_and_checks.html": "81c9c9ff9dcc195f52f92246cc10cd716fb1b4aee6bde3ffea051d5462985c06",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W03/Teaching_Visual_1.png": "cb1c35d671b004e50a1584a6f7f59c80b492ae3b5c27aba9a71f8ee3d24e7ae4",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W03/Teaching_Visual_1.svg": "1cc263433f04e80f3ca72ab056dc32663d6c195784fd796069146c515ed8cc5c",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W03/Visual_Resource.png": "cb1c35d671b004e50a1584a6f7f59c80b492ae3b5c27aba9a71f8ee3d24e7ae4",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W04/LAUNCH_SU1_W04_Captioned_Model.mp4": "afaef4efbf6fb5a1f1f6245419f74b7fec59c1ba254a58c9999f08b8dabb8c6e",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W04/LAUNCH_SU1_W04_Editable_Pack.docx": "09822d774365f82bd915b577b5cf6ce4a8252d2214cf418ed0a16f8031e27b0c",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W04/LAUNCH_SU1_W04_Editable_Slides.pptx": "dfd131773aaa3af159c6bbc191aa0153461406437c39088e8402d1aaf557eb63",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W04/LAUNCH_SU1_W04_Knowledge_Organiser.html": "a6e0134a5bdec15e6b940fb140540255f7d15bbacb4fb6516d7889a6545b8725",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W04/LAUNCH_SU1_W04_Knowledge_Organiser.pdf": "7832f67c845d0c3efda0492b28192aff90f2ee61a0d5b08c292b6c0c9939725d",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W04/LAUNCH_SU1_W04_Lesson.html": "d5d9f406d55acd52662b011552ecba5ad560e75f7897111776c6b033dd525756",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W04/LAUNCH_SU1_W04_Model_Transcript.txt": "8db6b85dee23dfd7bc7a9f31ee2ba87504005269079bcc59bc3c7b4df7f19c0b",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W04/LAUNCH_SU1_W04_Pupil_Resources.html": "685ac2587f5e0abfd2c9f09207542b120b20b9b3c09074ef0f569a2692e0e741",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W04/LAUNCH_SU1_W04_Pupil_Resources.pdf": "8da1079f3dc75bdf50a02c8ddc2aed0560f339299b55841220262ee631004f08",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W04/LAUNCH_SU1_W04_Teacher_Notes.docx": "a3f6c4f9cb5f6da64a9aa060fce6809adf3f4d013812e3da16ee6393a80fd706",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W04/LAUNCH_SU1_W04_Teacher_Notes.pdf": "b55628296155e388d5fda30820ebe62ffb76c1112585131fc7fdafe6dc7fcff2",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W04/Sources_and_checks.html": "b05876ddf7f80f7319fa1b0b3f49e20187b87ca749fc1f85166b0ea85cec8cd0",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W04/Visual_Resource.png": "47203f71812d19cf3602da19a3a82a73f9c617510cdf9d2b6c9940ed5e687d4f",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W05/LAUNCH_SU1_W05_Captioned_Model.mp4": "459ec0c44b3d41fd95daedbae44d99398fad1a1840582ebb6e116c8bb64485fd",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W05/LAUNCH_SU1_W05_Editable_Pack.docx": "ee6fb8342a3aec3959a8d667f0c3bd394c25223366f5f83153eee230e0a00dc4",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W05/LAUNCH_SU1_W05_Editable_Slides.pptx": "0c79ff61687df027cc40c3f62232c91c514e06d2dd0c11363e5a47799ed67e5a",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W05/LAUNCH_SU1_W05_Knowledge_Organiser.html": "ab7f110871e6ee7c63a8d21c20b12b49b66f5c38693367ff0084a04c64926d02",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W05/LAUNCH_SU1_W05_Knowledge_Organiser.pdf": "fbb2708b0525dadb741cc8f042c4080e0787e6e47930826bcb5c4b8a9065a9f1",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W05/LAUNCH_SU1_W05_Lesson.html": "531974067ae1f24da64d629e96f1695c4d80e52e188a911c5d650d1523d367d9",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W05/LAUNCH_SU1_W05_Model_Transcript.txt": "4eae8b55adaaa42db40945b5e2ec9b210ed3ca966e2d7e68a03d0e1159c632c2",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W05/LAUNCH_SU1_W05_Pupil_Resources.html": "7bc5cb3771c7066972a8cac7d9a62a29721035b7a513026d8a17db3b531a0ee2",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W05/LAUNCH_SU1_W05_Pupil_Resources.pdf": "e7e046348403ba8b169d9eea453c015e572e09168d714921f045f1ea3728f9c8",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W05/LAUNCH_SU1_W05_Teacher_Notes.docx": "d8fd2edf297a6b52239a3cc837fc13e68ac6d14e4ecff2db39edc591cce7a665",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W05/LAUNCH_SU1_W05_Teacher_Notes.pdf": "a1721cf860ce746bd38d1f51a3b618b64959e9fcb8777843d911a8a130cf0929",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W05/Sources_and_checks.html": "dc2bb0e06c96e3c684b1b14be21beb06d7c670c4a7b52a492e55c04d1a6469b2",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W05/Visual_Resource.png": "4facb2f3f70e7ec118b09d93a84cd761698a7ac365ac8334c43633cc9928e59d",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W06/LAUNCH_SU1_W06_Captioned_Model.mp4": "b5dc6922f7561411dcbb1066e6be8a1aea9c848176dfc50aaaf85632c67443f5",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W06/LAUNCH_SU1_W06_Editable_Pack.docx": "0454b707bd56da1055099f1cdda889ee0c3d96ad40185897b867a48a0f8cb24b",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W06/LAUNCH_SU1_W06_Editable_Slides.pptx": "3f6bcc0f7e4e1e3871f21d155287d13f564994f63c6619f1e4ed1fc0e2061206",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W06/LAUNCH_SU1_W06_Knowledge_Organiser.html": "45f2e1ea5821bdd0c38b2bb8c90892ac756f615ab513d3fc1825f5bc4eb6fd01",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W06/LAUNCH_SU1_W06_Knowledge_Organiser.pdf": "e085acb1ca51a66ec61e2785db2878e84d651403833da03ddadb565cd22245fb",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W06/LAUNCH_SU1_W06_Lesson.html": "05b17089118b1e8d8d9491398f4477f224df4bbfd0b6c706aeac8be674140c97",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W06/LAUNCH_SU1_W06_Model_Transcript.txt": "8557f0b96b37c12b4c4d2b068670f24c47e666238b8586d262f320ad8fefa599",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W06/LAUNCH_SU1_W06_Pupil_Resources.html": "5702eda2b9a723956e37be0abff9b71d36880bb2bffac705cc19c9d80d2b7b3a",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W06/LAUNCH_SU1_W06_Pupil_Resources.pdf": "411f8c14aafbedc6225cf71f767afe0107a01a1b0fa444a1ba052d0b6deea300",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W06/LAUNCH_SU1_W06_Teacher_Notes.docx": "f8a0251b8ef2860854a70f3410f6448fd03a663832305dab644e21e2eb8c3dd1",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W06/LAUNCH_SU1_W06_Teacher_Notes.pdf": "4b1f89a0441d54247a79918c3c94753250f88a3d23a75b3f7c98ae492e8d9b6d",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W06/Sources_and_checks.html": "fd389ef2d42c23947542fdcef14250c7f080ef637a5c46fb7a077ed2fba94ede",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W06/Visual_Resource.png": "52a7163cc5ef2299463e95f2512f6414e326d22493a92903052a096f6f0b1a23",
        "Humanities/LAUNCH_W27-W39_2026-27/README.md": "cf39c6f67165f1b6f5c3a0f368385bc1b7babcf17fcfdbfd6d51bca24df98dc9",
        "Humanities/LAUNCH_W27-W39_2026-27/SHA256SUMS.txt": "fbb067847fa74fcf9160deec871d88fcaeefc91ed2368e44b70516cf141cae44",
        "Humanities/LAUNCH_W27-W39_2026-27/START_HERE.html": "dd07b91e212e71e863c96d9a31d489a68f5ea3ec529f50e96f6125251e48eb8c",
        "Humanities/LAUNCH_W27-W39_2026-27/Sources_and_checks.html": "fff2824ac1fa482b7f6640b667be548c56648aa80c9745d1a5ea81871514a2da",
        "tools/hum/dom_oracle.mjs": "258b146a9e85ed3773db915776356bd31fb54defcb1f601b140489f61c4676c6",
        "tools/hum/explicit_document_tags.py": "9fa0d799133e59753848490b9cb052a1872f2204ce520aab6c2e57399812862b",
        "Science/Launch/Autumn2_W7_2026-27/SHA256SUMS.txt": "c03b36ddb50b9d4e626a13c67c33f7d399f6f8d9e94a94133b1efcb42af9bdd2",
        "Science/Launch/W14-W15_2026-27/SHA256SUMS.txt": "0bb93ca935491473b9df0d0f5605f3ea67057c6a00eb78c4925e154b71c8d5eb",
        "Science/Launch/W8-W13_2026-27/SHA256SUMS.txt": "e8c3db8150760d44c9dbac0472200ac8b4043771db89c92dd5665a0232a5c1e1",
        "tools/catalogue/SCIENCE_CHASSIS_CENSUS.json": "d5db848de168f909d8f0032affbb1ba6d8c88f86edbbf0b36b559832e68cc4be",
        "tools/rx3_recommended.py": "5f3d591ecc376f43ed82b4f759155df5fdc85ba315bd9e60c11439cf92c564d7",
        "tools/catalogue/check_title_slide.py": "49815bce6b54d97aed864e403d10bd49d19d886bf5a39cbe7583375ee47ab77e",
        "tools/catalogue/title_slide.py": "3e4e7e8dfa590f3e0a8e24f49939edd9be2d59e4f955aea0935caa003f104788",
        "tools/public_surface_census.py": "310af4565b6b6998e33911352bfbaf37d65497b94d0f03a752d38277f7cdbf0d",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W01/_staff/TA_BRIEF.md": "d28e9ed7ad20dd7da627290a5678ede678471bbc7359d016ee74970321cca8e4",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W02/_staff/TA_BRIEF.md": "e55b49716400e42d4453811db490961d2624954e6f1c09f94bbf8bbf986a78bb",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W03/_staff/TA_BRIEF.md": "9244173372c00c45eb9dd1970f674763b240b6f1e007ae08e8093d8265deea3f",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W04/_staff/TA_BRIEF.md": "bd6a9bcc0f03479fd2b6f7091ff12f1573112b445e791a1da2e3099e808efb99",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W05/_staff/TA_BRIEF.md": "492c7592bca90a896afe9e58dd491d770c3b61f3dbda7b73242ef0a8216e1efc",
        "Humanities/BUILD_W27-W39_2026-27/BUILD/Summer_1/W06/_staff/TA_BRIEF.md": "3550dbc1a874d30b20a3f3da7ac0e8aca636ae4e62e5440db6d839f67917a7ec",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W01/_staff/TA_BRIEF.md": "e4677335086a339d74bfc5d4b275944696e8836fe84b09a117e2ee5984f68149",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W02/_staff/TA_BRIEF.md": "613953445ba2e9ea8ec02e43728ba0300d31cb62de3c2049470ebcbfb228ba79",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W03/_staff/TA_BRIEF.md": "f3490c954df66e312a88faf31dfe19094d364605a3e63fd6a869312b26de4c0b",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W04/_staff/TA_BRIEF.md": "f1d5c286f93baa83a0ca198384ece5d7bd80103f406be659405e77bc34ece4de",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W05/_staff/TA_BRIEF.md": "b6081f08a99f1e0d8acd251694b0e5d349556538ac4498901cfa715e2252386a",
        "Humanities/GROW_W27-W39_2026-27/GROW/Summer_1/W06/_staff/TA_BRIEF.md": "e0b8e34e888371d2b5ead9f052b1cfccde69cf3ed59ef92f2d6914b143e0f271",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W01/_staff/TA_BRIEF.md": "f5a569244b7d84b8a7ed997e60d09e1a4a9679515413a20a1cfa7977bfe9b0f0",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W02/_staff/TA_BRIEF.md": "e380fed313ec542920d02391e7b099aea4b4b202c3916ebd311ab786420d5563",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W03/_staff/TA_BRIEF.md": "f9b7ebe4181d3c7a498852f67be08554f6a127487b68617145a7b43cb246b074",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W04/_staff/TA_BRIEF.md": "cb817fafa40bfb3934bcf892f88e5ec3a072af8dec6b526eb5fea0d4069ac506",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W05/_staff/TA_BRIEF.md": "8f7087fd172849f7462ea5cfc1818f05b97a2bab24d507b6662ef2b3ef28e5d5",
        "Humanities/LAUNCH_W27-W39_2026-27/LAUNCH/Summer_1/W06/_staff/TA_BRIEF.md": "4715d058a4c65e3b7b15c60196b9481159ca445d7bb82fa7697d99d17f47923d",
        "Science/Build/W27-W34_2026-27/_staff/SCI_BUILD_SU1_W01/TA_BRIEF.md": "4d736ec23552cdd162ebfdbd62704e8720731f9005b9d74811a4a41768a9fd13",
        "Science/Build/W27-W34_2026-27/_staff/SCI_BUILD_SU1_W02/TA_BRIEF.md": "9f2180e95614a4d1bff62304ef89fbdb9734f0b8cc11ae30cd4325a0cd76b7d5",
        "Science/Build/W27-W34_2026-27/_staff/SCI_BUILD_SU1_W03/TA_BRIEF.md": "f0ebe46c6820c0c5433fb1030e08a0784760b303288ea649517a8a1c759e3115",
        "Science/Build/W27-W34_2026-27/_staff/SCI_BUILD_SU1_W04/TA_BRIEF.md": "8add803611c31bebd59c5f2891e6634b339bae29d60e3c095052bef2837cdecf",
        "Science/Build/W27-W34_2026-27/_staff/SCI_BUILD_SU1_W05/TA_BRIEF.md": "97f262d1e068199ad7cf6e23712a0ac51d63c95ad9cde71ae6cc932a7068dc3f",
        "Science/Build/W27-W34_2026-27/_staff/SCI_BUILD_SU1_W06/TA_BRIEF.md": "9b031cf913ec3a373a98a5d4e741c0f079b8330fe086d94ad386a0e68c3216fc",
        "Science/Grow/W27-W32_2026-27/_staff/SCI_GROW_SU1_W01/TA_BRIEF.md": "63546c8c2bc40552ac0250f1644fd0c96259a7954afe11d18dcbe35ad263d469",
        "Science/Grow/W27-W32_2026-27/_staff/SCI_GROW_SU1_W02/TA_BRIEF.md": "abc8100fe5feb68c92d56a4c11bfe20eb428395b5772a5ab3a41ef4b947dc2dd",
        "Science/Grow/W27-W32_2026-27/_staff/SCI_GROW_SU1_W03/TA_BRIEF.md": "76f9d9a3607f7a11ea6d8b7a3fd592526d6cd66e2442be3e6236a16906261775",
        "Science/Grow/W27-W32_2026-27/_staff/SCI_GROW_SU1_W04/TA_BRIEF.md": "e9e1e319978e7bd889641aa15718f7229e9ca61e6a8c80290d700de8d0e7c86e",
        "Science/Grow/W27-W32_2026-27/_staff/SCI_GROW_SU1_W05/TA_BRIEF.md": "9be3667d9606e8447442f3d1493ba3312cc29b6e125bdb2ff18c26d9b85ea729",
        "Science/Grow/W27-W32_2026-27/_staff/SCI_GROW_SU1_W06/TA_BRIEF.md": "5dd50bfc74359e194f61a91a12d3553fbe7efbd05519ce07a8267dcad2ab1512",
        "Science/Launch/W27-W34_2026-27/_staff/SCI_LAUNCH_SU1_W01/TA_BRIEF.md": "d2628e2dbc7221fe6963df0b5124d450062331a24b6e3e4d792664a61def054a",
        "Science/Launch/W27-W34_2026-27/_staff/SCI_LAUNCH_SU1_W02/TA_BRIEF.md": "5ba509eca808b5b5b7cd7f8d9927faa0edd7bf1061427996550387c214d7b3a2",
        "Science/Launch/W27-W34_2026-27/_staff/SCI_LAUNCH_SU1_W03/TA_BRIEF.md": "846727993e3adb2eb0ca707c95987c9491e52e40c8675cc9a321503ab7b269f5",
        "Science/Launch/W27-W34_2026-27/_staff/SCI_LAUNCH_SU1_W04/TA_BRIEF.md": "5ead0d772a3544c366d0c93b9e50a50f368f7823c9c08270198cb54b1008396c",
        "Science/Launch/W27-W34_2026-27/_staff/SCI_LAUNCH_SU1_W05/TA_BRIEF.md": "d0fa0a5a9593dd145cbe56c618da6a288cf9c2897b971778e20ff42c1cea8647",
        "Science/Launch/W27-W34_2026-27/_staff/SCI_LAUNCH_SU1_W06/TA_BRIEF.md": "8b6313307fdafebe8a2d6d9efd47b2ae3dee3f088a6bcb90497fdb2b835b3cbd",
        "Science/_staff/PROVENANCE.md": "4bc74f9bf2aac0a9a1fef7f6c1410ba835173ee622b90ad4370385b71b50f79d",
        "Humanities/Teaching_Packs/HUM_Autumn_1_LAUNCH_Reviewed/LAUNCH/Autumn_1/W01/LAUNCH_A1_W01_Lesson.html": "5f1ab114ecaec7c7a8a56c576af7a8f14f70ff70866465926e55a4aa98ef87ae",
        "Humanities/Teaching_Packs/HUM_Autumn_1_LAUNCH_Reviewed/LAUNCH/Autumn_1/W02/LAUNCH_A1_W02_Lesson.html": "9055d34c0069bfc0a19179370164133e4c35f5e50a5f5cf77e9ba18fe84666ac",
        "Humanities/Teaching_Packs/HUM_Autumn_1_LAUNCH_Reviewed/LAUNCH/Autumn_1/W03/LAUNCH_A1_W03_Lesson.html": "b093859c48180274b680f1e35d4afb78a309d1099d48fe6fccd51b461d3e232c",
        "Humanities/Teaching_Packs/HUM_Autumn_1_LAUNCH_Reviewed/LAUNCH/Autumn_1/W04/LAUNCH_A1_W04_Lesson.html": "bdfd44034f439ae5181c17bfe78e6747af340bb3d15fb0739e99c9de75aab49b",
        "Humanities/Teaching_Packs/HUM_Autumn_1_LAUNCH_Reviewed/LAUNCH/Autumn_1/W05/LAUNCH_A1_W05_Lesson.html": "f95a2eb84b151fe03a0a5fad3a98bcc5aafce8f83c7677b8c8681de3b5a0d7af",
        "Humanities/Teaching_Packs/HUM_Autumn_1_LAUNCH_Reviewed/LAUNCH/Autumn_1/W06/LAUNCH_A1_W06_Lesson.html": "35e73d60a56b324de4908b19b16522f39defcc8dfba5cb0d90abb2156bffe006",
        "Humanities/Teaching_Packs/HUM_Autumn_1_LAUNCH_Reviewed/LAUNCH/Autumn_1/W07/LAUNCH_A1_W07_Lesson.html": "dbc6f3109dd6265e517cb0566e1f6de0bf5b784bbfea423df5384981059382de",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W01/BUILD_A2_W01_Lesson.html": "a1c16ce481a960e243e89371550357640648760cf1d6e5dd0d45b89be8d85bdf",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W02/BUILD_A2_W02_Lesson.html": "8e6b2f73511aaa359a5605929757ae19a078c6e01584ffdef7d4f77b68a88c9f",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W03/BUILD_A2_W03_Lesson.html": "d40fe5863e5cdaaf70ab0ffdf9f4829377e2d35b74a9d5e455385e7a232bc9c8",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W04/BUILD_A2_W04_Lesson.html": "2b304ba13036e4d205e6cdaba6c7778e84b8ccbc42d0367ea75fe13db225e7a0",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W05/BUILD_A2_W05_Lesson.html": "79900fa6d3f0d3821436e68baf359d47f039e7038e8ec8abe5b1ade0695a0ac4",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W06/BUILD_A2_W06_Lesson.html": "bbbf137d46c3aac3fb11ac1b82f3bd425e949953d95e2184590b54a854db159f",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W07/BUILD_A2_W07_Lesson.html": "495189e883e2a78a6e24fb3a8005aa4866f5e382fd0afa793d9b48e0b856fd4c",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W01/GROW_A2_W01_Lesson.html": "15e63b281875f6d62636a9b619abd954526d6c31318687510dbab09271e91e39",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W02/GROW_A2_W02_Lesson.html": "d4027f9992d0c3f7413e8741916d43159c074f712a79dd04bdd1613f800ca556",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W03/GROW_A2_W03_Lesson.html": "663ff01c19bde7cce9cd46596b2b329e167501cdff570f9dbae6ca1fc9ee12b3",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W04/GROW_A2_W04_Lesson.html": "0395590993c36cefd35e3f8ad9b1cb9220f60f09b9eebf3cabfeffcc64e5f735",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W05/GROW_A2_W05_Lesson.html": "a2b7242f2c720312b8d75fd3bd3fbf61d5d79df41ef9aca03060e8e656cc621b",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W06/GROW_A2_W06_Lesson.html": "a85daba32d269cfae3347c0a731a1778560bdcae0e0388538f88863ca2601a6e",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W07/GROW_A2_W07_Lesson.html": "5124e543efd5f8452ef18f7cba460aa230dd2d52681107de1e59f0ef8f6f7d65",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W01/LAUNCH_A2_W01_Lesson.html": "5dc5be4aee51879803a1da926b42b222d24c9993472128cd0c3d812ff32d5e9e",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/LAUNCH_A2_W02_Lesson.html": "3ab7cd756a478bafcae91b0144e2b5478e48c8f4af14a292c204defe140970f2",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W03/LAUNCH_A2_W03_Lesson.html": "ed798926fc9029b1e89633cf6aef8ad0b539fd0f85e1bd46b14eaef6ab70816d",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W04/LAUNCH_A2_W04_Lesson.html": "018a35512e73b58a24506983e7f33e502dc03740001f9c6fe07176fc2d62f1d4",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W05/LAUNCH_A2_W05_Lesson.html": "f292ac63fba414206333dffd3869de2657c37036bbfa757de2c9a0eee368760f",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W06/LAUNCH_A2_W06_Lesson.html": "14727c333c6cefd5f7131733cefca33d66c78affec110830e2c42791f1c759f7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W07/LAUNCH_A2_W07_Lesson.html": "facb9ac110bb65f343fda3d2f13bdf384272a40b3f8be62d96d135817b2b7e47",
        "Humanities/Teaching_Packs/HUM_Spring_1_BUILD_GROW_Reviewed/BUILD/Spring_1/W01/BUILD_S1_W01_Lesson.html": "2482e33c71758259071faccb8a86bf92a16b7479d52dd455e5be825bc8e30832",
        "Humanities/Teaching_Packs/HUM_Spring_1_BUILD_GROW_Reviewed/BUILD/Spring_1/W02/BUILD_S1_W02_Lesson.html": "b1d74778f32805a542dd0e0940cc0dae4d302c4123f1bbc6fa0826dce7216c0a",
        "Humanities/Teaching_Packs/HUM_Spring_1_BUILD_GROW_Reviewed/BUILD/Spring_1/W03/BUILD_S1_W03_Lesson.html": "a74189d804d9d9775eb3750288a98ee22cd609d84c193f39ede86a682f5fc17d",
        "Humanities/Teaching_Packs/HUM_Spring_1_BUILD_GROW_Reviewed/BUILD/Spring_1/W04/BUILD_S1_W04_Lesson.html": "60dcb5b38bf870de9407ba62dd01051ac846930ced03934d9bde0e64fef7500c",
        "Humanities/Teaching_Packs/HUM_Spring_1_BUILD_GROW_Reviewed/BUILD/Spring_1/W05/BUILD_S1_W05_Lesson.html": "98f10c504abd66edae4137be1256783e74cf56f988f95009f5e5cd2a9f0ce8b0",
        "Humanities/Teaching_Packs/HUM_Spring_1_BUILD_GROW_Reviewed/BUILD/Spring_1/W06/BUILD_S1_W06_Lesson.html": "4aa5584d5e7ca92428eaf44ee58648c8e1361124c8770003c3aa56a5864f7eae",
        "Humanities/Teaching_Packs/HUM_Spring_1_BUILD_GROW_Reviewed/GROW/Spring_1/W01/GROW_S1_W01_Lesson.html": "f2e5f4ad118f8b8ce7a17cdbaffd012de098b4f5f7b429513e48bc715fa17fb8",
        "Humanities/Teaching_Packs/HUM_Spring_1_BUILD_GROW_Reviewed/GROW/Spring_1/W02/GROW_S1_W02_Lesson.html": "9724df4cbffcb8f1a929ee846bd2d687581c342ba5fc76c224b35f2b4ba84443",
        "Humanities/Teaching_Packs/HUM_Spring_1_BUILD_GROW_Reviewed/GROW/Spring_1/W03/GROW_S1_W03_Lesson.html": "9c37369db31d991d5df7f1059547fd25affcae1cecbc8620622b41eee25d7b35",
        "Humanities/Teaching_Packs/HUM_Spring_1_BUILD_GROW_Reviewed/GROW/Spring_1/W04/GROW_S1_W04_Lesson.html": "f7bee9a72abd1eaec0e1e5b6ade07dc25c782f797d31933e1f9b77152c3ebb6f",
        "Humanities/Teaching_Packs/HUM_Spring_1_BUILD_GROW_Reviewed/GROW/Spring_1/W05/GROW_S1_W05_Lesson.html": "a0538117414c82c5450fae8fc1776472bffe34359071dbcb72a03814047df097",
        "Humanities/Teaching_Packs/HUM_Spring_1_BUILD_GROW_Reviewed/GROW/Spring_1/W06/GROW_S1_W06_Lesson.html": "3f15bd4e99708fbe66ef8aa1cfb8d970588abe9af101324b31849c26fc87e66d",
        "Humanities/Teaching_Packs/HUM_Spring_1_LAUNCH_Reviewed/LAUNCH/Spring_1/W01/LAUNCH_S1_W01_Lesson.html": "55b570e7070c1f9af8b570cd5fd5d4613c7135d1d6c1bdf8066416799da003b2",
        "Humanities/Teaching_Packs/HUM_Spring_1_LAUNCH_Reviewed/LAUNCH/Spring_1/W02/LAUNCH_S1_W02_Lesson.html": "2578e4873ac34d541c8269174c1dd84b7e11e928240115a778d5b01719f39bdc",
        "Humanities/Teaching_Packs/HUM_Spring_1_LAUNCH_Reviewed/LAUNCH/Spring_1/W03/LAUNCH_S1_W03_Lesson.html": "3300ac68f11af9cda9f161e02031f18c5737e0a06f453f29e2565ccca5c39c01",
        "Humanities/Teaching_Packs/HUM_Spring_1_LAUNCH_Reviewed/LAUNCH/Spring_1/W04/LAUNCH_S1_W04_Lesson.html": "fb4904a633b51bd7e1b118415a373f241b2fd96e048c1c2dd0f4e51d6647f42e",
        "Humanities/Teaching_Packs/HUM_Spring_1_LAUNCH_Reviewed/LAUNCH/Spring_1/W05/LAUNCH_S1_W05_Lesson.html": "ba6e045a160aa8df7ef4cf2233d30451e725eba82b6eba3c5aa550d47372b863",
        "Humanities/Teaching_Packs/HUM_Spring_1_LAUNCH_Reviewed/LAUNCH/Spring_1/W06/LAUNCH_S1_W06_Lesson.html": "226bcb9a46eefcc248521ae4b8ca8148bb1017dc335776b0656c054237129668",
        "Humanities/Teaching_Packs/HUM_Spring_2_BUILD_GROW_Reviewed/BUILD/Spring_2/W01/BUILD_S2_W01_Lesson.html": "5ca95456c016e586a970108fd53bbcfb0cf1724db1a7e11907b2c2451ad0a55e",
        "Humanities/Teaching_Packs/HUM_Spring_2_BUILD_GROW_Reviewed/BUILD/Spring_2/W02/BUILD_S2_W02_Lesson.html": "72590065a98eccc42d4123b2392c973472f095d87a584c6df0f76503fcadbc31",
        "Humanities/Teaching_Packs/HUM_Spring_2_BUILD_GROW_Reviewed/BUILD/Spring_2/W03/BUILD_S2_W03_Lesson.html": "06d731dbc610e50e6b46dfe9f71385beb8e92a268be3bdf8d5399bffa64ae60d",
        "Humanities/Teaching_Packs/HUM_Spring_2_BUILD_GROW_Reviewed/BUILD/Spring_2/W04/BUILD_S2_W04_Lesson.html": "4de5f2ef8ff474334ec7ec48307704cc4468655f100a65bffc8b244ac7285219",
        "Humanities/Teaching_Packs/HUM_Spring_2_BUILD_GROW_Reviewed/BUILD/Spring_2/W05/BUILD_S2_W05_Lesson.html": "db63df0d9e111332d9a6859ba5a8b5a1714ce724f1d847b1314efbd52e826085",
        "Humanities/Teaching_Packs/HUM_Spring_2_BUILD_GROW_Reviewed/BUILD/Spring_2/W06/BUILD_S2_W06_Lesson.html": "9b54d696d4de412fc6ad4ceabf8bc91b283a405acebf978a566652208d075ca5",
        "Humanities/Teaching_Packs/HUM_Spring_2_BUILD_GROW_Reviewed/GROW/Spring_2/W01/GROW_S2_W01_Lesson.html": "9d93b0de8ade11d33abea62f2766664ac7589418694403a2829d375411498d8f",
        "Humanities/Teaching_Packs/HUM_Spring_2_BUILD_GROW_Reviewed/GROW/Spring_2/W02/GROW_S2_W02_Lesson.html": "023ecca14955dfcbd1b13cd8d845ce54e98961add7f9bc104d8283107f5b1105",
        "Humanities/Teaching_Packs/HUM_Spring_2_BUILD_GROW_Reviewed/GROW/Spring_2/W03/GROW_S2_W03_Lesson.html": "7d95b4c0d60beede6d07eb3bc69570f6a0c020cf102f3f89d721bc24f216e8e7",
        "Humanities/Teaching_Packs/HUM_Spring_2_BUILD_GROW_Reviewed/GROW/Spring_2/W04/GROW_S2_W04_Lesson.html": "dfa7b5383aaff4c49293fc503ab5a6ee370ce80065c6690ed72c349f8648343c",
        "Humanities/Teaching_Packs/HUM_Spring_2_BUILD_GROW_Reviewed/GROW/Spring_2/W05/GROW_S2_W05_Lesson.html": "698a6096c4c6bcd51bcd3c1066c2b8ad2ce6d6b93b8e45b0e55e8ed6319e3a33",
        "Humanities/Teaching_Packs/HUM_Spring_2_BUILD_GROW_Reviewed/GROW/Spring_2/W06/GROW_S2_W06_Lesson.html": "0de35a96243bbad825f4291d4a28561dd14d863ceb5c92206537a58b23c26d15",
        "Humanities/Teaching_Packs/HUM_Spring_2_LAUNCH_Reviewed/LAUNCH/Spring_2/W01/LAUNCH_S2_W01_Lesson.html": "dcf1838d414e806b84bcae5df533f9471d7a8b0be0cd2c0852349b64ab866622",
        "Humanities/Teaching_Packs/HUM_Spring_2_LAUNCH_Reviewed/LAUNCH/Spring_2/W02/LAUNCH_S2_W02_Lesson.html": "6d85a5671d4c7ae280b59cf02cc2b8c593339350807e225d4b7714997b2e4039",
        "Humanities/Teaching_Packs/HUM_Spring_2_LAUNCH_Reviewed/LAUNCH/Spring_2/W03/LAUNCH_S2_W03_Lesson.html": "8d266858aae0337432f84c456fb0c8a675de36fad06c25d03ee732941da48991",
        "Humanities/Teaching_Packs/HUM_Spring_2_LAUNCH_Reviewed/LAUNCH/Spring_2/W04/LAUNCH_S2_W04_Lesson.html": "91baee0bb8cad5c48fac86615263c48173496d570df349252dea042463e9d93f",
        "Humanities/Teaching_Packs/HUM_Spring_2_LAUNCH_Reviewed/LAUNCH/Spring_2/W05/LAUNCH_S2_W05_Lesson.html": "e93fe22e4ee0db3d7fd05321521d804e3192d7f4f1299c14f42d523a00d284ea",
        "Humanities/Teaching_Packs/HUM_Spring_2_LAUNCH_Reviewed/LAUNCH/Spring_2/W06/LAUNCH_S2_W06_Lesson.html": "d10a5832ac7b86be298e4b08d83f3f426e6731a118287512aa94c2a187bb6475",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W01/BUILD_RE_A1_W01_Lesson.html": "6120f11ef73139427c72d16455a1578bcd9d41fc758073c43a647322139e5e84",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W02/BUILD_RE_A1_W02_Lesson.html": "32b655ec62d74cada8a009ddca5b0f4285abdb48e1c94eac598cb66d51267952",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W03/BUILD_RE_A1_W03_Lesson.html": "6ca005d877400b6893caf1b7e793c73f9c206e2fa29b25abadfae9fb9baf9b67",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W04/BUILD_RE_A1_W04_Lesson.html": "90b96500f6edbb3b918b7bfaded3f9f363d63dd7b2e615ec40b7fbb47cae5592",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W05/BUILD_RE_A1_W05_Lesson.html": "8bfead9a8ccd03a143697e997fdb2e571b96573657b3dbc32890c01848c8d7a9",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W06/BUILD_RE_A1_W06_Lesson.html": "47503b698f9f8e3177adcf855442bd50636ed5c363f19456c22e0800236e5152",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W07/BUILD_RE_A1_W07_Lesson.html": "c6e1debc5ebe82bc0d5e008cbbdac217cd5ffb7b045a6d4fa45d4bed74b0d62b",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W01/BUILD_RE_A2_W01_Lesson.html": "51d8023fe37567838c7ef5b0e377b227a52b0cebef8b3f07afbfb1fb1a69394d",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W02/BUILD_RE_A2_W02_Lesson.html": "52e8974f682baec2f8fb34ebf5d8087b95c03daffe82a1a2c2e7458b9e93bf28",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W03/BUILD_RE_A2_W03_Lesson.html": "5e4d672e77b78ddaa0204dd6bf0e89078728a71de1afacc18fc278a59d65ad01",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W04/BUILD_RE_A2_W04_Lesson.html": "c21d501faa52598a8fe87ae0c8ade2d6fdd273182cef2ae20df29ad2ba302d2f",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W05/BUILD_RE_A2_W05_Lesson.html": "515595c44b56e584627f847a587e83243d8049fac9dd651ffd7795c320bba0d6",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W06/BUILD_RE_A2_W06_Lesson.html": "789de9f9b1e1987b7b69eb7ad8751307b44108c6266a2954c198798d0fe41c7a",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W07/BUILD_RE_A2_W07_Lesson.html": "8f9bad8798406811142c11c57e3b4e7d8c19e13e8a1017274cfe2a735fe67a85",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W01/GROW_RE_A1_W01_Lesson.html": "107d230da08bde88fec3b03d6e29b40784c67e4f787adc9bf9c93e8f42a4eba2",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W02/GROW_RE_A1_W02_Lesson.html": "40f2f7f7f235ac0d302e1ebe41e99470e6a1b27ae460c099a388994cfe78669c",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W03/GROW_RE_A1_W03_Lesson.html": "96cdab5f4ee79e2a12ddd84f0178ed88cad0647d73fe361d584db43811f7f23a",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W04/GROW_RE_A1_W04_Lesson.html": "fdfae07fe2feacf017787ccdf2feac14cc8fa621a1aa62604420d615f630f5f2",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W05/GROW_RE_A1_W05_Lesson.html": "d7761c238790e21249796574887cc4fecc01e4d52b5af4154266f972dc6fb37e",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W06/GROW_RE_A1_W06_Lesson.html": "fcbcef20ba801a22fe52ba8dc7eee9fafafc47182db8a40047908436d678f579",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W07/GROW_RE_A1_W07_Lesson.html": "b2d87e32fff13bcef7aa5e4048df815dd19865a6b54313ddc81eb5c85b947fb0",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W01/GROW_RE_A2_W01_Lesson.html": "fb65f1586b54091998c873384d2220e350d6dd35996ab2e1c0ed2277b24e9cb0",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W02/GROW_RE_A2_W02_Lesson.html": "f003b991143ed389fb6906ba86d6786e299110ae9392729f9f6b0c98fa7c5663",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W03/GROW_RE_A2_W03_Lesson.html": "236222756ee58317ec9682321380a991ef2023ec70d0b7c19b5923ff64f4b9af",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W04/GROW_RE_A2_W04_Lesson.html": "35ebb0a72043e0e634770c57d62119786557985959dbb42f46363effa6df4fdf",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W05/GROW_RE_A2_W05_Lesson.html": "f82948b1a1596dc0873fdb1304acf5b05e20a83d1724e94775d2fd79d23bb666",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W06/GROW_RE_A2_W06_Lesson.html": "2fb6439e5f500c59d62478aa533531ca17ac821fb18b67a0a1d78c24625d7269",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W07/GROW_RE_A2_W07_Lesson.html": "bdea643384ee2df8e375fd793621bf391f0f428c0d4ff6b5dfb0cd3d7b304783",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W01/LAUNCH_RE_A1_W01_Lesson.html": "45ed365695f99c6965d56a00d1f007bfe90395ad03288cea0f7661cb84392472",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W02/LAUNCH_RE_A1_W02_Lesson.html": "d0e5863c27f12c9b252bce4b869c57fca10e85a23b0791949a6f9f29bed67a6e",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W03/LAUNCH_RE_A1_W03_Lesson.html": "b1bad16ec2c426bb2a88b77df29cba5e2b94afb80d2d0e140975019487d1df86",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W04/LAUNCH_RE_A1_W04_Lesson.html": "240e61b9ceaca4ae77cd199a27297fdc810aaa736b3ad216b2250747440e5480",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W05/LAUNCH_RE_A1_W05_Lesson.html": "681f3d41f7b37cae7bc4049d965c9f46c5e38cc619881abce403fb6fc1755cf8",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W06/LAUNCH_RE_A1_W06_Lesson.html": "0d5a0a71d58a4715ed30b644c08ef7feaeb43aec99ae7ca593f096b6d347ba15",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W07/LAUNCH_RE_A1_W07_Lesson.html": "335041a08d4094428b755c4f70e37f2fa46e55254978d189bdcca2ffc99aef2d",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W01/LAUNCH_RE_A2_W01_Lesson.html": "61d368e16d5848253677a554f1071084ea88407c40d4c8d3cd6c40501396ca8c",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/LAUNCH_RE_A2_W02_Lesson.html": "c70a5941a35f28d163a49286a1c93f72626c2afc9d74655833336b1fd9a40ae4",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W03/LAUNCH_RE_A2_W03_Lesson.html": "962dc70295083424236b16615432c7572ab34ed03e02eb477b6cf172d04af0b0",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W04/LAUNCH_RE_A2_W04_Lesson.html": "fbdeafb79997d142e7cd004d9b21af62ea162df778b64c73ba0e290aa906512e",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W05/LAUNCH_RE_A2_W05_Lesson.html": "2ba488d168cdbb7efc50ad018590fd8bae1bd6af7ce83826ab039f82ef5e6651",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W06/LAUNCH_RE_A2_W06_Lesson.html": "ae521ec05c1d2422b1fc850d34d291c528632c67b10f705eb2af97a7a48ce84f",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W07/LAUNCH_RE_A2_W07_Lesson.html": "79a92af856b83dd7961316d1f6a953b320c4689ed25d467e40128a89938c47a4",
        "Science/Grow/W8-W13_2026-27/SHA256SUMS.txt": "3bd2c6ea90c2ee8071c6ae92ab8136be3541d05a16f4f94768431f819c5b152a",
        "ASDAN/Consent_Aimee_La.html": "fba7cf591575cee56f8c8d0ce77d2f03062a4331452c3ff59049310da2780243",
        "ASDAN/Consent_Aimee_P2.html": "9f2c79180c0e6fafda27db94028c53576e3095f80b8b950bf20aa2c6336f1f92",
        "5_6 Local Choice/Rivers/L1e_Final_Briefing.html": "36c042c860537077496228e60939250cff49f9026a69c225b1a4d74d6424156a",
        "tools/liveteach/lt-pick.test.js": "2dc2ed2e3cd21c315f4dd3d7b9000cf6a4b05b299cba8941a5f64db138e76c98",
        "LIVETEACH_LT1_CONTACT_SHEET.md": "364c10fc887179c0ae28bec0919146c64f4ba5960026b213d732263c047cf98c",
        "LIVETEACH_RESIDUE.md": "5a18069638e4bbfb6a4da111f68e4ac3a17f5de4c8aead731d718f794d89e400",
        "404.html": "08abbae83ea2e304b14ff8470651fb75de7f5c0edd2a6364ad739afcffaac53c",
        "Build/README.txt": "84aa743004ececee3d3e9aedc295f0afc0f686124dd1b2f2f422b38c7b282a61",
        "Games/Cup_Final.html": "ba96143c03cde6a4b6c0e54b7e0b478877fde1070ef03051c7965c5dc6d1aa68",
        "Grow/README.txt": "9c2c46c4ebfb56c1ae99c7c20ee2bb73a623a3525c8f3daedf718599b7e7cfc6",
        "HANDOVER.md": "b2e4979f17db2ac9dcf2ed8eeb3461ffbdba19ad8713a40b33388132c18381ce",
        "Humanities/BUILD_Scheme_of_Work.html": "87769767e53a21544429d0b5ab7717f7f2cc30edd8a8e077af02c100e9cf1d98",
        "Humanities/GROW_Scheme_of_Work.html": "180504260c1ff98b2596eb6e74226c0dacd291e6567b1a5fa80cf5967b128e17",
        "Humanities/LAUNCH_Scheme_of_Work.html": "fb64b82078bed7b3b3f46833f171cc24ac26e16fd2440a9c1d5d114cacfd93aa",
        "Humanities/Pathway_Tracker.html": "7bcad2895cb7f0ee15e64f9d4f33de6e6aef4464a74ea55ee5055f1d2b432087",
        "Launch/Art_L1_Colours_Lines_Like_Me_v5.html": "7218c677193750c4b7e4d7c542736dbf6d3f413dce931921f16210e594f5f69f",
        "Launch/Art_L2_My_Identity_Picture_v5.html": "058540b4dfc57ebda2d9c41cbf8a40f9701a66964729ded273a56ae8500e4641",
        "Launch/README.txt": "d298bccc19f2dc4318a5c5e0a9cdd79b81a7bdc7d20c9d07237b069335ac3f50",
        "Launch/index.html": "997eab91b19a7476cf67c81338b6e23932391bcfe2fefaa1d93b917b36335749",
        "LundyLoop/2_leadership/Head_Office_Summary.html": "678b60a87e878f8636600e8ee751909f4cd3491d41282e4cad00e9d53d97581f",
        "LundyLoop/2_leadership/Loop_Walk_Logger.html": "957bccd7deb0ef2ff54a7c628849bf33f18c07274a1cc7786cae5a967f3055cc",
        "LundyLoop/2_leadership/implementation_plan.html": "1641bf743e49a10414170a0cf190ae9758a5273c7b7cbc9120041aab6c42c5f7",
        "LundyLoop/2_leadership/policy_alignment_matrix.html": "0c3028e51fdad33b163abd906536fef43c29111d42816feffc2fa21ab600c71c",
        "LundyLoop/2_leadership/qa_coaching_sheet.html": "a86b54bacac3c4d5984d5c6750d2e488d5e2b713caa9a86729bcf2c53482901f",
        "LundyLoop/3_subject_guides/art.html": "9de2ed9bc34e0886636f17a9c3df0c4c4b97dbcf3c4f945d688818b7fab2a9a5",
        "LundyLoop/3_subject_guides/asdan_pfa_assessment_companion.html": "44a75d4b71343c5752ed51991e95480287c5a7ef7a559d95d419c8a870fd190d",
        "LundyLoop/3_subject_guides/d_t_and_food.html": "22731c5fdb9e564b766a299541591fbdc774696d1ba9879ad3b21866325238e2",
        "LundyLoop/3_subject_guides/english.html": "6caaa7e80b9c842aa07e17b81b55ab359c855de3eef1588676a8f1644a376cfd",
        "LundyLoop/3_subject_guides/humanities.html": "e5ce252ac77bccff682c3fab672fcb2ab2f022586b2c02e1b189c295b8f64849",
        "LundyLoop/3_subject_guides/mathematics.html": "1ed1f7886102da5e9b4baf1c9dc50b2ec442ea1ce56022e21dd4163e785f45f5",
        "LundyLoop/3_subject_guides/music_and_drama.html": "490525c590790b528422e75e1e3ee4fa08f126d736af67332b798bb056d12524",
        "LundyLoop/3_subject_guides/pe_and_outdoor_education.html": "b0b34da62e1c51d753578b0c0f4dcd2ea81a9ee1e0ecfdab64ba765da172c2d6",
        "LundyLoop/3_subject_guides/pshe_and_rshe.html": "4fe7958c91c6da54e970601ef00ca00034142da8c9115a5bf788c0a331ff2aa7",
        "LundyLoop/3_subject_guides/re_and_citizenship.html": "10852e9190c8cbb0778999aadbfb5ffc2d707f3bfe13d507ac25964aaf1e9ab2",
        "LundyLoop/4_send_and_pupils/Loop_Passports.html": "8593137a25b76d12daf4e9a979937581d0044b4db6c40c69d18d1b0291800d23",
        "LundyLoop/4_send_and_pupils/Pupil_Feedback_OnePagers.html": "0637643812d9b63bf4c25939d8c4516255d33ef6dae78a821328752a5a523b67",
        "LundyLoop/4_send_and_pupils/SEND_Overlay.html": "cdec212296eaf070b534367197a3f55a0b20ed9b4f40bb11f35416b3fbff6897",
        "LundyLoop/5_staff_training/INSET_Twilight_25min.html": "3a31ce1783b035f1fee14105561291d7322dcca06899425db31b73c09c233f86",
        "LundyLoop/5_staff_training/R_Gate_Calibration_Game.html": "e4a730dc50ee1cb55881b51fc9ffc894a65fb4e77d94b7b233c5a0f81e879e26",
        "LundyLoop/5_staff_training/TA_Card_Lundy_Loop_Progress.html": "562923adf14c2bee395d735e87097487038cbede4b37552ed11f92402caa3f61",
        "LundyLoop/5_staff_training/calibration_examples.html": "b7e32613bc33befac9128e11fafd1377c58fc5ca7c81ec77fe76f3d5bb649251",
        "LundyLoop/5_staff_training/five_minute_briefing.html": "a645118122686cc1e1a1aac3ce259abdd87bdb7aa6f7dda5efbbaa53607169be",
        "LundyLoop/6_posters/source/powerpoint-source.js": "061fb14a62b693a6fb60102d0aa91a2005fd2727ea27ab292d35a43461ca6533",
        "LundyLoop/README.txt": "111af76af1200850ae03a779636cd6696fc6b4584958d20512d5be7e59d52d53",
        "LundyLoop/index.html": "ba1f93b145d79fcbb1871bf7e7462fdb5dd55c287ed519b358ff7731efd35aa3",
        "MASTER_PROMPT_Live_Teach_Projector_Kit.md": "d561dc7bbd5a7e94c5e1fadca7ee9fe4785ad77b2c9a13be28d288c31a7b32db",
        "Planning/BUILD/README.txt": "84aa743004ececee3d3e9aedc295f0afc0f686124dd1b2f2f422b38c7b282a61",
        "Planning/GROW/README.txt": "9c2c46c4ebfb56c1ae99c7c20ee2bb73a623a3525c8f3daedf718599b7e7cfc6",
        "Planning/LAUNCH/README.txt": "55f962061c660a001b8c1eba0a282b26c805498cb9a2106fb7d1e6bc3ffb391d",
        "REBRAND.md": "89826a88bcf37e85e1a4dc8b6a92101192407ae84f6d3cec6ab534b346b4d609",
        "Science/Build/v3_40min/BUILD_SCIENCE_PRACTICALS_MATRIX_PROGRESS_SCHOOLS.html": "bf7e040bd47cb2921b92545c6b4b76a81e3dd643734353bdae49490499d2d83a",
        "Science/Grow/v3_40min/GROW_SCIENCE_PRACTICALS_MATRIX_PROGRESS_SCHOOLS.html": "613e2d77e367617fc252b43007603f4cf8d96f903f196d56831e0308c8454aa1",
        "Science/Launch/v3_40min/LAUNCH_SCIENCE_PRACTICALS_MATRIX_PROGRESS_SCHOOLS.html": "90f5873faa1ed5f1c6c1d83af3a5c06ae41bb028588e066a4d86409c92f346f3",
        "assets/catalogue/science-download-bindings.json": "1e44e0fa5f772b4e65722520619ecd20f0771faad79c4db7aecc5d955bd3305d",
        "Science/Teaching_Packs/BUILD/BUILD_Science_Autumn1_W3-W7_Teaching_Guide.docx": "c4fd055acdb11a2310fe820b6f473733835dc4789b9151cd3377ec4d251f2196",
        "Science/Teaching_Packs/BUILD/BUILD_Science_Autumn1_W3-W7_Teaching_Guide.pdf": "a479821f2de450e28bd414625f8066768d2c72423bd5ff76046536bf8f7a5d7a",
        "Science/Teaching_Packs/BUILD/DOWNLOAD_INDEX.json": "d5656956c366d611eceec99574a3643936e1b82a0b6ee6256fa130bb0621523e",
        "Science/Teaching_Packs/BUILD/SOURCE_MANIFEST.json": "d737b988e0d3aadfe577aea62cf53933eb8d7690dafd326a595162b7e33bd540",
        "Science/Teaching_Packs/BUILD/START_HERE.txt": "7dc574750bc326685d64d0abbd25b632e9f8a724c7aa84f1123055c7f148ec7c",
        "Science/Teaching_Packs/BUILD/assets/made-by-matt-approved.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W3-W7_Complete_Pack.zip": "1e66202c29445378b10feb01a5cfb00ce93c43e1fcc3bea9de601d85f6333cef",
        "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W3A_Backbones_Lesson_Pack.zip": "f196c85140c531a494a79795e374e15d4bc15121d1e3f3983a1f256ca56a73ce",
        "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W3B_Backbone_Evidence_Lesson_Pack.zip": "c4280ab8b6408a2c8ff2d13bdde1955841058fc987410d6c532a6db9583582d2",
        "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W3_Teaching_Pack.zip": "07e47f445e89ec22b2d8c6050b6b74b7f987732b2655f0d8db071e7e9124ffad",
        "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W4A_Muscle_Pairs_Lesson_Pack.zip": "d919d3383c97e43e00c542383b62bc9560a1d2f68e1cf5bc763df23361f71c6f",
        "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W4B_Muscle_Model_Lesson_Pack.zip": "ad0d2d1e18cca96811a3acdc708092c6b909d938d6596b4860eedb7d3074f7d3",
        "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W4_Teaching_Pack.zip": "02c91af4af1139ce14542c12fb13ee76bcb82fb7b1faad0db88c36a375d9ad7c",
        "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W5A_Body_Needs_Lesson_Pack.zip": "c4a130816b5d17546fe43566f4c2e91b979cbd01878a23adf6f005fe9dd32389",
        "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W5B_Food_Jobs_Mission_Lesson_Pack.zip": "9e3eabe0aa4866eb2213d0aa7d2165983e8afda85e379f6e2783cdc367a784ca",
        "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W5_Teaching_Pack.zip": "9e55e314b5c03e9f80c64a80b23aae7c200b964d838962783d02bc975e464a1e",
        "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W6A_Balanced_Plate_Lesson_Pack.zip": "ca62ad075c5614016e2cd3c352e63b0d04662474832c0c28c629f2a52b73942b",
        "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W6B_Model_Plate_Comparison_Lesson_Pack.zip": "fb9965490c8a5d44fd9e2a5423405740e1b9df25857f571a4eb4519194291643",
        "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W6_Teaching_Pack.zip": "60346b224bd796e8f9a6113605ee3a98494e789a6d28585bbdcb0513429fd8fa",
        "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W7A_Food_Sources_Lesson_Pack.zip": "53c8c7e375361c2c1e3ccb900017d6f5586a3d90fc5b3a14be517eb81aad419d",
        "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W7B_Food_Chain_Investigation_Lesson_Pack.zip": "04b0bbf1564ee434baa39236a5154b7db6f1867a837a2f806c20519064db4d6a",
        "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W7_Teaching_Pack.zip": "5b9c1475cacc375538872ae480d5e071ed06faa2d0d34f58d38eda32dc3d1014",
        "Science/Teaching_Packs/BUILD/lessons/W3A/BUILD_Science_Autumn1_W3A_Backbones.pdf": "570c42fdaeef7d4c714e5b78bb49d970cfecee79414a1610b8d6db337d74d635",
        "Science/Teaching_Packs/BUILD/lessons/W3A/BUILD_Science_Autumn1_W3A_Backbones.pptx": "07e840c37da904610ea52fdd1ae0b6826aa0426d2778b82548fb4f006e63f320",
        "Science/Teaching_Packs/BUILD/lessons/W3A/BUILD_Science_Autumn1_W3A_Backbones_Pupil.docx": "58837cc18cfc2d44a1bc7b24be6fab2342d2dde54e6d6647ba082bcc553391da",
        "Science/Teaching_Packs/BUILD/lessons/W3A/BUILD_Science_Autumn1_W3A_Backbones_Pupil.pdf": "4324477322dd593ae260e14c8c3e355ac33a43d9b432aca25af5332f470430ef",
        "Science/Teaching_Packs/BUILD/lessons/W3A/BUILD_Science_Autumn1_W3A_Backbones_Teacher.docx": "a30fbee2586c2b803f07ecfdd7ffa5c2779ef519b0614951258bbee6605a6d15",
        "Science/Teaching_Packs/BUILD/lessons/W3A/BUILD_Science_Autumn1_W3A_Backbones_Teacher.pdf": "6852b465cc9e424cb792f108fa31ccba452f90a71f9252c7302be66247dcd059",
        "Science/Teaching_Packs/BUILD/lessons/W3B/BUILD_Science_Autumn1_W3B_Backbone_Evidence.pdf": "8d6684d616b4dcdab42f08bd1935eb88f11572756368bf53a912f81b51d5c745",
        "Science/Teaching_Packs/BUILD/lessons/W3B/BUILD_Science_Autumn1_W3B_Backbone_Evidence.pptx": "19d4cc8166e3a9d995d47dce93352a533e896183f3314a003047d2de8c3930c2",
        "Science/Teaching_Packs/BUILD/lessons/W3B/BUILD_Science_Autumn1_W3B_Backbone_Evidence_Pupil.docx": "82f1d04cd6358fdc3f6840ba00cb339b59259b02bc2a4e42bb97410b9e1c0afa",
        "Science/Teaching_Packs/BUILD/lessons/W3B/BUILD_Science_Autumn1_W3B_Backbone_Evidence_Pupil.pdf": "9a79a4609822378d5b2fcd4980172de3f24f485789e46dd5ec88efda31003508",
        "Science/Teaching_Packs/BUILD/lessons/W3B/BUILD_Science_Autumn1_W3B_Backbone_Evidence_Teacher.docx": "7f849b0158faa1fe8bba0987354f487e6c78022df3e4bd1b5b1d4f1b61c051da",
        "Science/Teaching_Packs/BUILD/lessons/W3B/BUILD_Science_Autumn1_W3B_Backbone_Evidence_Teacher.pdf": "8b7f52e865574def5fec30400ab20bb5a9fcb0caa9e9c69ed3df33d508905fc1",
        "Science/Teaching_Packs/BUILD/lessons/W4A/BUILD_Science_Autumn1_W4A_Muscle_Pairs.pdf": "e33f83b4f6636b4cccbff17c5f05627cb15970fc4ded60269fde2414a86e8a7b",
        "Science/Teaching_Packs/BUILD/lessons/W4A/BUILD_Science_Autumn1_W4A_Muscle_Pairs.pptx": "36e216298251f9764baa23bd8d894b37c2d415fe38eafdf17b33729cba7f07ab",
        "Science/Teaching_Packs/BUILD/lessons/W4A/BUILD_Science_Autumn1_W4A_Muscle_Pairs_Pupil.docx": "0dee5d479908ccc14ac17afe664d8c430996d3ea5aa02ba63db5062285445255",
        "Science/Teaching_Packs/BUILD/lessons/W4A/BUILD_Science_Autumn1_W4A_Muscle_Pairs_Pupil.pdf": "7f1c1f45d405743c4c5ab3b4ee1728a2d5e4bc49e0dbe80174ca92527d7713f7",
        "Science/Teaching_Packs/BUILD/lessons/W4A/BUILD_Science_Autumn1_W4A_Muscle_Pairs_Teacher.docx": "417d3907c7395c5dd188a2001a0e7578212bb87fcf061490cb9bb2b78d41d681",
        "Science/Teaching_Packs/BUILD/lessons/W4A/BUILD_Science_Autumn1_W4A_Muscle_Pairs_Teacher.pdf": "e834c2e011e8236339745cb4bee8499eb652b8f50b349db576f2026b182bb940",
        "Science/Teaching_Packs/BUILD/lessons/W4B/BUILD_Science_Autumn1_W4B_Muscle_Model.pdf": "e905f9f66c1085e5f4dd1dca6a01a9cb12398f7cf58ae72c9f5c0680db86c4fd",
        "Science/Teaching_Packs/BUILD/lessons/W4B/BUILD_Science_Autumn1_W4B_Muscle_Model.pptx": "835302e10c4c9d42b607f8004991e211b37969088a75a8321167686c580c2ea5",
        "Science/Teaching_Packs/BUILD/lessons/W4B/BUILD_Science_Autumn1_W4B_Muscle_Model_Pupil.docx": "2386806265db047de86ee81877131e6eca2d49eb6896cf5e932d05d6fffcfdaa",
        "Science/Teaching_Packs/BUILD/lessons/W4B/BUILD_Science_Autumn1_W4B_Muscle_Model_Pupil.pdf": "62241873d87742418b8e9889f3f21d510b8ca7eec8c066d9cd9a2ed48c61c31a",
        "Science/Teaching_Packs/BUILD/lessons/W4B/BUILD_Science_Autumn1_W4B_Muscle_Model_Teacher.docx": "7929264661f58bd50b6b3d37445efee1aea81c2986f2757e958782febc6eac22",
        "Science/Teaching_Packs/BUILD/lessons/W4B/BUILD_Science_Autumn1_W4B_Muscle_Model_Teacher.pdf": "b58f2f31273f4b5e0fffa7c42c31bb82e741b9a726bc415ec8deaaf353e95beb",
        "Science/Teaching_Packs/BUILD/lessons/W5A/BUILD_Science_Autumn1_W5A_Body_Needs.pdf": "fd6c8d2f57ebbf3ed3159dc6dce0a87badd45fff85aa9807872cccb0e48b214c",
        "Science/Teaching_Packs/BUILD/lessons/W5A/BUILD_Science_Autumn1_W5A_Body_Needs.pptx": "61aedc65b748140e93f0a8d33846f22417c9c8dd45f6d7f397c74d199bbb0018",
        "Science/Teaching_Packs/BUILD/lessons/W5A/BUILD_Science_Autumn1_W5A_Body_Needs_Pupil.docx": "bb1c470bcd7ce4b8d67a5c9b40c2927a6c5e4c45c3a1929f692411244055b835",
        "Science/Teaching_Packs/BUILD/lessons/W5A/BUILD_Science_Autumn1_W5A_Body_Needs_Pupil.pdf": "400c06df0345091f8106763ef3c87d6827c8c08460ed63e6c3cc6978196ce4e9",
        "Science/Teaching_Packs/BUILD/lessons/W5A/BUILD_Science_Autumn1_W5A_Body_Needs_Teacher.docx": "3aea73afd099d214959dabad16ccdc5c4fccf9852def555d90b93a4fcb6742e4",
        "Science/Teaching_Packs/BUILD/lessons/W5A/BUILD_Science_Autumn1_W5A_Body_Needs_Teacher.pdf": "59b102ac7c36b715834e1d4143f71ff19ddca35223370487cd99500ac4f2a23f",
        "Science/Teaching_Packs/BUILD/lessons/W5B/BUILD_Science_Autumn1_W5B_Food_Jobs_Mission.pdf": "a44ec33f0c1bf6aa8169b18182a746623ec195d4eb73cd3381875173c7d9f5f6",
        "Science/Teaching_Packs/BUILD/lessons/W5B/BUILD_Science_Autumn1_W5B_Food_Jobs_Mission.pptx": "97560a78fbc990ea1446a64a509f01b0a2de0541cc9d82cb56ee557d0b28b223",
        "Science/Teaching_Packs/BUILD/lessons/W5B/BUILD_Science_Autumn1_W5B_Food_Jobs_Mission_Pupil.docx": "5470a602ef06198ac0936289a59633c6ccddd5f57a9e3f69a88467ecf499632a",
        "Science/Teaching_Packs/BUILD/lessons/W5B/BUILD_Science_Autumn1_W5B_Food_Jobs_Mission_Pupil.pdf": "bdd15828211eda839093c742513381f6401c1137f9509755244b832f78d467f0",
        "Science/Teaching_Packs/BUILD/lessons/W5B/BUILD_Science_Autumn1_W5B_Food_Jobs_Mission_Teacher.docx": "cc7f542d1ca6304b1b19d821ad981c4bfbb844da2aaee781d769b0d91d5394a1",
        "Science/Teaching_Packs/BUILD/lessons/W5B/BUILD_Science_Autumn1_W5B_Food_Jobs_Mission_Teacher.pdf": "d101e634948e248cbb81c74d1554e9c525ed1c060672576ecb118839ac75c85a",
        "Science/Teaching_Packs/BUILD/lessons/W6A/BUILD_Science_Autumn1_W6A_Balanced_Plate.pdf": "a256991e850c6067ff8ef438d044acb16978bc2ec5eb22f0b4e75e427be145b1",
        "Science/Teaching_Packs/BUILD/lessons/W6A/BUILD_Science_Autumn1_W6A_Balanced_Plate.pptx": "f2e49ddde23ee01511021c0c531e67cac435334ac2387ee8cd964fa4f1c09352",
        "Science/Teaching_Packs/BUILD/lessons/W6A/BUILD_Science_Autumn1_W6A_Balanced_Plate_Pupil.docx": "5ddd738899464e13f47797484c7b67bb8d180f8dfa54190ce6a5ee6989c481a3",
        "Science/Teaching_Packs/BUILD/lessons/W6A/BUILD_Science_Autumn1_W6A_Balanced_Plate_Pupil.pdf": "2c0bd6f86ef08e5566c0d4b0dddb7eb317fd8231fb6d839a1c7ab0e247282811",
        "Science/Teaching_Packs/BUILD/lessons/W6A/BUILD_Science_Autumn1_W6A_Balanced_Plate_Teacher.docx": "dd41e08c1dacf4665b8d0738e0ebdd0afd9adcdc9014fc4007a81bcc774509fb",
        "Science/Teaching_Packs/BUILD/lessons/W6A/BUILD_Science_Autumn1_W6A_Balanced_Plate_Teacher.pdf": "e38a3490fe006d6b1f5ff54e4b93f02b33f58aa912822d5d31d6c3dfaf5389dc",
        "Science/Teaching_Packs/BUILD/lessons/W6B/BUILD_Science_Autumn1_W6B_Model_Plate_Comparison.pdf": "78ba407d2c75bb56c39770ef002350a522868ab35dd49bb91047ea1728e4739a",
        "Science/Teaching_Packs/BUILD/lessons/W6B/BUILD_Science_Autumn1_W6B_Model_Plate_Comparison.pptx": "c0c0424d3877f7aebb676b425044ac93880dabd761988368317580ca5adfcab6",
        "Science/Teaching_Packs/BUILD/lessons/W6B/BUILD_Science_Autumn1_W6B_Model_Plate_Comparison_Pupil.docx": "5f6021b68a0d49d75caeee2d2d188913bdbff24bebb5c50e90e7479e0918111e",
        "Science/Teaching_Packs/BUILD/lessons/W6B/BUILD_Science_Autumn1_W6B_Model_Plate_Comparison_Pupil.pdf": "5e35dac7e16dc7548d64aaf8af3b00ffe8e5e554bb8076d89ab47b57975429e9",
        "Science/Teaching_Packs/BUILD/lessons/W6B/BUILD_Science_Autumn1_W6B_Model_Plate_Comparison_Teacher.docx": "32a3c2580e7cb8b6e2e4696419f191255e3e01090f49f7ef0cf066ebed149d70",
        "Science/Teaching_Packs/BUILD/lessons/W6B/BUILD_Science_Autumn1_W6B_Model_Plate_Comparison_Teacher.pdf": "cc6e4a4a9d9510c84ea3dbe1a50c01e5f67721933dc543c14c3236f58f7b345b",
        "Science/Teaching_Packs/BUILD/lessons/W7A/BUILD_Science_Autumn1_W7A_Food_Sources.pdf": "e2e5d516894e369e93861d63df96a6fbd163b096583c7d26fc0d541f38ff2fba",
        "Science/Teaching_Packs/BUILD/lessons/W7A/BUILD_Science_Autumn1_W7A_Food_Sources.pptx": "e1b43759dab1b36e2e8da895ee8542713a9763e9f615f859f64b5e227ae11470",
        "Science/Teaching_Packs/BUILD/lessons/W7A/BUILD_Science_Autumn1_W7A_Food_Sources_Pupil.docx": "9685dc0158aa3b7db919980e4f9347805b494f74d0a3835327577962fabd279f",
        "Science/Teaching_Packs/BUILD/lessons/W7A/BUILD_Science_Autumn1_W7A_Food_Sources_Pupil.pdf": "c566123241ad7acd6e6a3753abfe459934d320065151ffe83a36d6058ccd0d57",
        "Science/Teaching_Packs/BUILD/lessons/W7A/BUILD_Science_Autumn1_W7A_Food_Sources_Teacher.docx": "382f902b5c4e99a7043645097e676ec37928f0ed1e1bd9598ec84f7107696ec5",
        "Science/Teaching_Packs/BUILD/lessons/W7A/BUILD_Science_Autumn1_W7A_Food_Sources_Teacher.pdf": "65c5f93f10a5bc68bb46e904a57cdc0eadf9bdb947c99181b04c31db41bb641c",
        "Science/Teaching_Packs/BUILD/lessons/W7B/BUILD_Science_Autumn1_W7B_Food_Chain_Investigation.pdf": "6cb785fb6c253f362d4caf168f6e06bbd77fa33ea41edfc44c29757189c9bfeb",
        "Science/Teaching_Packs/BUILD/lessons/W7B/BUILD_Science_Autumn1_W7B_Food_Chain_Investigation.pptx": "4c91daa2018cc0f0df7256ea1933622dfb7505d55ec38002a6b548f3355d0433",
        "Science/Teaching_Packs/BUILD/lessons/W7B/BUILD_Science_Autumn1_W7B_Food_Chain_Investigation_Pupil.docx": "f10192242483ec30446302afa3ce6334f5c54c9782bac2f352e55ef48b9ae4e1",
        "Science/Teaching_Packs/BUILD/lessons/W7B/BUILD_Science_Autumn1_W7B_Food_Chain_Investigation_Pupil.pdf": "bff6a31bba74a70e7875cf823cee12354abc0cf6c0e28672345e758f9f89896e",
        "Science/Teaching_Packs/BUILD/lessons/W7B/BUILD_Science_Autumn1_W7B_Food_Chain_Investigation_Teacher.docx": "b9d84baca89f4f2498fa14e228d9a522b1ed4009c4bee4f90fcb213f1c992ccb",
        "Science/Teaching_Packs/BUILD/lessons/W7B/BUILD_Science_Autumn1_W7B_Food_Chain_Investigation_Teacher.pdf": "3f2816a6722bfe7b18131206002491899b989a530d8509c59ff2b0871fdc7d61",
        "Science/Teaching_Packs/BUILD/resources/BUILD_Science_Autumn1_W3_Cards_and_Labels.docx": "1ecfd3c50271dd3895f9cbdeb5cc29fb92b08090ba040f3736b5936cab1767a4",
        "Science/Teaching_Packs/BUILD/resources/BUILD_Science_Autumn1_W3_Cards_and_Labels.pdf": "cc6c60baa5ba53dad174ec6749ca054c06ae12730b212b255a635acff35eec2e",
        "Science/Teaching_Packs/BUILD/resources/BUILD_Science_Autumn1_W4_Cards_and_Labels.docx": "c21fd7caf1ae81bd24e2d6d8de073d79361df2767ba204e38de3cb3680bb4aaa",
        "Science/Teaching_Packs/BUILD/resources/BUILD_Science_Autumn1_W4_Cards_and_Labels.pdf": "431654dc2a70d637463ac0c3c0627a33efbcd21ba9f55760da5c18151ffcfef9",
        "Science/Teaching_Packs/BUILD/resources/BUILD_Science_Autumn1_W5_Cards_and_Labels.docx": "ceeb395e64389eecf1af8b3e72e46a96f1102093ed95ae872ba8894d9aecbe21",
        "Science/Teaching_Packs/BUILD/resources/BUILD_Science_Autumn1_W5_Cards_and_Labels.pdf": "d198a60d9b24a3a4ab9e05d2cf7f6eff33e05bc411ba4ce32aab3f0410ad727d",
        "Science/Teaching_Packs/BUILD/resources/BUILD_Science_Autumn1_W6_Cards_and_Labels.docx": "be0cbc702aef03707812a2f84e3e02737bdc2299b3e7baecb1cc9cc98c5dc2b9",
        "Science/Teaching_Packs/BUILD/resources/BUILD_Science_Autumn1_W6_Cards_and_Labels.pdf": "da0bbeac4c479fc4f20173691e236a67e7c936856f6b460332847810c6b4fb60",
        "Science/Teaching_Packs/BUILD/resources/BUILD_Science_Autumn1_W7_Cards_and_Labels.docx": "9bfdec7cd96599afba6e9421ad9d80fc7df9e07be01d5334c5b8a61319919aee",
        "Science/Teaching_Packs/BUILD/resources/BUILD_Science_Autumn1_W7_Cards_and_Labels.pdf": "68746df0bf740914b914ecf6d6c2a1b4b39252171e50621fa7a0c4aa4d1f141f",
        "Science/Teaching_Packs/GROW/DOWNLOAD_INDEX.json": "df85278ac30254d8fa806baaa5a6b19f2bb634a3b0a7023fe766c68d839aff9b",
        "Science/Teaching_Packs/GROW/SOURCE_MANIFEST.json": "e2d194b4151a345daca8b9fec8f67db961d88cde133e5b655eccc9644e6f906f",
        "Science/Teaching_Packs/GROW/START_HERE.pdf": "93a7e61be570fa6934e93973b1a4f4eb200df3da24f83b8ba45ec64ccbf80375",
        "Science/Teaching_Packs/GROW/START_HERE.txt": "856bddba97acc3d6389f09d99d3b0dc6224a4948b2be46c885bbaab7d9485c93",
        "Science/Teaching_Packs/GROW/assets/made-by-matt-approved.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_W3A.zip": "16bf28c4e0ed8d754db564cc147dec1ec84956e5b2a3453d78c8463d4bccf687",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_W3B.zip": "77174c720e049cb79b37caee6ba3c2bb0f26ff07c638f3d0184f5d026b09fe1b",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_W4A.zip": "3f5917a779d2119a9356b454b8cb3b4180e0e2a8a66d290fac91f7de3fc1ce4d",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_W4B.zip": "3a3d79d0d479dbca9c4380071625873e4553221afe21a0a4372d308c60300434",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_W5A.zip": "9434d3446815da5461d64c16d6d0b35c0d1066c3b971492a2aa29b9221333141",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_W5B.zip": "2e2e8d8c554dc47b1405ebb34b3c8d8b7da3b2a8e3118e9a67b7fcef7207ae5e",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_W6A.zip": "ac2856d0c00ddfee1d31fc1a3f3f31ff80e2161a7e0b7f706b19e53be42b7941",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_W6B.zip": "3c30ea234c4decde141a25979ce457f3b031addd887cb010daab12dca2b0ab30",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_W7A.zip": "6331ade7e38a9fa806ad1965b90e2c7d026a01b56cfd078e299f4b1e194629a9",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_W7B.zip": "fb9f571a0f5397ba61c5e9c661a61791647b95868b3d792a515eabbb23febe94",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_Week3.zip": "6729dd874e434096bdbe5b7ab7b33db1ca5d9a95369f5b5c8dbcb4d4da94ecaf",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_Week4.zip": "98300c761585df193224fed460aa91ac929b91c3edef7a64eeb61f11e3e968af",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_Week5.zip": "3ff2075063455fe190397bb383c1d7dff3f17c6fc3a3b41f8d734bf206ffed39",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_Week6.zip": "22d6c481304de88bed8a65e533cfe7a30f00d93b59edbdf107665eaa88dd68c1",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_Week7.zip": "78ebc1a11f9967fad4fd2f1f468121e2ce7c43067069f01e361dd1d1bb85e712",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_Weeks3-7_Teaching_Pack.zip": "3be54e29329689533088a06d8b23c2bd52c0e745d01a7bfaeabc034fac96abb9",
        "Science/Teaching_Packs/GROW/lessons/W3A/GROW_Science_Autumn1_W3A_Friction.pdf": "0e57d93e45bf29236754a735e42f6d2ae923aa1a23c65ebe9ed19041347ced7d",
        "Science/Teaching_Packs/GROW/lessons/W3A/GROW_Science_Autumn1_W3A_Friction.pptx": "13dceb4a32f65165df9353349a69c87465e7f33b9f941036f8f714fd10a9f9da",
        "Science/Teaching_Packs/GROW/lessons/W3A/GROW_W3A_Friction_Pupil.docx": "9f8afdf8df90eb845d3ea352d36b9bd19dd192a6c040883fe70957eb8be487de",
        "Science/Teaching_Packs/GROW/lessons/W3A/GROW_W3A_Friction_Pupil.pdf": "856691efece9acaae40a529f949f3d26567345c8f658de9e26eab1bbbdc585cb",
        "Science/Teaching_Packs/GROW/lessons/W3A/GROW_W3A_Friction_Teacher.docx": "9da8a692bd1ad6b4a040e4b4a970275c90577cbaf73342492d1908148c5d8717",
        "Science/Teaching_Packs/GROW/lessons/W3A/GROW_W3A_Friction_Teacher.pdf": "08c926202671c6b2c25778d5d2dcf2f99a473dd704201f0ef9a58e3a359b18f9",
        "Science/Teaching_Packs/GROW/lessons/W3A/START_HERE.txt": "b5c46c92125be91cb86f64c5969ad8378ab3948b41a82e7be01e7378ccdfc81c",
        "Science/Teaching_Packs/GROW/lessons/W3B/GROW_Science_Autumn1_W3B_Friction_Test.pdf": "1ce1ba083eb62b521368b3c5863c098733ae7d677a1e7c0e641b8e0fd7681d3a",
        "Science/Teaching_Packs/GROW/lessons/W3B/GROW_Science_Autumn1_W3B_Friction_Test.pptx": "3049816d76009ebe3ad1b609e9ca22ec54c3abc82d3e8037b012386759ba278b",
        "Science/Teaching_Packs/GROW/lessons/W3B/GROW_Science_Autumn1_W3B_Friction_Test_Pupil.docx": "e4333309ef2e2dcf587385063c8e43eee56c3a285089b4f749580124d8c128ea",
        "Science/Teaching_Packs/GROW/lessons/W3B/GROW_Science_Autumn1_W3B_Friction_Test_Pupil.pdf": "7ddb70eb886f743fd0813b5d581435b36bdfb1a5813e23a6cb6f3b95ccdfee8b",
        "Science/Teaching_Packs/GROW/lessons/W3B/GROW_Science_Autumn1_W3B_Friction_Test_Teacher.docx": "c0e2ae5adaff89fa05b28e389f7d422e0f638ca9edd33313da61d57d258732cb",
        "Science/Teaching_Packs/GROW/lessons/W3B/GROW_Science_Autumn1_W3B_Friction_Test_Teacher.pdf": "c9c7bf0a6dc4b4a69c1df89bf7fc3a2fdd73c57828ecb0619688611b52a61d5d",
        "Science/Teaching_Packs/GROW/lessons/W3B/GROW_W3B_Friction_Measurements.xlsx": "7ab6650a16051e655dde2f48928810cb2a825e07d4d0a028fea7cc25ee64b1d5",
        "Science/Teaching_Packs/GROW/lessons/W3B/START_HERE.txt": "70a87773d7f0bc53b67cc1023263f2837ec473ceffc6ec1fc79b82823805c756",
        "Science/Teaching_Packs/GROW/lessons/W4A/GROW_Science_Autumn1_W4A_Mechanisms.pdf": "4af5fdcdc9e4d5c651545fbbde812762f924249d42a103d3e41ddfe49c120051",
        "Science/Teaching_Packs/GROW/lessons/W4A/GROW_Science_Autumn1_W4A_Mechanisms.pptx": "394e9a36b4e15708e43346e328c82f89ab3323d4de1df0cb0e2d9743a22d1044",
        "Science/Teaching_Packs/GROW/lessons/W4A/GROW_Science_Autumn1_W4A_Mechanisms_Pupil.docx": "4621245842054aa069124ff174f09c0eff8f8c56769d37c1acea9afe75f3045c",
        "Science/Teaching_Packs/GROW/lessons/W4A/GROW_Science_Autumn1_W4A_Mechanisms_Pupil.pdf": "1b2156236206deff8ec4f909faad3fd552c4caaa0a67cdc703cb900c6eedae08",
        "Science/Teaching_Packs/GROW/lessons/W4A/GROW_Science_Autumn1_W4A_Mechanisms_Teacher.docx": "d6324f71091db4971ca431f635995a5237638871b7a3a4a3455b75a9946425aa",
        "Science/Teaching_Packs/GROW/lessons/W4A/GROW_Science_Autumn1_W4A_Mechanisms_Teacher.pdf": "e7cfbdfcd17ce2734650cd91a04768a3da95156d6acd92bf6956040961d53366",
        "Science/Teaching_Packs/GROW/lessons/W4A/START_HERE.txt": "eb41429cf022ed25c1dfc3cf05d21787608cddc59982cc9d5aa2357135fc842a",
        "Science/Teaching_Packs/GROW/lessons/W4B/GROW_Science_Autumn1_W4B_Lever_Test.pdf": "a7ce2404efddea8e8e4adef88e7e5a54659cebcafc42805dc299370a06569e6c",
        "Science/Teaching_Packs/GROW/lessons/W4B/GROW_Science_Autumn1_W4B_Lever_Test.pptx": "435e8601d04da39509358516118a7240f1060425c0f4ed78a166566110ac9b35",
        "Science/Teaching_Packs/GROW/lessons/W4B/GROW_Science_Autumn1_W4B_Lever_Test_Pupil.docx": "11f958262f40611264f00fa24bbff2292cd214ed84b03204b398bd017a7802e8",
        "Science/Teaching_Packs/GROW/lessons/W4B/GROW_Science_Autumn1_W4B_Lever_Test_Pupil.pdf": "317ae814fd7d1968d2c23a865df8457e2e00838b68bbf32972de1f59ea650c71",
        "Science/Teaching_Packs/GROW/lessons/W4B/GROW_Science_Autumn1_W4B_Lever_Test_Teacher.docx": "ed27ebae53477ad516ec1580b8b0a67e6c81c2eed031ad5094a291b7a24c5835",
        "Science/Teaching_Packs/GROW/lessons/W4B/GROW_Science_Autumn1_W4B_Lever_Test_Teacher.pdf": "21bbcae5a4fb0667afcb6069ac59ed7c80e12ce15b174aa4de67000a8a8080fa",
        "Science/Teaching_Packs/GROW/lessons/W4B/START_HERE.txt": "ec3da721d7bce358ce3458b77bbc5bc0c8ab01a305486e2c711d7919cb5daaa7",
        "Science/Teaching_Packs/GROW/lessons/W5A/GROW_Science_Autumn1_W5A_Fair_Test.pdf": "5057527cb48084fadd02863d9cab017e71818955efe11da514300c5d86743123",
        "Science/Teaching_Packs/GROW/lessons/W5A/GROW_Science_Autumn1_W5A_Fair_Test.pptx": "b9a829b1e5cd38fb891f687b2521de4da4e5e10d433610f614720b21ce14098e",
        "Science/Teaching_Packs/GROW/lessons/W5A/GROW_Science_Autumn1_W5A_Fair_Test_Pupil.docx": "b3a5a3a18ffeb6c72a53b1f23379efa730f8981795509239d072408fa44c99e1",
        "Science/Teaching_Packs/GROW/lessons/W5A/GROW_Science_Autumn1_W5A_Fair_Test_Pupil.pdf": "1e6e19a583143063af3d001a7039c89feaf8aa0bcd9553f8b0dd9e58218aa5e8",
        "Science/Teaching_Packs/GROW/lessons/W5A/GROW_Science_Autumn1_W5A_Fair_Test_Teacher.docx": "5ec3f179b213cba5730070d69c5a46b3d7a20c7bbe665c3049d1f3012e5fc1ec",
        "Science/Teaching_Packs/GROW/lessons/W5A/GROW_Science_Autumn1_W5A_Fair_Test_Teacher.pdf": "adbf06615291d03f65665098eb1aa6a21d7aef15a32dbd2742bd41640d6c3608",
        "Science/Teaching_Packs/GROW/lessons/W5A/START_HERE.txt": "a290efa290a30a831a30ef59dd7fd7826ff7d8906de67c3698caf19619681ccf",
        "Science/Teaching_Packs/GROW/lessons/W5B/GROW_Science_Autumn1_W5B_Fair_Test_Practical.pdf": "3782fa567cc5c389de3801cc57a6c46a425e158fed71cb554507537229b833cd",
        "Science/Teaching_Packs/GROW/lessons/W5B/GROW_Science_Autumn1_W5B_Fair_Test_Practical.pptx": "946c83f16a9f5357f5d13241039c48a0869c1406a198daac348f8a1e07392ed9",
        "Science/Teaching_Packs/GROW/lessons/W5B/GROW_Science_Autumn1_W5B_Fair_Test_Practical_Pupil.docx": "6569a9920bd4597d4fc41fe10709451062fca39f5419c0eb030ebd0be5d85b00",
        "Science/Teaching_Packs/GROW/lessons/W5B/GROW_Science_Autumn1_W5B_Fair_Test_Practical_Pupil.pdf": "06d2ba4a1bd1a1ee3175877c9fdb108f3b60d510fa3c843444f61b7bec591fc6",
        "Science/Teaching_Packs/GROW/lessons/W5B/GROW_Science_Autumn1_W5B_Fair_Test_Practical_Teacher.docx": "88bdee24e177ae31505cbfe467083f11dc114c0e3b55c3b200a26fe944839e00",
        "Science/Teaching_Packs/GROW/lessons/W5B/GROW_Science_Autumn1_W5B_Fair_Test_Practical_Teacher.pdf": "891c8c64d24767bf85c66c956d9bb85842688424c3ea71eb967e1e6e3207afe2",
        "Science/Teaching_Packs/GROW/lessons/W5B/GROW_W5B_Fair_Test_Measurements.xlsx": "746d64a30be2304c439fb5af7ef79b25dbe8f69d51c8de3c12cd22b8f2ac2104",
        "Science/Teaching_Packs/GROW/lessons/W5B/START_HERE.txt": "d667aaa4d4c65214655f7f9744b7b8b240d5a5d39539300c35aa5f4abcf65ed1",
        "Science/Teaching_Packs/GROW/lessons/W6A/GROW_Science_Autumn1_W6A_Earth_And_Planets.pdf": "31be861dc9629f03f58665c7e2455c4bb3e1bcf4c0eb954dced62cd6d89608ed",
        "Science/Teaching_Packs/GROW/lessons/W6A/GROW_Science_Autumn1_W6A_Earth_And_Planets.pptx": "1fabda3827fa43febb7fc3836619f5dbb7847deee60736c0c72dbc9047d30982",
        "Science/Teaching_Packs/GROW/lessons/W6A/GROW_Science_Autumn1_W6A_Earth_And_Planets_Pupil.docx": "91bcbcbfbfdfa3039f205b9c08f7583fb126c5bd0953a5968921e1ed5eec681a",
        "Science/Teaching_Packs/GROW/lessons/W6A/GROW_Science_Autumn1_W6A_Earth_And_Planets_Pupil.pdf": "08f14322ca35b6da824b798ef777f1e82a17b8c44ab032ce6da19c87fb12a60b",
        "Science/Teaching_Packs/GROW/lessons/W6A/GROW_Science_Autumn1_W6A_Earth_And_Planets_Teacher.docx": "8568d4650f1adeeb8524c86799e49e2172e39dc282f80304471ba81a2f731c05",
        "Science/Teaching_Packs/GROW/lessons/W6A/GROW_Science_Autumn1_W6A_Earth_And_Planets_Teacher.pdf": "1e1a3882a6716e9933f81a5ec94dea92fe8e0f06384080b3c8fe324287cba086",
        "Science/Teaching_Packs/GROW/lessons/W6A/START_HERE.txt": "922b972648e167684acd8d528e0842294ef89a61478b74b65d74ce22c25e15bd",
        "Science/Teaching_Packs/GROW/lessons/W6B/GROW_Science_Autumn1_W6B_Earth_And_Planets.pdf": "82649adfce0d1fbf07b3d5ab00719ae0936812fc8b485e66ea58ff47108c46f9",
        "Science/Teaching_Packs/GROW/lessons/W6B/GROW_Science_Autumn1_W6B_Earth_And_Planets.pptx": "90435b48ab9baa82bd2a3b266e963c2710bedfe79f88671deb2989a859be6602",
        "Science/Teaching_Packs/GROW/lessons/W6B/GROW_Science_Autumn1_W6B_Earth_And_Planets_Pupil.docx": "35785f5169326bc4115abea9934d254ff990e7ccaf3b104bb2469bcf8945a16e",
        "Science/Teaching_Packs/GROW/lessons/W6B/GROW_Science_Autumn1_W6B_Earth_And_Planets_Pupil.pdf": "a2bad2d15b930cce103dc59e5e65b15f63b34afecf3c8d54a8358c28126c6940",
        "Science/Teaching_Packs/GROW/lessons/W6B/GROW_Science_Autumn1_W6B_Earth_And_Planets_Teacher.docx": "d29f02f60a8ac61014113416c8c1042520f3b1a6815476f12b830bb72eff6f56",
        "Science/Teaching_Packs/GROW/lessons/W6B/GROW_Science_Autumn1_W6B_Earth_And_Planets_Teacher.pdf": "318cf84513b3ef6daa97918782dc2ec845cc0f4a5905c315e65a4a92bf9eaf08",
        "Science/Teaching_Packs/GROW/lessons/W6B/START_HERE.txt": "488a26039677af53ef3d8435dd412e98406a807d10534a7725d2261d06869d23",
        "Science/Teaching_Packs/GROW/lessons/W7A/GROW_Science_Autumn1_W7A_The_Moon.pdf": "c7cbef511bb242f2155b64c64ed8557724d128a469b21671bcdf2b2ca014a176",
        "Science/Teaching_Packs/GROW/lessons/W7A/GROW_Science_Autumn1_W7A_The_Moon.pptx": "430e539a95c7c53ee57159ef43f3fd3c88fa175ebd58a5a7b32693314ee5c2a0",
        "Science/Teaching_Packs/GROW/lessons/W7A/GROW_Science_Autumn1_W7A_The_Moon_Pupil.docx": "d4565fa4adf2bd77cc2288652e0d43e15c066a3501bc7a454edd02eafbe137b2",
        "Science/Teaching_Packs/GROW/lessons/W7A/GROW_Science_Autumn1_W7A_The_Moon_Pupil.pdf": "bff2ab37b1c04a2afdb9d86f5a17822d3fa63727e76aa3d563e77d2bdcd8ebad",
        "Science/Teaching_Packs/GROW/lessons/W7A/GROW_Science_Autumn1_W7A_The_Moon_Teacher.docx": "bc036875e5bd9e9ecb6e2f1f52d9dc0adc42f486d6bf04d246d02aa78dfbd763",
        "Science/Teaching_Packs/GROW/lessons/W7A/GROW_Science_Autumn1_W7A_The_Moon_Teacher.pdf": "64f052a34a5849381178f8a22dce9d865afb2b2602a0f805004e75149b450cc5",
        "Science/Teaching_Packs/GROW/lessons/W7A/START_HERE.txt": "447de6ad4347b097a16c09d40df429a4908e381b6ed9c36084c2e1cbdf6916a6",
        "Science/Teaching_Packs/GROW/lessons/W7B/GROW_Science_Autumn1_W7B_The_Moon.pdf": "8a8946342e27252e71994094866df85a98eb52b18c2cc315c48737f7b0c6844f",
        "Science/Teaching_Packs/GROW/lessons/W7B/GROW_Science_Autumn1_W7B_The_Moon.pptx": "cda721e5dd3c1799c89b8e00b79fe548759b144998b8f9ad2a8c244956ff0acf",
        "Science/Teaching_Packs/GROW/lessons/W7B/GROW_Science_Autumn1_W7B_The_Moon_Pupil.docx": "8920525bc2020b7a8d6a2e3f935eb77415f8903f55f1a2f7636c49bd8fead9ee",
        "Science/Teaching_Packs/GROW/lessons/W7B/GROW_Science_Autumn1_W7B_The_Moon_Pupil.pdf": "f11ce921052aa19e98af6741988dae84482cb5cc87caa15cb6d06740db7ba6a4",
        "Science/Teaching_Packs/GROW/lessons/W7B/GROW_Science_Autumn1_W7B_The_Moon_Teacher.docx": "1d026a3de59ada343c814e3ed895368d5aa9292244ca569a66ba7a53f3cf126c",
        "Science/Teaching_Packs/GROW/lessons/W7B/GROW_Science_Autumn1_W7B_The_Moon_Teacher.pdf": "ff0c970316fa22f34c67fe22f8b0365b3bba423fef0aefb0e63cbc5a01070f19",
        "Science/Teaching_Packs/GROW/lessons/W7B/START_HERE.txt": "10d6ba34be76c3a7d82a346e83a65c86612ecd95505e63fc797a091bed945ee6",
        "Science/Teaching_Packs/index.html": "7cd0206831e3cb49209eb97471344a04220efb527914f27532deb20be93e8ce8",
        "Science/Teaching_Packs/packs.css": "70ca73b323e5cabf05b1f5f9f8107694cfcecf4ddf8043f342049ee4c797ce59",
        "tools/science_teaching_packs/BUILD_QA.json": "d5ee55a25c15ca86dbd6324b417c70d672e1d0c19a1fa6462f35cc620927a2ff",
        "tools/science_teaching_packs/BUILD_SOURCE_PROVENANCE.json": "a61bafa6e47477ba5f3d6428908aab7cdaca979a947ef71880160dfc0b8f09c6",
        "tools/science_teaching_packs/GROW_QA.json": "a8cdaa361414a3700c463ea40e0a159029db3fb803024e50b0eb39d082c6f364",
        "tools/science_teaching_packs/build_hub.py": "43459a1bff564fef2f66671ebcf0272a28301cb97de60f21a1c59385753be63e",
        "tools/science_teaching_packs/check_packs.py": "214e7fc9d67171e83d8f8605e44412e7f4b0ba071d568d3ce91804805959e56c",
        "Humanities/Teaching_Packs/HUM_00_SoW_and_Order/Humanities_SOW_Alignment.xlsx": "537350c7f0ba110ea90edf5039826c1a2858c04c54ec006c550ff143c09dec69",
        "Humanities/Teaching_Packs/HUM_00_SoW_and_Order/Humanities_Scheme_of_Work_2026-27.docx": "b078d01fb53a9f5d828b7f64d9ddb9d1a36daa681e8829d2a6d811abca664d11",
        "Humanities/Teaching_Packs/HUM_00_SoW_and_Order/Humanities_Scheme_of_Work_2026-27.html": "ac8f8d0a4188d147097a491b0db59efef16feb0c0f6c4fa8e13144bb8a53f69f",
        "Humanities/Teaching_Packs/HUM_00_SoW_and_Order/ORDER_HUM-D5.md": "688b3f5dcc60f6c0cd9c68e2cb2cb7c756ab834e9956c4b20b37982f749c88d4",
        "Humanities/Teaching_Packs/HUM_00_SoW_and_Order/RE_SOW_Alignment.xlsx": "b1ce56c551520fb360ea06e68c59c1642556337474526c38fb539a36296c2aa8",
        "Humanities/Teaching_Packs/HUM_00_SoW_and_Order/RE_Scheme_of_Work_Autumn_2026.docx": "3c2fe9ef4e4cd27361d76c4bb07234d4fe5eed8be40bcdbf1d1133b4632dd9a7",
        "Humanities/Teaching_Packs/HUM_00_SoW_and_Order/RE_Scheme_of_Work_Autumn_2026.html": "774b57b7f0bd57b7382a9f30da10d4d77b93953ff91d79d64548dd6a0fb906d9",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W01/BUILD_A1_W01_Captioned_Model.mp4": "8fa5f6ba3f6b7210d48a37277125eba44ff69843e7f6875177e6bc28eb6747bd",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W01/BUILD_A1_W01_Editable_Pack.docx": "ba4218c0c930bdad13c95b796c7279bc26f713d78a412349e5d47f6724cd5ecb",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W01/BUILD_A1_W01_Editable_Slides.pptx": "cfda24ab774a2a5c2a742afdef594663ce9a854aa8a12694fd0ff6db6326b987",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W01/BUILD_A1_W01_Knowledge_Organiser.html": "3e66b84d17cb11b3d7c7b315ef734d88c4edb94a94125e2707a16addbb2dc3db",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W01/BUILD_A1_W01_Knowledge_Organiser.pdf": "868102f22dd543cce610053626095a530320d26b88ea5e116e151cb3cef5dc28",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W01/BUILD_A1_W01_Lesson.html": "a5aa6d120a0063d9c6b29ab56277873c72a362e69f1b7d4e754179fed9fb1007",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W01/BUILD_A1_W01_Pupil_Resources.pdf": "29a00cfb5f9bec7af9c6bc891cb7245207f3a35ab261e47005530c4094c4c2a8",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W01/BUILD_A1_W01_Teacher_Notes.pdf": "37cf73d652b204e486350e7b65081175c8f463a04b4818640e7eb2e165442269",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W02/BUILD_A1_W02_Captioned_Model.mp4": "77173af6f427694cde81390ea21a8f1dba343a229c807a44009c87f93e5766b8",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W02/BUILD_A1_W02_Editable_Pack.docx": "91b3470b41b0a61f596d8abcde9a16cb5c1ece605bbbc34da64992ccaef0965e",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W02/BUILD_A1_W02_Editable_Slides.pptx": "c6bd63b7fdbc4ce2f83cc6ba78cf7848eeec0de3909f72bdbf9d94594bcf182d",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W02/BUILD_A1_W02_Knowledge_Organiser.html": "3b38e793985423f62c24448edee7ac73d6f0a98f14b874e28c1725abd64445c2",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W02/BUILD_A1_W02_Knowledge_Organiser.pdf": "a630484d37fc1d0c28e81f0c25868b52327db50c9c6de1e76debda7e5ca116a4",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W02/BUILD_A1_W02_Lesson.html": "b470ee45affe0d1294b24a80e24c1e65487ea1dc0c6ad24e241668eebf42c915",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W02/BUILD_A1_W02_Pupil_Resources.pdf": "3b4fe4f602a55759285a98f6f1e2d45d2d46f67215504ceb55a923d3bcbcfb32",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W02/BUILD_A1_W02_Teacher_Notes.pdf": "a82945dc967a871fc564d1672060dd0f281de51c41187b81117370894f662909",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W03/BUILD_A1_W03_Captioned_Model.mp4": "6799b383452024ffcf72332567d694ba979b6423141ce4b822aa3c3ea8ee63b2",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W03/BUILD_A1_W03_Editable_Pack.docx": "c2417f48f62cc82e1a455133168f31b4d8534a9b4f6a5066248943775b0d2eb7",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W03/BUILD_A1_W03_Editable_Slides.pptx": "de5a8a7af83b5c3010f41aad4d8d6216c572541e21cab8ba335d410e34081210",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W03/BUILD_A1_W03_Knowledge_Organiser.html": "ecbdf5a09d9680fb4a038d1be68d65646113642c37df6a9159eff7ece3ba69d4",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W03/BUILD_A1_W03_Knowledge_Organiser.pdf": "fb3a1002abc247a97de4ddebe31957e628da05dcacfc691a6c02b32e152c2ee3",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W03/BUILD_A1_W03_Lesson.html": "3d8abc157a0d8482270c6495750b3e92192008941afbd95cbee37b095f01c4ac",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W03/BUILD_A1_W03_Pupil_Resources.pdf": "c4e0b931a96350ea576d7558660347300103edd8f9470e8cbb8147abeb95bddd",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W03/BUILD_A1_W03_Teacher_Notes.pdf": "357c0c42f9bb9b1d7d3174b991adefea2bf7251e9d6c047e65fcead5e52a2e17",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W04/BUILD_A1_W04_Captioned_Model.mp4": "44ec3f4cf67a570d39f8dd10e0c221b60043c64e5ff9f8c703f73c899fa26c7f",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W04/BUILD_A1_W04_Editable_Pack.docx": "3cba20163d155b254250d5d04e561b7ab97ee1e0e62a7203ae03f74ec57fe07e",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W04/BUILD_A1_W04_Editable_Slides.pptx": "134e89022083818a9b01dcd3b117146b7c8fa955a4da049944abb00f9ab2a7c9",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W04/BUILD_A1_W04_Knowledge_Organiser.html": "66d4d4779b40c56879219034901ba86a72635c76beee76e4c207d3d57829cf2c",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W04/BUILD_A1_W04_Knowledge_Organiser.pdf": "482acde5fbfe07c7320ba7c797146a9e2df43835206a3109e52f1dc9d6f38aaa",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W04/BUILD_A1_W04_Lesson.html": "e4cab4290fafe1cf8ed76c62a5aa197aabbd307905f3ee09388774eb6d0c75b6",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W04/BUILD_A1_W04_Pupil_Resources.pdf": "06e25f3305baa497f8e390a15c8a774c9924ed6008692989c00f8c9f96d9a0c4",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W04/BUILD_A1_W04_Teacher_Notes.pdf": "e4679530a054a5c59f2ab9e4c69a8a7f4ec2150e0f859f61522278dc6dde0dbf",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W05/BUILD_A1_W05_Captioned_Model.mp4": "6e49af80f4a65eb96e7d44b3124a8623399746d06de9e553ba1d6ac1820964bd",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W05/BUILD_A1_W05_Editable_Pack.docx": "6e5062cfe442d1c1393305aeb97ca8cd9997b5b32a94cf53957cbb46b5f5d5de",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W05/BUILD_A1_W05_Editable_Slides.pptx": "2d7a311e7f7cc48154932ab3abc264be9c85a883784be06144c4815fad4e4eb4",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W05/BUILD_A1_W05_Knowledge_Organiser.html": "9302b4e790b814bfdb39beba6365b21fdbcb301326407c5233f90d0dfe792687",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W05/BUILD_A1_W05_Knowledge_Organiser.pdf": "711154c45a697db045eba0bdb1128dca890c14294c6fdde6f93c6ca2455a5781",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W05/BUILD_A1_W05_Lesson.html": "b383c1efb428fd153588e9851ea20640c44f22107691e74e37cffa2358e0c9e3",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W05/BUILD_A1_W05_Pupil_Resources.pdf": "e1714a396234df106f1d9a60863782eca89f778fbc9f5a3c2a3fadf82412525d",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W05/BUILD_A1_W05_Teacher_Notes.pdf": "db8a527ee6733276cfa13be6707bdf7fd51683bbbb308316cc6a17bb85fc04f4",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W06/BUILD_A1_W06_Captioned_Model.mp4": "729b94fed48c24c1d5782de86f959d2c36b8a242607a28f6527c3e422f6b633d",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W06/BUILD_A1_W06_Editable_Pack.docx": "c3e667ea40e836ca2348167405f2cbe77573aa67c7ae278d1983284426451204",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W06/BUILD_A1_W06_Editable_Slides.pptx": "e3d9ced1eb206eaa6f4e4f3a140b94b892232398e6e36f8e8496a7a263da19c6",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W06/BUILD_A1_W06_Knowledge_Organiser.html": "5aa307e49336ebae2446d4090a28b87467f840aaa49bbe4c410dc280585cee1f",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W06/BUILD_A1_W06_Knowledge_Organiser.pdf": "5603b0397bad083b453bf7394d6684e27e7706f0591cd9fd0f1179252507456e",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W06/BUILD_A1_W06_Lesson.html": "def46c2eab70d8e875be6031d5f8078aef9a2492f338dd4ecaa5d3f11a6418a7",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W06/BUILD_A1_W06_Pupil_Resources.pdf": "35c2f9bedd818e4cf1c8b84d9e4f0c51951dacf2e7de3a9c4b4186d381cb2091",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W06/BUILD_A1_W06_Teacher_Notes.pdf": "2e331beb3ad1e67d69e308c2df71ddce6ff3894e34a3a4933b80bd9e6b4f6473",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W07/BUILD_A1_W07_Captioned_Model.mp4": "f061462dea7135392eb4391312f9714d66c9a3198cabb7e5c321d3363df45309",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W07/BUILD_A1_W07_Editable_Pack.docx": "55a0f12a9595c1cf0612533bda9290b9031121ee2b11742c6354612730f6320a",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W07/BUILD_A1_W07_Editable_Slides.pptx": "5f24d03d2b3e0823255d066a643852e009ca98fc4f34f984844c97a4df3ffe41",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W07/BUILD_A1_W07_Knowledge_Organiser.html": "b3b5d61e5bacbb1669a0d2c2c6956a04874f162bb4d8ab94a236dcbcc15c099b",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W07/BUILD_A1_W07_Knowledge_Organiser.pdf": "db0bec4a5997afe173847d60aa5daccfa4814b2b61a7a6cbb5709bd980fe11a6",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W07/BUILD_A1_W07_Lesson.html": "e9766b69562f291c2e7881e9f67201ec00a613be9895643468143a411437b18f",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W07/BUILD_A1_W07_Pupil_Resources.pdf": "7f429dd60fe3f4929451c3252ce4c4b93290269d3e65681297762c1e47b00fd6",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W07/BUILD_A1_W07_Teacher_Notes.pdf": "1528c4085a6a61470847fc7a9727ac41a322c6ce9638c39ac18326b0748dbf89",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/Editable_Visuals/READ_ME.txt": "c6db9ea733f5a67a6f32d702dc54963f97d3c8e430f310cdbacb47c5440d4e07",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/Editable_Visuals/arrival-change.svg": "c98d1fa61e8163d08305382a36516b63b3f3de65440e068ca491f92d8a169cc8",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/Editable_Visuals/arrival-community.svg": "1de816a4040c040a8ec5c392b32035528497217d1a9f98e312930ea02a765d68",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/Editable_Visuals/arrival-diversity.svg": "8c3b9c5a0600994a9352b2181952d9ab92c75b9e398e6845a97e1944cf18043a",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/Editable_Visuals/arrival-fairness.svg": "529e890159203a9483e9c044181e331554e27a9a65106cb78c3e644bbb75a8c4",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/Editable_Visuals/arrival-festival.svg": "1e1bb8c407d767b99f02cfb4e3cba2577938252c83e649639590d95875c01fca",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/Editable_Visuals/arrival-peace.svg": "792b8cd954eb3b23bae480d4db84519e5c5a2b506442c3772cb90416ad4a8ae7",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/Editable_Visuals/grid.svg": "be3436cb4c1b0fa7993e214c47407186a74ed353c4fe727069afaeee572d9bb8",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/Editable_Visuals/local.svg": "e666bc5070d66bbb2b564685a768421508764e67b28dcce67b6be40cf0ba5e2e",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/Editable_Visuals/objects.svg": "88aca060c6685e20fd47a6740f32c3012a15c48b12dc6bad91867ae040267eae",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/Editable_Visuals/phones.svg": "ff17e352efd169723a534fe0a4c6846d716604929b506bb8afd0ffda0724928a",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/Editable_Visuals/world-climate.svg": "c7eb4516343528f9851ab39a89c04abf8b26b260b85706314c567895ce2a7ad3",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/Editable_Visuals/world.svg": "26fc4e5b254e2611c6de7db61635e5da69beb764ff861655a1b7a682774079dc",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W01/GROW_A1_W01_Captioned_Model.mp4": "27e372fb76c393618ad50c7646297a5de2634cf380b46008aaee24e1e7329b5c",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W01/GROW_A1_W01_Editable_Pack.docx": "5ec25185c0ee34a51fed7578a22710382f729df4252044b243742d30b420f5a8",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W01/GROW_A1_W01_Editable_Slides.pptx": "d21c1563074ca9e572bc8cdf9ca2b6605a5bcfefbaf3365ecff395c37287ef41",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W01/GROW_A1_W01_Knowledge_Organiser.html": "40439b73feafd73e9fdb302f8c387a37943e6309a9061ac91a0e2819e0602668",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W01/GROW_A1_W01_Knowledge_Organiser.pdf": "1eed83e326a7e7ed83b9c1cbe4c4a937cef65184d5a23d95112f82e9ad1f0707",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W01/GROW_A1_W01_Lesson.html": "0592123d64d2f32b456ac79b59c33cece51a3a246cd3396f6f28cf43e796f966",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W01/GROW_A1_W01_Pupil_Resources.pdf": "0b022e28a1ba0ca0300d3e49200efe20f795d3e0deea37e1719d46329df27b38",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W01/GROW_A1_W01_Teacher_Notes.pdf": "b56e65d0d91b9f5a71e6ee4437ba9a55648e6de5207ab0cab245080c6b6fa1c8",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W02/GROW_A1_W02_Captioned_Model.mp4": "4e5fe08cdb62a84699773e85af089dbf0a82f20f09a695f3dba0dfc9e8f6d686",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W02/GROW_A1_W02_Editable_Pack.docx": "3f7bd38532af9728ef28cbd469dbb654490e19cfcd797557665a8557f915da7c",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W02/GROW_A1_W02_Editable_Slides.pptx": "718df0564cc04f829be3cf940f7c594d8e7653fde687acf6f4ad6649840a35b4",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W02/GROW_A1_W02_Knowledge_Organiser.html": "9a480ac49e3b70537513f25994506bd53109ffa3a1af2ef436d33f0634ce46e4",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W02/GROW_A1_W02_Knowledge_Organiser.pdf": "d12ec8182576ba80e6e8babf1d8f9294fcfad890030a1180bd585d13f9f034a7",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W02/GROW_A1_W02_Lesson.html": "0e9115cfd1c97eabdd6719a2d6ca212eb9f523ca735078302d2e25673d99c0bf",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W02/GROW_A1_W02_Pupil_Resources.pdf": "2b8d25a9b90bc688a30cee4a436fae9da5acadc6ea5be0e08208c17c61a34233",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W02/GROW_A1_W02_Teacher_Notes.pdf": "bc604fa8fdf64afc8d5171b5f6399052448ee019854c9a9c3f31499c09f82190",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W03/GROW_A1_W03_Captioned_Model.mp4": "a01cec3a4122abf6d5a1538c4a045c9edd705cc71fdc61792136d1a0cb7eb9cc",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W03/GROW_A1_W03_Editable_Pack.docx": "9698bd7c5259b45f52b91b0da0201ec42f68cdeef088e95ecd36d3df024709b5",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W03/GROW_A1_W03_Editable_Slides.pptx": "1004155fc1fe26181287f11b2d7256e54cf8c9146a9194dfe167d374998f980a",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W03/GROW_A1_W03_Knowledge_Organiser.html": "f0562ccdc634da0a73a0103d80cef7980f68cd2e03443630f23f2717e1a200ec",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W03/GROW_A1_W03_Knowledge_Organiser.pdf": "5bea657e4fc355189eab0117af54fa94667cf1fb285c902719ece4dfbb136c32",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W03/GROW_A1_W03_Lesson.html": "0e0e2826667768d97a0e341f5fcf67be25ebd930a1afc9b013940ad09740d35a",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W03/GROW_A1_W03_Pupil_Resources.pdf": "74b8…113170 tokens truncated…c6656bae63575cae0f0602b5f7c17d1e750a307690ead3f3fea1b7adc72f",
        "GROW_ASDAN/PEQ/PEQ_W1_Knowing_Myself.html": "e80087600c065e3d6849020ecd0bd8591ab94f36c803da291c883a14d443ab42",
        "GROW_ASDAN/PEQ/PEQ_W2_Goals_That_Work.html": "372fec2dc9f8b31c7d88d9652c950de309a39e6918e1d11a4b3c78459deaf99b",
        "GROW_ASDAN/PEQ/PEQ_W3_Working_With_Others.html": "a95924403d86c1d3d39bcf8297b7d33d017b94fffd63e0f48fbc94a90f7363e3",
        "GROW_ASDAN/PEQ/PEQ_W4_Managing_Myself.html": "32a68bb177a1af10744d1cdbaf3b3ba180220347b8a17fbae779f7a18ba93bb5",
        "GROW_ASDAN/PEQ/PEQ_W5_Solving_Problems.html": "d037a98e357266b56383613d04dfa0209ca9bd8ff43d041e7b87255200f6da8d",
        "GROW_ASDAN/PEQ/PEQ_W6_Present_My_Progress.html": "743a88ddf7399859533f932f42802553ba54b8d37f705638704e1eca3c3dc405",
        "Grow/Slideshows/GROW_ART_W10_Hold_your_part_Classic.html": "619632284b06cecb99efaca255a7bf010f381d4f02db2e88005a98819c5be86f",
        "Grow/Slideshows/GROW_ART_W1_Art_Battle_Tasters.html": "f958d07f384d45a1aec64b098ac24af0f240a20da146871bc77ecf88b4968472",
        "Grow/Slideshows/GROW_ART_W2_Level_Up_Portrait.html": "ee9d83a2ae09c73c41035c307f67978cf3b034a545ae34f437ee60b51d7393af",
        "Grow/Slideshows/GROW_ART_W3_Plan_The_Portrait.html": "f0ed838cc0784199a8164bed797ad9719a42c004647c5d13f1e270faea1dcb6c",
        "Grow/Slideshows/GROW_ART_W4_Create_The_Piece.html": "d54d82e89278d793373227a105641cfa5e4e6f70d5f2459f94ed713039407021",
        "Grow/Slideshows/GROW_ART_W5_Review_And_Improve.html": "83da6d51d453812d44106fedc00885a9466c804b4ca628b3f922caa39baebeb1",
        "Grow/Slideshows/GROW_ART_W6_Artist_Research.html": "079cadb3d7834bc973c4ccdfb671abd28cdbcfc95827fbd35ff7c12b8c262139",
        "Grow/Slideshows/GROW_ART_W7_Share_The_Portfolio.html": "c5587fb0692cd81b786a97b34faa80c2ec0b7f7be70062513dbbd0b02ced8580",
        "Grow/Slideshows/GROW_ART_W8_Festival_Sounds.html": "de4f84c2a8e47ede3e6681daf2b0b5cccb9d3c0eece0091bc2d0339355a135f9",
        "Grow/Slideshows/GROW_HUM_W1_Time_Detectives.html": "5620f5746ad8c4ff3fac4666c5a246a1c40a94f406526e08216d630c17cb1da4",
        "Grow/Slideshows/GROW_HUM_W2_Source_Detectives.html": "eec9cf08faa73e6f92940aadd8b50db9981d875d7b2459115bd7aa01eda59063",
        "Grow/Slideshows/GROW_HUM_W3_Cause_And_Consequence.html": "b4af68fc45de4fd00e7c674d61692fd72383dcc7fd2a2507922bbca756f0e469",
        "Grow/Slideshows/GROW_HUM_W4_People_Who_Shaped_Britain.html": "754508e2846f25aa333fda4c8389fa5cd3b455e6e68a907e9a850df20e829c65",
        "Grow/Slideshows/GROW_HUM_W5_Significance.html": "94d571605978caa7745dd0dc84967a56352c3b53506d3cca8672b5aa2d91be62",
        "Grow/Slideshows/GROW_HUM_W6_Plan_The_Account.html": "d0705c04d673a833b2e1338c5de4fd7062fec419a10bff7588683a673580e62b",
        "Grow/Slideshows/GROW_HUM_W7_Write_The_Account.html": "dc6c727a184ec6b08b433ceadc8cf5b502d7d7fa69c833c142944eae3afb79ec",
        "Grow/Slideshows/GROW_HUM_W8_Where_In_The_World.html": "d96eb576e6f22e5f8ee910ae09f7e8b3fd757ee27d6ac1371a0c616a3cdf038e",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_Humanities_W1_Pick_a_card_and_say_why_you_picked_it.html": "d432a11bdaf0ac940e02877ae315421d464c1a4f2149445285116d4db53fde2e",
        "Humanities/BUILD_W1-W8_2026-27/SHA256SUMS.txt": "24f73f9403d1bc5b8b8be6f7edc6d6f7e39ede4f471c406f3ce1405f19fa984f",
        "LAUNCH_ASDAN/Careers/CAREERS_W1_Know_Myself_for_Work.html": "7d756c0ff55cc4b19d42a831ed9b36a911ce8a2389f8a598c6beb86b6a1d089b",
        "LAUNCH_ASDAN/Careers/CAREERS_W2_The_World_of_Work_and_Its_Sectors.html": "ad31387c3843986cc08e95e508fec6c6d56c93a450bd2c4fa0f7da63f975c64b",
        "LAUNCH_ASDAN/Careers/CAREERS_W3_Labour-Market_Information_and_Pathways.html": "a8d229f49c5127cc9890d73d111fc81c8ecf0a0542779753dc1455b8f3cd52ab",
        "LAUNCH_ASDAN/Careers/CAREERS_W4_Meeting_an_Employer.html": "195ebf594a9bb5eabab0f3c89e9c0ca6a15e81d0482475990c709e656868ed10",
        "LAUNCH_ASDAN/Careers/CAREERS_W5_Matching_My_Profile_to_Opportunities.html": "0c43de349b5f85908d182c8d7b3abb74855268acd4dd60186c455e46868d6fde",
        "LAUNCH_ASDAN/Careers/CAREERS_W6_Setting_SMART_Careers_Targets.html": "e0f7562e571bb7d8056189dc9412c5d0257e64f24429fe05a36b1b4db0efaa78",
        "LAUNCH_ASDAN/Community_Enterprise/COMM_W1_Identify_a_Community_Need.html": "2f429c36473078e8f63eb9565f750e5fc54d5b542bb7b58406c20d8780d88c07",
        "LAUNCH_ASDAN/Community_Enterprise/COMM_W2_Plan_a_Social-Action_or_Enterprise_Project.html": "7aed18099a65a6e48a526abe1af306861c23bdb0ef8e6d19553a3b9faa3a62dc",
        "LAUNCH_ASDAN/Community_Enterprise/COMM_W3_Agree_Roles_Aims_and_Timeline.html": "735315194d72cb7630e5a69721d77c93a04593551e103aa283e99568e7e532d0",
        "LAUNCH_ASDAN/Community_Enterprise/COMM_W4_Partner_with_a_Local_Group_or_Charity.html": "fd9089d69ca6212d57c55502a69eab37eb894df3c6fe416381ad06a559909fd8",
        "LAUNCH_ASDAN/Community_Enterprise/COMM_W5_Begin_Delivering_the_Project.html": "87a6f8cf3bf77756b5819d5f3ccce93a29367873486d6ab5cc1a84f27ed362e0",
        "LAUNCH_ASDAN/Community_Enterprise/COMM_W6_Promote_Our_Project.html": "80d4a42e89127cf5e18485599c17c43908586c6f411b653dad67101dd41e69fa",
        "LAUNCH_ASDAN/Living_Independently/LI_W1_Self-Care_Routines_and_Organisation.html": "cdf5b0b50845188e74dfcc63f73179d4127a15bc593228fb74a2354ed19bcea3",
        "LAUNCH_ASDAN/Living_Independently/LI_W2_Home_Safety_and_Hazard_Awareness.html": "084cf1808b308f406878a3f4272d68be37b63e6128fee2e36e12f924c41cd5a6",
        "LAUNCH_ASDAN/Living_Independently/LI_W3_Laundry_and_Household_Maintenance.html": "06c1c0fb87ae7525cae2ee0e68b1bf9e143a0752bc52403f8ae06fb6f05db630",
        "LAUNCH_ASDAN/Living_Independently/LI_W4_Keeping_a_Clean_Safe_Living_Space.html": "daa4751b99d82d5ef76919674bb8a3a59e74b9eb18405e616a3feb950156afaa",
        "LAUNCH_ASDAN/Living_Independently/LI_W5_Personal_Admin_and_Responsibilities.html": "613a20f1f40ee435f8ed5940bb7abfbadc289a57f19b3cedc24a309139e03b79",
        "LAUNCH_ASDAN/Living_Independently/LI_W6_Plan_and_Shop_for_a_Balanced_Meal.html": "2b15960949ebc2a1f6a996767dfe7445a58fbcc098428f3e79158a1870be6e46",
        "LAUNCH_ASDAN/PEQ/PEQ_W1_Intro_and_Choosing_My_Level.html": "f759aa71ee94d5ea34c25493f1c8a9a8ab8321bc0706888f32320105e59c65a2",
        "LAUNCH_ASDAN/PEQ/PEQ_W2_What_Makes_Communication_Effective.html": "d1975417af5bd27d9e08237fa94c3f8052b9f358ff1026cd89a59fee56bcd3bf",
        "LAUNCH_ASDAN/PEQ/PEQ_W3_Active_Listening_and_Giving_Feedback.html": "4d090a91a79048e14e5827c7197cfd56c2a06d202b0dab4092d36bcfb1681c5c",
        "LAUNCH_ASDAN/PEQ/PEQ_W4_Plan_a_Communication_Activity.html": "e941b91baffa801033c4509a2a594924db3db9887a57933ad66b328db0d3b1c2",
        "LAUNCH_ASDAN/PEQ/PEQ_W5_Deliver_the_Activity_and_Gather_Evidence.html": "6f04bd420fc0ce1f700211244f5c20ff15b53fc7392a0beeae5701e0cc16ac17",
        "LAUNCH_ASDAN/PEQ/PEQ_W6_Review_Progress_and_Sign_Off_the_Unit.html": "2a27768d7235d7b7424c83ae86201d148b2c620e0825a9b63a31e4054cbc000b",
        "LAUNCH_ASDAN/Vocational/VOC_W1_Introduction_to_Vocational_Skills_and_Workplaces.html": "88730c35bb48cea74738080856606af3cc225d6592b0a229c725b8073af0a854",
        "LAUNCH_ASDAN/Vocational/VOC_W2_Health_Safety_and_Hygiene_at_Work.html": "23265b349694dca8af9cd324a5afbf5cbfbfed20481ee1ca11706ba36bed5844",
        "LAUNCH_ASDAN/Vocational/VOC_W3_Following_Instructions_and_Routines.html": "b817da12c47293c14d80c51218edc4064f4dff8733b98088990d1eebcdbc9306",
        "LAUNCH_ASDAN/Vocational/VOC_W4_Teamwork_in_a_Vocational_Setting.html": "b2ca69990cf49761cc9348883205fe37808666b0723985e94d6a7b4741282e64",
        "LAUNCH_ASDAN/Vocational/VOC_W5_Tools_Equipment_and_Safe_Use.html": "68f60201a5991347b967037712c181db0d173dc397b946a93e16c6c635f7f4ce",
        "LAUNCH_ASDAN/Vocational/VOC_W6_Complete_a_Supported_Vocational_Task.html": "d64204d8d680b6933e46792060e4053aad50eef3b46e6f8e89f346ce4f14e408",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/PEQ/PEQ_W10_Make_the_team_plan_usable_Classic.html": "f302fa348f785bf4553a6d1bfdbdc9e4849de3ca95712392a6083e182af9590d",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/PEQ/PEQ_W9_Agree_a_team_plan_that_works_Classic.html": "a2a4da071a35dcc95ce750de04471038ccc8d159860ecdf8d95530c46c0779a0",
        "Launch/Slideshows/LAUNCH_ART_W10_Whose_meaning_is_it_Classic.html": "4c3f6dbc05f8ed3fc967d6c2af53435c13164878ce91ba4b7ea19d9398a0e34f",
        "Launch/Slideshows/LAUNCH_ART_W11_Develop_the_piece_keep_the_decisions_Classic.html": "3bf2233443ec6a37e7ef313984dc31f3ba45130460041c327e4d45b4fead07fa",
        "Launch/Slideshows/LAUNCH_ART_W1_Gallery_Detectives.html": "811bcbaddfdb45d92f60b0531efa95ce2208245c4a9fba0f7586e836bca6ce45",
        "Launch/Slideshows/LAUNCH_ART_W2_Symbolism_Self_Portrait.html": "eb64e2f6b2f03f4d2b9f669107ee86d34ae50c29c72fda8492194100eb4904f0",
        "Launch/Slideshows/LAUNCH_ART_W3_Practitioner_Research.html": "e8fa088854a93f822293fb2149c56546e3ba2c9b83129d053d7f3379052d92a9",
        "Launch/Slideshows/LAUNCH_ART_W4_Refine_With_Feedback.html": "2b7f271e05683c4791fdabae44de539c3c25400b8de443735a89aee8e570b1fd",
        "Launch/Slideshows/LAUNCH_ART_W5_Plan_The_Experience.html": "bd57a4cf4c750d4e063b19dcaea4cb7a9b66cda9d6f6a5c4e2abaa87ef8bbed9",
        "Launch/Slideshows/LAUNCH_ART_W6_Experience_The_Event.html": "69d9e035ffbac3954cb041eafe5c6a38c17a7dc969a5df3f2a635eeeca1f34d3",
        "Launch/Slideshows/LAUNCH_ART_W7_Begin_The_Review.html": "a3269e85af1f88a891d89ae13b6f5fecdb437df2b9b86014e35f404971c5fa71",
        "Launch/Slideshows/LAUNCH_HUM_W1_Source_Investigation.html": "6fbaa72c212f16c305ca37a0d55315b73a76410f97fc905a9edb2492d94bcac0",
        "Launch/Slideshows/LAUNCH_HUM_W2_Cause_Consequence_Courtroom.html": "736e9ccb4cfbd7df9555431a7e0b5b8ebaf75ea16996d87477fa3edbcafc8c86",
        "Launch/Slideshows/LAUNCH_HUM_W3_Archive_NOP.html": "f71b1a3d0bbd504e5944ffb5353484b2fd7f48fb2761c71479eae55ee4846b0b",
        "Launch/Slideshows/LAUNCH_HUM_W4_Century_Of_Change.html": "449fe59725dac7decd28750079dd1be4e32da560d9e3def23e2154885cbacbc4",
        "Launch/Slideshows/LAUNCH_HUM_W5_People_Modern_Britain.html": "2004ceb8b20e148e9b70d00b043b158a79eee64ac6005d2014501700fae7aed9",
        "Launch/Slideshows/LAUNCH_HUM_W6_Structured_Account.html": "5aba5f5ecca5b813088fa95ddab562c7408811c161af35dea36e7cf7c5dbbecf",
        "Launch/Slideshows/LAUNCH_HUM_W7_Source_Assessment.html": "a6f1c5d4cb96b36fa719a1d625f2e300c64a0370e2ccb2d99a76fc0871cd5aa2",
        "Launch/Slideshows/LAUNCH_HUM_W8_OS_Map_Skills.html": "6d2ebc199e7c8214c5f9357119ad920811b6452d9ae23388789a9a5d9d06e04b",
        "Launch/Slideshows/LAUNCH_HUM_W9_Find_it_with_a_grid_reference_Classic.html": "a1c12d60dd7594034c9a4750547e590968e9115e0ede0442d06672f3c7002011",
        "Science/Build/W27-W34_2026-27/SCI_B_W27_The_Plant_Parts_Atlas.html": "0e6fe6b06f65844f2deeeeb8cc6f990a49a546944c0d4b6781e04b4baf29878d",
        "Science/Build/W27-W34_2026-27/SCI_B_W28_The_Plant_System_Service_Desk.html": "d57f609844bff89765a47b3c62ef8c82c06c3eb2748df495982b42c04f9a669f",
        "Science/Build/W27-W34_2026-27/SCI_B_W29_The_Growth_Needs_Clinic.html": "275e1566b0c36c809bac698b55d63f057cdc300aa76ad3a051d76a3cc933bae5",
        "Science/Build/W27-W34_2026-27/SCI_B_W30_The_Water_Trial_Planning_Board.html": "2f6fd000764ad6a03981632a4b2617c4ee26510da9dbe8354dd07a5ca0c46f47",
        "Science/Build/W27-W34_2026-27/SCI_B_W31_The_Growth_Record_Studio.html": "c3fab741f13f4ee78fd731f047445ccc1c90bf07d69054450d2180d5be50ecd4",
        "Science/Build/W27-W34_2026-27/SCI_B_W32_The_Water_Path_Detectives.html": "49a38ec372e84f19fd286ae5dc403cbb6bd4d0a48257f85a7b61960f052b0330",
        "Science/Build/W27-W34_2026-27/SCI_B_W34_The_Friction_Surface_Lab.html": "54ad1e8e49295f7a83e583a0cb1a1c4fa5761fa647f96d9d6095cf813f4233e1",
        "Science/Build/W27-W34_2026-27/SHA256SUMS.txt": "af86a2385ec9b027f302facb9c16868bfda27ffdc72b61ff0167e128ceb7fa7f",
        "Science/Grow/W27-W32_2026-27/SCI_G_W27_The_Flower_To_Seed_Investigation.html": "d0f8421584fb1d2f53d61c1cf2a27f8b5e050902270da1733c863f0a4901acc9",
        "Science/Grow/W27-W32_2026-27/SCI_G_W28_The_Plant_Reproduction_Strategy_Studio.html": "2405876518fa44549148d87e903e568976ceeb52f87d82259424dd5362748033",
        "Science/Grow/W27-W32_2026-27/SCI_G_W29_The_Seed_Dispersal_Design_Lab.html": "29fda86be95448eacdd0a1b294b2051aeb1526a01d7a13914fe6702d48339ab0",
        "Science/Grow/W27-W32_2026-27/SCI_G_W30_Reversible_Change_Detectives.html": "d871f6c8949164336566d17470e9dad161e9d3a1f025051ef8abf35111db36de",
        "Science/Grow/W27-W32_2026-27/SCI_G_W31_The_Recovery_Methods_Workshop.html": "7e488cbd2d25fc63580005b3e7d5b90eaa742c80807d53c3b4f050b21e8fdde4",
        "Science/Grow/W27-W32_2026-27/SCI_G_W32_Change_Detectives_What_Became_Something_New.html": "589230d8ffb1ccb020352cc7f9bea7ca8697898bd9d4a16c51bf9e8f875488a3",
        "Science/Grow/W27-W32_2026-27/SHA256SUMS.txt": "a942843a7215fff7767be2fa46378ebd3e838474b25cb83a201432a6303a8072",
        "Science/Launch/W27-W34_2026-27/SCI_L_W27_Hormone_Messages_The_Control_Room.html": "876cc76f641e2200afeeaab6a54715e2d85225b96a9e7ec0a57faaf7b3da7170",
        "Science/Launch/W27-W34_2026-27/SCI_L_W28_Blood_Glucose_Build_The_Control_Model.html": "7367e6422feda62a2f5ae13fbc7d2791dd7123eaa679f94e6b8fe87afe7313c4",
        "Science/Launch/W27-W34_2026-27/SCI_L_W29_Double_Circulation_Engineer_The_Route.html": "e806d4c0b007f1b67430e44a334e8fbb314bdf8977ff6eff999e395879a0e0d7",
        "Science/Launch/W27-W34_2026-27/SCI_L_W30_Exchange_And_Ventilation_Two_Linked_Jobs.html": "7d99767b58896b20f8e6bc5b0089eb8444c242450f1431c80d85d209999acdf1",
        "Science/Launch/W27-W34_2026-27/SCI_L_W31_Animal_Systems_The_Evidence_Challenge.html": "596b5542a3ca4a8f29abbf76f9a4e33288abbbf0f0a780b38d651fcda7b5f30a",
        "Science/Launch/W27-W34_2026-27/SCI_L_W32_Topics_7_8_Mechanisms_Checkpoint.html": "7c5bd4c465fac0187880a974ea759e9111a72f3bca7f92e1ae1ff768b553037e",
        "Science/Launch/W27-W34_2026-27/SCI_L_W34_The_Border_Brief_An_Ecosystem_Evidence_Web.html": "2ec159556c209b42fbc63bcc78581eab5f42fc8e039f4e78016af255531dcdbd",
        "Science/Launch/W27-W34_2026-27/SHA256SUMS.txt": "2e105c24d39ab9a809f802aa12f6b5954698b97cc1fbe386d6092beb878595aa",
        "biology/Bio_Respiration_Limewater_Exercise.html": "eeb1066ee746094645af1345058bf372245e41389920af3bdd70e3f6243aa2b5",
        "biology/Chem_Making_Limewater.html": "0181c59e2dd6fec8ba09e11e752bc1a327bf8cdb726daf98afc3491779cefc0a",
        "biology/Testing Breath - FINAL Observation Lesson (1).html": "60621fcff3fd9ee7faddcccdb674b1f5bb7dcae6c7cbf1702ff32aada171bd7a",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W02_Behaviour.html": "e41021b59fea32e60b9a6fd6d20225a09d2530368a54dad71dc1abda68c14659",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W02_KCSIE.html": "f7477fb24cb3b14d9302df55aa4308445c662d688be30a85c5c0e92fb933229b",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W02_Safeguarding.html": "fe55e3a0ae9b334c61ae4a1d7bbb5f8bdb1618662df4696a39b873027f00cd85",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W02_Values.html": "a2c5196f18d3836be806f4ff0637bd88a300abf622b6630ce1e0cc17418b885a",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W03_Behaviour.html": "3ad3a3d70af1331c0a7acc04849aaafdac6794659cdc4c77d3124dd0ddfd4085",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W03_Safeguarding.html": "2996e85d701f9324dd03dcc664957eaf0d14d934accf129f4f7d6e2435d19c11",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W03_Values.html": "0431e6f1d334bdd760ded644957d9256fb35ad73afcc6cc37eb7d86b2ae66e6e",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W04_Behaviour.html": "998c4b0a953802fc233efc2199d0bc88ca3ef000371dd21c70cf82e2e3552c83",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W04_Safeguarding.html": "02930eddd7884ed17d8b4219e6432de4dc3051a498ad30cf3f8bd67c87681e7f",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W04_Values.html": "73973286dcc48388f48213e8ed6cad60c97f1bfdf6f956dee541cc6a27b74094",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W05_Behaviour.html": "d81bc2adcb4d87b639f3f1490ff0e4b81e0e9b991c0f6418f112b27f888f2567",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W05_Safeguarding.html": "83ea6170413a94fd712f405288366bab20f473c0bc3d02b1e3510aca5274db49",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W05_Values.html": "677621da130abaa8287521574ddfd48af374135553abeb52ed573338860ebcdf",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W06_Behaviour.html": "15e45310c53cc64d6530daf0ed310003ea151f0e911a700cb96441afc93a1291",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W06_KCSIE.html": "8839d69dd4a86f7b6125d9b54e4c38d81f1efa6c73575a4c25a423b4ba9151c0",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W06_Safeguarding.html": "cfbafddc189d8e1ce670fbb35fb841a7d798887ab98290bedd10c636ba791e60",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W06_Values.html": "208154a4f2a01904648778820d5fe9a98fdda31decd50425bfa7f3cea7fa3e5c",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W07_Behaviour.html": "2b5d08e59f4afccd1f8818acc0c7566ba661c4edbc0c44156b8293fbc64da1a2",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W07_KCSIE.html": "3fa8e087203c08369efe1d4bbf8f5d47e9bec6b4f17106410b07473d2d35726e",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W07_Safeguarding.html": "a4c30d616395ea535566a1fd163a0566556d59bc5344bed48f9825041bce98f9",
        "Tutor_Time/Autumn_2_2026-27/TT_A2_W07_Values.html": "7984f7e968f5e6ee8a0120aac0778944e29540a3f6c99d2e25a4d55ee810ad2f",
        "Tutor_Time/Autumn_2_2026-27/START_HERE.html": "b62860d7ef6ca89919f28d1f5e7427ad14147e73435ad98839808fc33dcb09f9",
        "Tutor_Time/Autumn_2_2026-27/Scheme_of_Work.html": "9376cd89e11706db3ac215dcf0ab6054238eeb83ed993dbb2fb34b3a229d84c8",
        "tools/catalogue/manifest_tutor_time_a2_terms.json": "4f42c543f1de5a7226c5e8dc8b99f6c03655d03867a60c78e18353c4d9db8ef3",
        "Games/WorldCup_ThreeLions_Final.html": "fcf4f6f1624b990fba86aec53692ffc2423c0c22a0a57cfb14fb3d111ba429c0",
        "Games/WorldCup_v3_MatchDirector.html": "8a35d72c00b255d309b034533c33356a8bcf9f1c51d6cbe17672f080edb3c528",
        "Games/WorldCup_v5_Showdown.html": "f4ab26c52e9c831b3fad8c4927c3ea7821e5dcd5a6e8438dcb020f25797d6159",
        "Games/voxelcraft.html": "2146cd3b20da15d007978c99d9a04138d003fec6ad06f893016e17ae27658941",
        "Games/Match_Director.html": "cf114ae9313c06c4b555fcfff4a49e2fc919dafbbde5a1c34f9474889ca28f74",
        "Games/Cup_Showdown.html": "07796c9e918a214234cee74fdddc15449097f881a7816b144f874b730570bed0",
        "Games/Block_Builder.html": "6241089e5c0f2071faa3729323edad42183144943468a8c8e0a67bad563fc409",
        "5_6 Local Choice/index.html": "5fd8687fe8f818e28405120b1e633bfaedfa6c2a3652a1238dbaa42def833c00",
        "tools/verify_games_offline_runtime.mjs": "0a728df9507068bb93ca4e0fccf7ac481b317e8f6ea67ee4216b3ca501349cb6",
        "tools/verify_playable.mjs": "92be84f1cae169a53a688c6322e02202d226b2f1c6c6661cf24c8549fed95f9e",
        # PUBLIC WORDS SWEEP A2 (24 Nov 2026, Lessons #951, ruling thread 24 Nov): 53 published pages that were never pinned
        # take the public pathway display names in visible text and titles. Each is admitted by its own reviewed bytes,
        # the same 53 named in REVIEWED_PATHS of tools/catalogue/pin_catalogue_contract.py; digests taken from the files,
        # never typed.
        "Art/Build/Autumn2_Printable_Weekly_Evidence_Pack.html": "6a1d3ed833ab0b59ec4a8c850c00c6f94e9398cd69b6b506059fc4f648f42238",
        "Art/Build/Autumn2_Scheme_of_Work.html": "d345a7cc794f49b9855eb9db59a5866138d1d0ec94ee38b26bef1917a61bdd0c",
        "Art/Build/Autumn2_Studio_Session_Run_Sheets.html": "e9e297d8bb34fd88b5130e0b537e6ace3b7043156b9afd758ec615ef4be9c668",
        "Art/Build/Printable_BUILD_Weekly_Evidence_Pack.html": "9b17aa9a0f599931f5a2da6af66b92100979326fde51128343541da49ddd21b1",
        "Art/Build/Scheme_of_Work.html": "9958fe4ca3b31c24298e5b61a80a4cb2896cfbe070ba5578d487fd948921cb4f",
        "Art/Build/Spring1_Printable_Weekly_Evidence_Pack.html": "1b12652b2b252db2d4d4e34acc8ddf6c1cd8e6e09b98fccfd1d128e11e49a8ad",
        "Art/Build/Spring1_Scheme_of_Work.html": "9cd799f38afe19cbd5aa2e297102e09e7c3d31948bb9055f2ca5bd78db0106ef",
        "Art/Build/Spring2_2026-27/START_HERE.html": "b081301512603e06386d9803e5e3f3ca25b76eb8b7419445197b8ce3b4768a70",
        "Art/Grow/Printable_GROW_Evidence_Lundy_and_LAUNCH_Pack.html": "d7f76280ed66fe302dd586133f86688bd1733b9b642695e14c043dbadcfcf0d6",
        "Art/Grow/START_HERE.html": "960262591476a95244c413985c295f2a278f54fdbff895e1de8d742468b95a9b",
        "Art/Grow/Scheme_of_Work.html": "cb1d6f9e8895041fc366815304c654e587eb5861c0d09bb8f7d7b8e3c0fdb14d",
        "Art/Grow/Spring2_2026-27/START_HERE.html": "010f6224b5c6e29f490e0d1a71958901e2c5190f46be3d16635e734a05c2f6ba",
        "Art/House_Standard_and_Safety.html": "997e375b9fdae4e793a2fc5b024580dd32110c70f573c89342b9839ee210c43b",
        "Art/Launch/Printable_LAUNCH_Evidence_and_Lundy_Pack.html": "fe4b21cb21d040c5ee280cb6fd9f3e83ab0364d787ec244137921292b05d5784",
        "Art/Launch/START_HERE.html": "0fdc1f3366c833c05facbd992b45f3cfce61d6ab7a6399da2f702b8349cebed9",
        "Art/Launch/Scheme_of_Work.html": "5ca9c1841b2df22a37b26d1b84ed909b61ba1883f0327cd30503eac8d17d7022",
        "Art/Launch/Spring2_2026-27/START_HERE.html": "872d39ffb9842e3dee01b40b249ec2333dc3db9a25f1bdbb996c0ce2ae8efe48",
        "BUILD_ASDAN/BUILD_ASDAN_Hub.html": "b66fdfe7a8718c81cdafd7322a519b7ca9d41aee65fe50f90c70c01be46f93a6",
        "BUILD_ASDAN/Careers/START_HERE.html": "32655071d2e3578b1e37d30240c741d905fdb22555e3495c4bd6b073ab787c90",
        "BUILD_ASDAN/Community_Project/START_HERE.html": "b67a7c5f2fcc81256826e69449d94f5e00fd3809e2d924a9a8ac91c6defba3fc",
        "BUILD_ASDAN/Duke_and_Enterprise/START_HERE.html": "ede6df30b172c97d240bb3b3e770e6cfbff666127c295e51d6afbe1ede8f4a60",
        "BUILD_ASDAN/FoodWise/START_HERE.html": "088bcd9cc86f0e8790fece26a2d88db77da6b5286029ae04b8ea708b24bd0044",
        "BUILD_ASDAN/Living_Independently/START_HERE.html": "3757fa802d1ccbc762805a0cd8b574ac4b02e6c28dfb2c95c8f6aab5241f7642",
        "BUILD_ASDAN/Resources_and_Tools.html": "414d861fffb7fd404a7678d9a420504f8ada9e8c8849589615ee0caabdfca686",
        "BUILD_ASDAN/Scheme_of_Work.html": "02edb33682530500d1f08549bbcc0745489928639641001b3f14e346da2dbe64",
        "DT_Community_Upcycling/Scheme_of_Work.html": "8675d096fede2b4d31625343ce4e259e167cde2d510af948d4aa2548b62a5a97",
        "DT_Community_Upcycling/Weekly_Plan.html": "9e5b9c2364771f318155273783a6c74e6e2bb7c8fde6a88aa2d7850de19b318a",
        "GROW_ASDAN/Enterprise/START_HERE.html": "035d833e37ca75c6419ae901cf3c9ac95fe91b4e11e40de805a91a1f1947bd9c",
        "GROW_ASDAN/GROW_ASDAN_Hub.html": "269ccb82ae39fc76db108b37e60e2d8bfe74a034961ca921d6fe93068e726cae",
        "GROW_ASDAN/PEQ/START_HERE.html": "f4337b1a6e85170e5aba20aa8f90db356c3f47a42e9d42ad0828b9629b3c0001",
        "GROW_ASDAN/PEQ_L2_Kitchen/Cooking_Handover.html": "f640e4c213e7234887f416aea4b28c7e25dfcd5fdb9f190353aa612acb7fcc77",
        "GROW_ASDAN/PEQ_L2_Kitchen/Criteria_By_Week.html": "8f2c87a54e0d2f31429923831313d38a34a5de0204a721adec50bb4ae9967bdc",
        "GROW_ASDAN/PEQ_L2_Kitchen/Kitchen_Completion_Checklist.html": "68fe0f3199994de1140f67de8b67c3b99b7bc699b765690ac7b247f7c3bb81c8",
        "GROW_ASDAN/PEQ_L2_Kitchen/Kitchen_Week_Shell.html": "0e08ad99379d22a9fb915e13a3201123642d38e6e2972016e675a7425da26167",
        "GROW_ASDAN/PEQ_L2_Kitchen/Scheme_of_Work.html": "391c6cd6f062fd2393d31b1000fbd588cd6cffc4c846fe9c99b9263e64f3e2ed",
        "GROW_ASDAN/PEQ_L2_Kitchen/Staff_Kitchen_Guide.html": "f9435d8ad3ade16fb17aca5aa4549e162dc235ab572015763970a35fe1021116",
        "Humanities/BUILD_Printable_Pack.html": "1b26c63dccf1379b9f50c20b4a4bc283059bbdc7c66e42c81b450c11d554f089",
        "Humanities/BUILD_W9-W14_2026-27/START_HERE.html": "e3a505e983022c63ace7831bf24b6cc64e870232c2596ee5f11e563f66b59d85",
        "Humanities/GROW_Printable_Pack.html": "87e31159fca17c826bac36f3f5fd24b253eeabe488792706354d39f3e35be2f2",
        "Humanities/LAUNCH_Printable_Pack.html": "6ee1e7955ced367bb87177399ea219597dfaba20bec53d99d909590efcb1cb31",
        "Humanities/LAUNCH_W9-W14_2026-27/START_HERE.html": "49a206d34c10159acf90bc9dfbbbbbbbfb787b55ba402da37928197d7b3725c9",
        "LAUNCH_ASDAN/Careers/START_HERE.html": "1f46cdee4d0b08c02c204e2eb43d07734d8642fc90702184c92eacab3a2dd4cf",
        "LAUNCH_ASDAN/Community_Enterprise/START_HERE.html": "4378f75790969ab6d10b74d23bf1cd51b5793094bb2c83dbd20268fd2f93c26e",
        "LAUNCH_ASDAN/LAUNCH_ASDAN_Hub.html": "13a1e9bf1355bb2f890a887cc7c7ece4bc12bf85d9db33e149be4a405556a172",
        "LAUNCH_ASDAN/Living_Independently/START_HERE.html": "1e8902178f602c6c55748e1f81ae32f8bf3a41297f3c95add520a48d9d63dfa2",
        "LAUNCH_ASDAN/PEQ/START_HERE.html": "d8f9982782ff1efa54f7f61f8a6b2df192cebd012de55c10bee29b8cc5e5f39f",
        "LAUNCH_ASDAN/Vocational/START_HERE.html": "032fef6578e757de462fa4f2e8580ef3f7b14ccb97c11beb1ca47400d62d2418",
        "Science/Build/W8-W13_2026-27/START_HERE.html": "784ac610c020d554757097824873096e505731ed698262fc3ff091938a0158f0",
        "Science/Build/v4_fieldops/index.html": "3176aa828a3b1867f09e330aca8535d7b4fe3a0cfef774c6a3ff8944024cd9c4",
        "Science/Grow/W8-W13_2026-27/START_HERE.html": "4cd49abf556ed9529948069dd2a6b2714c9e1438f19359c365bb7fe0594acffe",
        "Science/Launch/W8-W13_2026-27/START_HERE.html": "e27a8c68c89345bbbd9c47f581c37b3b6f1b449dd355e2950ec77ecb8694c2eb",
        "build_asdan.html": "b3f80b0ceb14759ac40b0580b876eebd4abac8a92366c0575ca8866c08de81da",
        "build_dt_upcycling.html": "f051fa9845163b9bc321cc5b16402076d2e0ce93f5aa311c2e42c208156242cc",
        # FLIGHT 81 (25 Nov 2026, ruling thread 25 Nov): the two assembly decks rebuilt by #774 on 2 Nov were catalogued but
        # never pinned, so that rebuild could drop their teacher-tools include unseen. Each is admitted by its own reviewed
        # bytes (the include restored), the same two named in REVIEWED_PATHS of tools/catalogue/pin_catalogue_contract.py;
        # digests taken from the files, never typed.
        "Assembly/Behaviour Focus/resilience_assembly.html": "4d035e6b3bf70a379721439186a8815da1c1d61108514103468174fdac8bacb5",
        "Assembly/KCSIE/emergency_kcsie_assembly (1).html": "10428b62e9e7d298a359cf746b93898e82cfc2e02509c2a0fd0d975eaba46dc9",
        "Art/Build/CREATIVE_ARTS_A2_W04/Public/ART_BUILD_A2_W04_P2_Classroom.html": "0616c6eb509f1b15f1ebd47dd9f2ee480dac516603ecc71c3bc7c951d8ed8a66",
        "Art/Grow/CREATIVE_ARTS_A2_W04/Public/ART_GROW_A2_W04_P2_Classroom.html": "1c137fcd0071b826a202696cc9bd9b215ae15add0996804096c193d74c00f438",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/GROW_SCI_A2_W04_P1_Classroom.html": "8eaed0db2ee8634b6a87eacbe3e1e7c25d46866fcb64ea72a442be9dad4ecf99"
    }
}
# END REVIEWED CATALOGUE PINS

# These semantic pins are deliberately outside the movable file/manifest block.
# Neither the catalogue pin tool nor the generic manifest pin tool can bless
# an edited, deleted or reordered original resource, or an extra lesson row.
# Ruling qp-2 (A-wide, os-4, 11 Oct 2026): the original rows are 734 plus the 21 reviewed rows the A19/A24
# catalogue refresh interleaves (additive: with them taken out, the 734 are in their reviewed order, unedited).
CATALOGUE_ORIGINAL_ROWS = 755
# Re-cut 2026-11-08 (ruling thread, label rule): the same 755 rows with the place word removed from their subject, family, title and desc values; no row added, removed or reordered. Previous digest d4714b20.
CATALOGUE_ORIGINAL_ROWS_SHA256 = "15150552200dcf96089afd27ec81b5712a63aef929d07e62544dda6fa53b703b"
# The appended rows are the 49 reviewed hub rows followed, since UX2 D3
# (2026-09-08), by the companion-pack entries DERIVED from
# data/companion-packs.json by tools/ux2/companion_catalogue.py. The count and
# digest below are re-cut by tools/catalogue/pin_catalogue_contract.py from
# rows it has verified against that derivation; an edit to any appended row,
# a removed pack row or an extra lesson row still reds here.
CATALOGUE_SHELF_ROWS = 881
# UX2 A1: keys that may be appended to an original row without moving its
# digest (see catalogue_errors). Nothing else is additive. No original row
# carried either key before the ruling (measured 2026-09-08: 0 of 734), so the
# second set is empty and the allowance cannot launder a pre-existing value.
CATALOGUE_ADDITIVE_TAG_KEYS = frozenset({"halfTerm", "unit"})
CATALOGUE_ORIGINAL_KEYS_BEFORE_TAGS = frozenset()
# Re-cut 2026-11-17 (ruling thread, ruling A and the Week 8 goal rule): 15 reviewed rows return at their earlier place, same ids as reviewed in 26ec786d (a1aaa-sci-launch-a1-w03-l1-microscopy-and-total-magnification, a1aaa-sci-launch-a1-w03-l2-calculating-magnification-and-unit-conversions, a1aaa-sci-launch-a1-w03-l3-magnification-exam-questions-and-scale-bar-lab, a1aaa-sci-launch-a1-w04-l1-diffusion-net-movement-down-a-concentration-gradient, a1aaa-sci-launch-a1-w04-l2-diffusion-in-the-lungs-alveoli-adaptations-and-testing-breat, a1aaa-sci-launch-a1-w04-l3-explaining-diffusion-in-the-exam-causal-chains-and-command-w, a1aaa-sci-launch-a1-w05-l1-osmosis-net-movement-of-water-across-a-partially-permeable-m, a1aaa-sci-launch-a1-w05-l2-osmosis-core-practical-potato-cylinders-and-percentage-chang, a1aaa-sci-launch-a1-w05-l3-analysing-and-evaluating-the-osmosis-practical-zero-crossing, a1aaa-sci-launch-a1-w06-l1-active-transport-moving-particles-against-a-concentration-gr, a1aaa-sci-launch-a1-w06-l2-active-transport-in-root-hair-cells-and-the-gut-adaptations-, a1aaa-sci-launch-a1-w06-l3-comparing-diffusion-osmosis-and-active-transport-decision-la, a1aaa-sci-launch-a1-w07-l1-topic-1-knowledge-round-up-connecting-microscopy-diffusion-o, a1aaa-sci-launch-a1-w07-l2-decoding-gcse-command-words-across-topic-1-describe-explain-, a1aaa-sci-launch-a1-w07-l3-topic-1-independent-exam-practice-feedback-repair-microscopy), and one appended row, dy4-sci-build-a1-w08-p2-show-what-you-know-about-body-science, one field, its desc, now carries the learning goal its page states word for word; no other row added, removed, reordered or edited (with the 15 dropped and that desc put back the 656 rows digest to cd22ca8f). Previous count 656, previous digest cd22ca8f.
# Re-cut 2026-11-17 (ruling thread, "R-RAISE for Autumn 1", on the owner's standing word of 2026-11-16): 21 reviewed rows for the RE Autumn 1 pack lessons of weeks 1 to 7 rebuilt on the Week 8 model page are added straight before the Autumn 2 block (a1-re-build-w01-special-things-and-why-they-matter, a1-re-build-w02-special-books-and-places, a1-re-build-w03-a-story-of-belonging, a1-re-build-w04-respecting-special-objects, a1-re-build-w05-similarities-between-beliefs, a1-re-build-w06-belonging-and-peace, a1-re-build-w07-sharing-something-special, a1-re-grow-w01-beliefs-and-worldviews-in-our-community, a1-re-grow-w02-how-beliefs-shape-identity, a1-re-grow-w03-diwali-festival-story-and-meaning, a1-re-grow-w04-hanukkah-and-the-theme-of-light, a1-re-grow-w05-christmas-and-christian-belief, a1-re-grow-w06-comparing-festivals-of-light, a1-re-grow-w07-remembrance-and-shared-values, a1-re-launch-w01-belief-identity-and-belonging-in-adult-life, a1-re-launch-w02-key-beliefs-across-two-worldviews, a1-re-launch-w03-sources-of-authority-and-meaning, a1-re-launch-w04-festivals-shared-values-and-the-day-of-peac, a1-re-launch-w05-a-structured-explain-response, a1-re-launch-w06-remembrance-and-peace-across-beliefs, a1-re-launch-w07-belief-and-identity-assessment); no other row added, removed, reordered or edited (with the 21 dropped the 671 rows digest to ee87b6d2). Previous count 671, previous digest ee87b6d2.
# Re-cut 2026-11-17 (ruling thread, "R-RAISE for Autumn 1", on the owner's standing word of 2026-11-16): 14 reviewed rows for the Humanities Autumn 1 pack lessons of weeks 1 to 7 rebuilt on the Week 8 model page are added straight before the Autumn 2 block (a1-humanities-grow-w01-time-detectives, a1-humanities-grow-w02-source-detectives, a1-humanities-grow-w03-cause-and-consequence, a1-humanities-grow-w04-people-who-shaped-the-country, a1-humanities-grow-w05-how-big-a-deal, a1-humanities-grow-w06-plan-the-account, a1-humanities-grow-w07-write-the-account, a1-humanities-launch-w01-source-investigation, a1-humanities-launch-w02-cause-and-consequence-courtroom, a1-humanities-launch-w03-archive-nature-origin-and-purpose, a1-humanities-launch-w04-century-of-change, a1-humanities-launch-w05-people-and-social-change, a1-humanities-launch-w06-structured-account, a1-humanities-launch-w07-source-assessment); no other row added, removed, reordered or edited (with the 14 dropped the 692 rows digest to 3ddb2312). Previous count 692, previous digest 3ddb2312.
# Re-cut 2026-11-17 (ruling thread, group D pilot, on the owner's standing word of 2026-11-16): 14 reviewed rows for the Science Autumn 1 lessons are added as new listed pages (a1list-sci-build-a1-w01-p1-what-can-i-show-about-bones-and-moves-part-1, a1list-sci-build-a1-w01-p2-what-can-i-show-about-food-part-2, a1list-sci-build-a1-w02-p1-what-else-can-i-show-about-bones-and-moves-pa, a1list-sci-build-a1-w02-p2-what-else-can-i-show-about-food-and-feeding-p, a1list-sci-grow-a1-w01-p1-forces-machines-and-fair-tests-part-1, a1list-sci-grow-a1-w01-p2-earth-planets-and-the-moon-part-2, a1list-sci-grow-a1-w02-p1-what-else-can-i-show-about-forces-and-tests-pa, a1list-sci-grow-a1-w02-p2-what-else-can-i-show-about-space-models-part-2, a1list-sci-launch-a1-w01-l1-cells-images-and-scale, a1list-sci-launch-a1-w01-l2-movement-into-and-out-of-cells, a1list-sci-launch-a1-w01-l3-enzymes-investigations-and-evidence, a1list-sci-launch-a1-w02-l1-cells-and-scale-further-baseline-evidence, a1list-sci-launch-a1-w02-l2-cell-transport-further-baseline-evidence, a1list-sci-launch-a1-w02-l3-enzymes-and-results-further-baseline-evidenc); no other row added, removed, reordered or edited (with the 14 dropped the 706 rows digest to a34ff73a). Previous count 706, previous digest a34ff73a.
# Re-cut 2026-11-17 (ruling thread, group D pilot, on the owner's standing word of 2026-11-16): 13 reviewed rows for the Vocational Autumn 1 lessons are added as new listed pages (a1list-voc-build-a1-w01, a1list-voc-build-a1-w02, a1list-voc-build-a1-w03, a1list-voc-build-a1-w04, a1list-voc-build-a1-w05, a1list-voc-build-a1-w06, a1list-voc-build-a1-w07, a1list-voc-launch-a1-w01, a1list-voc-launch-a1-w02, a1list-voc-launch-a1-w03, a1list-voc-launch-a1-w04, a1list-voc-launch-a1-w05, a1list-voc-launch-a1-w06); no other row added, removed, reordered or edited (with the 13 dropped the 720 rows digest to e86b7783). Previous count 720, previous digest e86b7783.
# Re-cut 2026-11-17 (ruling thread, group D pilot, on the owner's standing word of 2026-11-16): 20 reviewed rows for the Careers Autumn 1 lessons are added as new listed pages (a1list-careers-build-a1-w01-p1, a1list-careers-build-a1-w01-p2, a1list-careers-build-a1-w02-p1, a1list-careers-build-a1-w02-p2, a1list-careers-build-a1-w03-p1, a1list-careers-build-a1-w03-p2, a1list-careers-build-a1-w04-p1, a1list-careers-build-a1-w04-p2, a1list-careers-build-a1-w05-p1, a1list-careers-build-a1-w05-p2, a1list-careers-build-a1-w06-p1, a1list-careers-build-a1-w06-p2, a1list-careers-build-a1-w07-p1, a1list-careers-build-a1-w07-p2, a1list-careers-launch-a1-w01, a1list-careers-launch-a1-w02, a1list-careers-launch-a1-w03, a1list-careers-launch-a1-w04, a1list-careers-launch-a1-w05, a1list-careers-launch-a1-w06); no other row added, removed, reordered or edited (with the 20 dropped the 733 rows digest to d7f2f7b4). Previous count 733, previous digest d7f2f7b4.
# Re-cut 2026-11-17 (ruling thread, group D pilot, on the owner's standing word of 2026-11-16): 12 reviewed rows for the DT Autumn 1 lessons are added as new listed pages (a1list-dt-build-a1-w01-p1, a1list-dt-build-a1-w01-p2, a1list-dt-build-a1-w02-p1, a1list-dt-build-a1-w02-p2, a1list-dt-build-a1-w03-p1, a1list-dt-build-a1-w03-p2, a1list-dt-build-a1-w04-p1, a1list-dt-build-a1-w04-p2, a1list-dt-build-a1-w05-p1, a1list-dt-build-a1-w05-p2, a1list-dt-build-a1-w06-p1, a1list-dt-build-a1-w06-p2); no other row added, removed, reordered or edited (with the 12 dropped the 753 rows digest to b2091d62). Previous count 753, previous digest b2091d62.
# Re-cut 2026-11-17 (ruling thread, group D pilot, on the owner's standing word of 2026-11-16): 24 reviewed rows for the Community Projects Autumn 1 lessons are added as new listed pages (a1list-community-build-a1-w01-p1, a1list-community-build-a1-w01-p2, a1list-community-build-a1-w02-p1, a1list-community-build-a1-w02-p2, a1list-community-build-a1-w03-p1, a1list-community-build-a1-w03-p2, a1list-community-build-a1-w04-p1, a1list-community-build-a1-w04-p2, a1list-community-build-a1-w05-p1, a1list-community-build-a1-w05-p2, a1list-community-build-a1-w06-p1, a1list-community-build-a1-w06-p2, a1list-community-grow-a1-w01, a1list-community-grow-a1-w02, a1list-community-grow-a1-w03, a1list-community-grow-a1-w04, a1list-community-grow-a1-w05, a1list-community-grow-a1-w06, a1list-community-launch-a1-w01, a1list-community-launch-a1-w02, a1list-community-launch-a1-w03, a1list-community-launch-a1-w04, a1list-community-launch-a1-w05, a1list-community-launch-a1-w06); no other row added, removed, reordered or edited (with the 24 dropped the 765 rows digest to 62c51d18). Previous count 765, previous digest 62c51d18.
# Re-cut 2026-11-17 (ruling thread, group D pilot, on the owner's standing word of 2026-11-16): 20 reviewed rows for the Vocational Autumn 1 lessons are added as new listed pages (a1list-voc-challenge-build-a1-w01-p1, a1list-voc-challenge-build-a1-w01-p2, a1list-voc-challenge-build-a1-w02-p1, a1list-voc-challenge-build-a1-w02-p2, a1list-voc-challenge-build-a1-w03-p1, a1list-voc-challenge-build-a1-w03-p2, a1list-voc-challenge-build-a1-w04-p1, a1list-voc-challenge-build-a1-w04-p2, a1list-voc-challenge-build-a1-w05-p1, a1list-voc-challenge-build-a1-w05-p2, a1list-voc-challenge-build-a1-w06-p1, a1list-voc-challenge-build-a1-w06-p2, a1list-voc-challenge-grow-a1-w01, a1list-voc-enterprise-grow-a1-w01, a1list-voc-enterprise-grow-a1-w02, a1list-voc-enterprise-grow-a1-w03, a1list-voc-enterprise-grow-a1-w04, a1list-voc-enterprise-grow-a1-w05, a1list-voc-enterprise-grow-a1-w06, a1list-voc-visitor-grow-a1-w07); no other row added, removed, reordered or edited (with the 20 dropped the 789 rows digest to 3ed45097). Previous count 789, previous digest 3ed45097.
# Re-cut 2026-11-17 (ruling thread, group D pilot, on the owner's standing word of 2026-11-16): 3 reviewed rows for the Food Autumn 1 lessons are added as new listed pages (a1list-food-build-a1-w01-p1, a1list-food-build-a1-w01-p2, a1list-food-team-build-a1-w01); no other row added, removed, reordered or edited (with the 3 dropped the 809 rows digest to fc31fab2). Previous count 809, previous digest fc31fab2.
# Re-cut 2026-11-17 (ruling thread, group D pilot, on the owner's standing word of 2026-11-16): 15 reviewed rows for the Food Autumn 1 lessons are added as new listed pages (a1list-food-build-a1-w02-p1, a1list-food-build-a1-w02-p2, a1list-food-build-a1-w03-p1, a1list-food-build-a1-w03-p2, a1list-food-build-a1-w04-p1, a1list-food-build-a1-w04-p2, a1list-food-build-a1-w05-p1, a1list-food-build-a1-w05-p2, a1list-food-build-a1-w06-p1, a1list-food-build-a1-w06-p2, a1list-food-team-build-a1-w02, a1list-food-team-build-a1-w03, a1list-food-team-build-a1-w04, a1list-food-team-build-a1-w05, a1list-food-team-build-a1-w06); no other row added, removed, reordered or edited (with the 15 dropped the 812 rows digest to fa4f11a1). Previous count 812, previous digest fa4f11a1.
# Re-cut 2026-11-17 (ruling thread, group D pilot, on the owner's standing word of 2026-11-16): 18 reviewed rows for the Life Skills Autumn 1 lessons are added as new listed pages (a1list-lifeskills-build-a1-w01-p1, a1list-lifeskills-build-a1-w01-p2, a1list-lifeskills-build-a1-w02-p1, a1list-lifeskills-build-a1-w02-p2, a1list-lifeskills-build-a1-w03-p1, a1list-lifeskills-build-a1-w03-p2, a1list-lifeskills-build-a1-w04-p1, a1list-lifeskills-build-a1-w04-p2, a1list-lifeskills-build-a1-w05-p1, a1list-lifeskills-build-a1-w05-p2, a1list-lifeskills-build-a1-w06-p1, a1list-lifeskills-build-a1-w06-p2, a1list-lifeskills-launch-a1-w01, a1list-lifeskills-launch-a1-w02, a1list-lifeskills-launch-a1-w03, a1list-lifeskills-launch-a1-w04, a1list-lifeskills-launch-a1-w05, a1list-lifeskills-launch-a1-w06); no other row added, removed, reordered or edited (with the 18 dropped the 827 rows digest to 01bd0e9c). Previous count 827, previous digest 01bd0e9c.
# Re-cut 2026-11-17 (ruling thread, group D pilot, on the owner's standing word of 2026-11-16): 12 reviewed rows for the Vocational Autumn 1 lessons are added as new listed pages (a1list-voc-personal-grow-a1-w01, a1list-voc-personal-grow-a1-w02, a1list-voc-personal-grow-a1-w03, a1list-voc-personal-grow-a1-w04, a1list-voc-personal-grow-a1-w05, a1list-voc-personal-grow-a1-w06, a1list-voc-personal-launch-a1-w01, a1list-voc-personal-launch-a1-w02, a1list-voc-personal-launch-a1-w03, a1list-voc-personal-launch-a1-w04, a1list-voc-personal-launch-a1-w05, a1list-voc-personal-launch-a1-w06); no other row added, removed, reordered or edited (with the 12 dropped the 845 rows digest to d8b70763). Previous count 845, previous digest d8b70763.
# Re-cut 2026-11-17 (ruling thread, group D pilot, on the owner's standing word of 2026-11-16): 8 reviewed rows for the Vocational hospitality Autumn 2 lessons are added as new listed pages (a2new-voc-hosp-launch-a2-w04-l1, a2new-voc-hosp-launch-a2-w04-l2, a2new-voc-hosp-launch-a2-w05-l1, a2new-voc-hosp-launch-a2-w05-l2, a2new-voc-hosp-launch-a2-w06-l1, a2new-voc-hosp-launch-a2-w06-l2, a2new-voc-hosp-launch-a2-w07-l1, a2new-voc-hosp-launch-a2-w07-l2); no other row added, removed, reordered or edited (with the 8 dropped the 857 rows digest to dd3b3566). Previous count 857, previous digest dd3b3566.
# Re-cut 2026-11-17 (ruling thread, group D pilot, on the owner's standing word of 2026-11-16): 4 reviewed rows for the Life Skills money skills Autumn 2 lessons are added as new listed pages (a2new-lifeskills-money-build-a2-w04, a2new-lifeskills-money-build-a2-w05, a2new-lifeskills-money-build-a2-w06, a2new-lifeskills-money-build-a2-w07); no other row added, removed, reordered or edited (with the 4 dropped the 865 rows digest to bca6a5ac). Previous count 865, previous digest bca6a5ac.
# Re-cut 2026-11-17 (ruling thread, group D pilot, on the owner's standing word of 2026-11-16): 5 reviewed rows for the Life Skills Autumn 1 lessons are added as new listed pages (a1list-lifeskills-home-build-a1-w01, a1list-lifeskills-home-build-a1-w02, a1list-lifeskills-home-build-a1-w03, a1list-lifeskills-home-build-a1-w04, a1list-lifeskills-home-build-a1-w05); no other row added, removed, reordered or edited (with the 5 dropped the 869 rows digest to 1febc1ed). Previous count 869, previous digest 1febc1ed.
# Re-cut 2026-11-17 (ruling thread, "R-RAISE for Autumn 1", on the owner's standing word of 2026-11-16): 7 reviewed rows for the Humanities Autumn 1 pack lessons of weeks 1 to 7 rebuilt on the Week 8 model page are added straight before the Autumn 2 block (a1-humanities-build-w01-the-local-history-timeline, a1-humanities-build-w02-history-detectives, a1-humanities-build-w03-why-people-came, a1-humanities-build-w04-people-who-shaped-our-lives, a1-humanities-build-w05-big-deal-or-small-deal, a1-humanities-build-w06-plan-the-story, a1-humanities-build-w07-tell-the-story); no other row added, removed, reordered or edited (with the 7 dropped the 874 rows digest to 120eb426). Previous count 874, previous digest 120eb426.
CATALOGUE_SHELF_ROWS_SHA256 = "84fc6ef49ceb6e2b516b9d0cee939fbb1a8969251c6e2c01242399bf96f4e016"

# These named review records and review tools can change with their reviewed
# transaction. Tools are not served assets; they are reviewed as executable
# gate logic, rather than recursively hashing themselves. No lesson payload,
# game payload, shared platform asset or arbitrary directory is exempted.
CATALOGUE_RECORD_PATHS = {
    "tools/catalogue/STATIC_CHECK_RESULTS.json",
    "tools/catalogue/DOM_CHECK_RESULTS.json",
    "tools/catalogue/RECOVERY_2026-09-05.md",
    "tools/catalogue/README.md",
    "tools/catalogue/pin_catalogue_contract.py",
    "tools/catalogue/verify_catalogue_contract_controls.py",
    # UX2 A1 (2026-09-08): the record's schema travels with the record. It is
    # data, not a lesson payload; it is enforced by tools/ux2/check_catalogue_schema.py.
    "resources.schema.json",
    # A2-LIST (2026-11-08): a catalogue-side manifest states term and week for a
    # protected pack folder whose own manifest may not change. It is data read by
    # tools/catalogue/build_catalogue.py, not a lesson payload.
    "tools/catalogue/manifest_humanities_build_w9-w14_terms.json",
    "tools/catalogue/manifest_aaa_small_subjects_terms.json",
    # A2-LIST (20 Nov 2026): Autumn 2 term and week of the new Life Skills lesson pages.
    "tools/catalogue/manifest_lifeskills_a2_terms.json",
    # A2-HOSP (20 Nov 2026): Autumn 2 term and week of the new Vocational lesson pages.
    "tools/catalogue/manifest_voc_hosp_a2_terms.json",
    # A1-LIST (17 Nov 2026): Autumn 1 term and week of the rebuilt Life Skills lesson pages.
    "tools/catalogue/manifest_lifeskills_a1_terms.json",
    # A1-LIST (17 Nov 2026): Autumn 1 term and week of the rebuilt Food lesson pages.
    "tools/catalogue/manifest_food_a1_terms.json",
    # A1-LIST (17 Nov 2026): Autumn 1 term and week of the rebuilt Vocational lesson pages.
    "tools/catalogue/manifest_voc_strands_a1_terms.json",
    # A1-LIST (17 Nov 2026): Autumn 1 term and week of the rebuilt Community Projects lesson pages.
    "tools/catalogue/manifest_community_a1_terms.json",
    # A1-LIST (17 Nov 2026): Autumn 1 term and week of the rebuilt DT lesson pages.
    "tools/catalogue/manifest_dt_a1_terms.json",
    # A1-LIST (17 Nov 2026): Autumn 1 term and week of the rebuilt Careers lesson pages.
    "tools/catalogue/manifest_careers_a1_terms.json",
    # A1-LIST (17 Nov 2026): Autumn 1 term and week of the rebuilt Vocational lesson pages.
    "tools/catalogue/manifest_voc_a1_terms.json",
    # A1-LIST (17 Nov 2026): scheme-of-work cells of the Science Autumn 1 Weeks 1-2 lesson pages.
    "tools/catalogue/manifest_science_a1_w1-w2_terms.json",
    # Tutor time Autumn 2 (8 Nov 2026): delivery weeks of the gated session pages.
    "tools/catalogue/manifest_tutor_time_a2_terms.json"
}

# The education publisher is executable release configuration, not a hub asset.
# Permit only this named workflow, and require its complete reviewed bytes on
# every run. A broader permission, trigger, job, floating ref or mismatched
# builder is red.
PUBLICATION_CALLER_PATH = ".github/workflows/education-pages.yml"
# Reviewed Education completion publication caller, Site PR #268, 2026-09-06;
# advanced to Site #299 47811e56, then Site #301 50877370 (Play revision registry: Glitch HUD and
# §3.3 touch-action revisions, transition pairs) by Order HC4.
# Until Order UX2 both callers advanced together and this one digest served
# both repositories' callers. UX2 moved the Lessons caller alone (Lessons #436,
# #438, #442; the order writes nothing to the Apps repository), so this digest is the
# LESSONS caller's, and the Apps caller carries its own reviewed digest below.
# Advanced 2026-09-09 (SX1/SX2): the Lessons caller's publisher pin moves Site
# 92abc460 -> 94ae15f8 so the all-file admission registry admits the Spring/Summer
# Science batch. The Site commit is 92abc460 byte-identical except that registry and
# the retained usage-registry baseline; education-publication.yml is unchanged between
# them, so no builder, Play or usage-discovery code moves with the pin.
# Advanced 2026-09-10 (AMEND-3R-GC1 P6): the publisher pin moves Site 2a154e33 ->
# 2e49afdd. Unlike every advance above it, this one moves BUILDER code and not only
# the admission registry -- .sb3 is added to the publisher extension allowlist and
# to the admission census, without which the 23 Scratch projects in the GROW
# Computing unit never reach the served tree. education-publication.yml is
# unchanged between the two, so the gate itself still does not move.
# GC1 12 September: reviewed 810ae8f8 -> 3c2743fb registration-only carrier.
# SW2-T5R1: consumer-specific registry-only carriers, with unchanged publisher code.
# Advanced 2026-09-15 (CX2 R5) to Site carrier 297ed5dea71461d25365fa8a9ef1139b7d161996, which is
# c06526c5 byte-identical except the admission registry (two regenerated catalogue files admitted
# beside their published rollback digests). Only the caller's two commit references and its
# comment move; this digest is the caller file after that move.
# Advanced 2026-09-15 (CX2 S3) to Site carrier a89e2c601b491be7b0121754a17f56228eafa21a on the same
# carrier branch: 297ed5de plus two registry commits (Lane D BUILD W8B and its lesson-order; the
# relabelled teaching-pack hub). Every entry keeps its published rollback digest beside the
# candidate. Only the caller's references and comment move.
# Advanced 2026-09-15 (CX2 §2 Friction) to Site carrier 8cfd08b3abe08eeb79ff2139bedf07fbf536c520 on the same carrier branch:
# the GROW W3 Friction candidate (this branch, #538) admitted beside its published rollback digests — the lesson, resource pages, GROW pack records, seven Week 3 archives, W3A/W3B natives, the hub index, lesson-order.json and the usage registry (30 pairs, nothing added or removed). Digests from a full three-repository build at this builder, qualified by a control build of main that reproduces all 4044 admitted digests. Publisher code is unchanged.
# Advanced 2026-09-15 (CX2 §2 Friction rows) to Site carrier 17e82d701c25354719114b4fca2fc3207a9da3d8 on the same carrier branch:
# the reviewed Science download rows (science-download-usage-additions.json, pinned by check_education_separation.py) brought to the nine Friction files whose size changed; the first publication of main acae624f stopped there after admission had passed. Registry unchanged from 8cfd08b3; no other publisher code moves.
# Advanced 2026-09-15 (CX2 §3 Diffusion) to Site carrier 7f97cbbfba76a44e86514116eaea67bd46782274 on the same carrier branch:
# the LAUNCH W4L1 Diffusion candidate (this branch, #546) admitted beside the published Friction digests (38 pairs, nothing added or removed) with its thirteen download rows reviewed; one commit on from the Friction rows carrier main pins. Publisher code is unchanged.
# Advanced 2026-09-15 (CX2 §4.8 Sugar R10) to Site carrier d76182f4cbb0071b3652feba265dc66129d393f0 on the same carrier branch:
# the Sugar R10 hygiene candidate (this branch, #547) admitted beside the published Diffusion digests: the BUILD W8A lesson whose feedback card no longer names the evidence product, its re-rendered teacher DOCX and PDF, the BUILD checksum list and lesson-order.json (5 pairs, nothing added or removed). No reviewed download row moves — the two documents keep their KB-rounded sizes, measured at 0 of 320 rows changed. Digests from a full three-repository build qualified by a control build of main a8b3c968 that reproduces every admitted digest. Publisher code is unchanged.
# Advanced 2026-09-15 (CX2 §8.3 Lane D) to Site carrier 429dd4ecf0ef00f8e04d2296473cf99f46243cbd on the same carrier branch:
# the whole return week (this branch, #545, carrying #543 BUILD and #544 GROW) admitted beside the published Sugar digests: BUILD W8B, GROW W8A and W8B, LAUNCH W8L1-W8L3 and lesson-order.json (7 pairs, nothing added or removed). No reviewed download row moves — these six lessons carry no pack downloads, measured at 0 of 320 rows. This carrier also replaces the withdrawn sparse W8B digest with the one a full build actually produces. Digests from a full three-repository build qualified by a control build of main ec7d34ab that reproduces every admitted digest. Publisher code is unchanged.
# Advanced 2026-09-15 (CX2 §8.3 Lane D, corrected) to Site carrier dd9d228aeb183f6efc26f2f7f35982f70b3f91de on the same carrier branch:
# the whole return week (this branch, #545, carrying #543 and #544) admitted beside the published Sugar digests, re-cut after the authored lesson-config block was restored to all six lessons (W8B b67be20d -> 492a4c28). Seven pairs, nothing added or removed; no reviewed download row moves. Digests from a full three-repository build qualified by a control build of main ec7d34ab. Publisher code is unchanged.
# Advanced 2026-09-16 (CX2 §8.3 Lane D, corrected again) to Site carrier 3032ae716518c9e51b3ea00314e288bbb4145d9a on the same carrier branch:
# the whole return week (this branch, #545, carrying #543 and #544) admitted beside the published Sugar digests, re-cut after the guidance button was docked and the stage timer moved off the home link in all six lessons (the full offline-pack check now passes 12/12). Seven pairs, nothing added or removed; no reviewed download row moves. Digests from a full three-repository build qualified by a control build of main ec7d34ab. Publisher code is unchanged.
# Advanced 2026-09-16 (CX2 §5.3 EDU-Q1 companions) to Site carrier 40339776460347d0018569d598c45d0dd1a93497 on the same carrier branch:
# Carrier 40339776 admits the six catalogue/discovery outputs the companion rows move, as [served, candidate] from full builds (served oracle main e1a05dce).
# Advanced 2026-09-16 (CX2 §5.3 EDU-Q1 companions (second mint)) to Site carrier 7491329d8533b7edf6d32cfaa13a065c28af3f41 on the same carrier branch:
# Carrier admits hub.js (pathway directory read case-insensitively) beside the six catalogue/discovery outputs, as [served, candidate] from full builds.
# Advanced 2026-09-16 (CX2 section 7.1 PLAY-Q1 batch 2) to Site carrier 08d74766de02b90e90e6138b7c20e66bb30aada4 on the same carrier branch:
# Carrier admits the two re-stamped education lessons, the lesson-order projection and the resource
# size table, and carries the Play evidence rebound to the batch 2 bytes.
PUBLICATION_CALLER_SHA256 = "4e1678265e6a4a4d7478112778ff8ef552d08003b67ac4f2cc2aa7802111c17f"
# One reviewed caller digest per repository kind. detect_kind() reads the root
# it is standing in, so this entry is only ever compared against the Apps
# repository's own caller: the Lessons gate run and the Apps gate runs are the
# only callers of publication_errors(), and the Site repository invokes this
# verifier in no workflow at all.
# UX2 A5 pinned this to the Apps caller at 924ab986 -- the commit Site
# domain-split-verify.yml checks out, whose caller names Site 23a4f360 -- on the
# premise that a Site catalogue-contract control ran this gate against that
# checkout. No such control exists, and 924ab986 is behind Apps main. The
# reviewed Apps caller is the merged one: Apps #72 advanced it 23a4f360 ->
# 6430f23f (CX3 cycle C) on 2026-09-08, superseding c420519111f6 thirty-six
# minutes after it was written. The mismatch stayed invisible while the Apps
# gate copy predated UX2 A5 and so had no by-kind map to read; putting the two
# copies back in step is what made it fire.
PUBLICATION_CALLER_SHA256_BY_KIND = {
# Advanced 2026-09-16 (D-1): this repository's own publisher pin moved to the Site
# carrier f70f4973, which re-binds the homepage feature card to this repository's main
# and mints the publication admission for the paths whose bytes had moved. The caller
# file therefore changed, and this is its digest re-cut from those bytes. The "lessons"
# entry is now its own literal rather than an alias of PUBLICATION_CALLER_SHA256, which
# stays where UX2 A5 left it: the two kinds pin different files and had no business
# sharing one constant.
# ORDER SX3-PASSES: the publisher pin moves to Site main 0cd8f842, which carries the
# 21 transition pairs for this release's published bytes, the re-frozen retained
# registry baseline, and the builder-pin move that puts domain-split-verify on
# the same Lessons state as this carrier. A CARRIER PIN MOVE under release-red
# precedence. The caller file therefore changed and this is its digest re-cut
# from those bytes -- derived with sha256sum, never transcribed.
# ORDER HUM-T batch 1 (STANDING RULE L33, 2026-09-20): the publisher pin moves to Site main
# cac643be, which carries the eight transition pairs for the six transplanted BUILD decks,
# the lesson order and the size table, and both L31 pin pairs at 3887f7ac / 327da98e. The
# caller file therefore changed and this is its digest re-cut from those bytes -- derived
# with sha256sum, never transcribed.
# ORDER HUM-T batch 1, second window (STANDING RULE L33, 2026-09-20): the publisher pin moves to Site main a461a77a; the caller
# file therefore changed and this is its digest re-cut from those bytes -- derived with
# sha256sum, never transcribed.
# ORDER SCI-COMPLETE PASS A (STANDING RULE L33, 2026-09-20): the publisher pin moves to Site main 3cff4ba7; the caller
# file therefore changed and this is its digest re-cut from those bytes -- derived with
# sha256sum, never transcribed.
# ORDER HUM-T batch 2 (STANDING RULE L33, 2026-09-20): the publisher pin moves to Site main 297e09b4; the caller
# file therefore changed and this is its digest re-cut from those bytes -- derived with
# sha256sum, never transcribed.
# ORDER HUM-T batch 3 (STANDING RULE L33, 2026-09-20): the publisher pin moves to Site main 83ffbe8b; the caller
# file therefore changed and this is its digest re-cut from those bytes -- derived with
# sha256sum, never transcribed.
# ORDER HUM-T batch 4 (STANDING RULE L33, 2026-09-20): the publisher pin moves to Site main aad258a9; the caller
# file therefore changed and this is its digest re-cut from those bytes -- derived with
# sha256sum, never transcribed.
# ORDER HUM-T batch 5 (STANDING RULE L33, 2026-09-20): the publisher pin moves to Site main ec58a420; the caller
# file therefore changed and this is its digest re-cut from those bytes -- derived with
# sha256sum, never transcribed.
# ORDER HUM-T batch 6 (STANDING RULE L33, 2026-09-20): the publisher pin moves to Site main 8e95534e; the caller
# file therefore changed and this is its digest re-cut from those bytes -- derived with
# sha256sum, never transcribed.
# HUM-T batch 6b (STANDING RULE L33, 2026-09-20): the publisher pin moves to Site main f29214ed; the caller
# file therefore changed and this is its digest re-cut from those bytes -- derived with
# sha256sum, never transcribed.
# ORDER SCI-COMPLETE PASS F: the publisher pin moves to Site main 9600846c, the re-cut
# PASS F admission window (Site #426), which admits the rebuilt Science hub and the
# registrations it links. The caller file therefore changed, and this is its digest re-cut
# from those bytes -- computed, never typed.
# Summer 1 responsive re-delivery (STANDING RULE L33, the ruled pending-then-land fold,
# STOP-RESP-2 step 2, 2026-09-22): the publisher pin moves to Site main aeb47509, the squash
# merge of Site #430, which admits this release's 27 published paths as [main-today, pending]
# transition pairs. The caller file therefore changed and this is its digest re-cut from those
# bytes -- derived with sha256 over the edited file, never transcribed.
#
# NOTE ON ORDER, found by the pre-push battery rather than reasoned: this constant lives in the
# gate copy that must stay byte-identical across Lessons and Apps (the G1 control), so an L33
# carrier bump DRAGS THE GATE COPY -- and therefore the Apps companion -- along with it. The new
# digest cannot be computed until the Site SHA exists, which is only after the step-1 window
# merges, so the Apps companion for a carrier-bearing fold cannot be a single PR opened up front:
# it needs a second companion opened after step 1. Recorded so the next fold plans for it.
# RE-CUT 2026-09-22 (STOP-RESP-4, route A): the carrier is re-bumped to Site main 0f931086,
# the squash merge of Site #431, so education-pages.yml changed again and so does its digest.
# This is the second cut in one fold and it is the cost the standing rule exists to avoid:
# bump the carrier ONCE, LAST, at a SHA that already admits every mover.
# Re-cut 2026-09-22 (the Science hub's generation order, ruling on the S02 STOP): the carrier
# moves to Site main bb283643, the squash merge of Site #433, bumped once and last. Digest
# derived with sha256 over the edited file, never transcribed.
# Re-cut 2026-09-22 (the pure carrier closing the hub fold): the carrier moves to Site main
# dd9831f3, the squash merge of Site #434 (the EQUAL window). Digest derived with sha256 over the
# edited file, never transcribed.
# Re-cut 2026-09-23 (PASS C Autumn 2 batch 1, rulings S1 and S3): the carrier moves to Site main
# c85c12c3, the squash merge of Site #436 (the window's second cut, after the adversarial review;
# #435 admitted the first), bumped once and last. Digest derived with sha256 over the edited file,
# never transcribed.
# Re-cut 2026-09-23 (the Science hub follow-on, route C): the carrier moves to Site main 0fa71565,
# the squash merge of Site #437 (the EQUAL window that also admits the hub's 3 pairs), bumped once
# and last. Digest derived with sha256 over the edited file, never transcribed.
# Re-cut 2026-09-23 (the pure carrier closing PASS C Autumn 2 batch 1's fold): the carrier moves to
# Site main 5251edc8, the squash merge of Site #438 (the EQUAL window). Digest derived with sha256
# over the edited file, never transcribed.
# Re-cut 2026-09-23 (HUB1 v2, Autumn 2 hub badges): the carrier moves to Site main 7d310e1e,
# the squash merge of Site #440 (the window admitting HUB1's 6 pairs), bumped once and last.
# Digest derived with sha256 over the edited file, never transcribed.
# Re-cut 2026-09-23 (the pure carrier closing HUB1 v2's fold): the carrier moves to Site main
# 9fd80be8, the squash merge of Site #442 (the EQUAL window). Digest derived with sha256 over the
# edited file, never transcribed.
# Re-cut 2026-09-25 (Q12, the Science hub stylesheet): the carrier moves to Site main 3e5e489d,
# the squash merge of Site #444 (the window admitting Q12's 2 pairs), bumped once and last.
# Digest derived with sha256 over the edited file, never transcribed.
# Re-cut 2026-09-25 (the pure carrier closing Q12's fold): the carrier moves to Site main
# be9441d7, the squash merge of Site #445 (the EQUAL window). Digest derived with sha256 over the
# edited file, never transcribed.
# Re-cut 2026-09-25 (LAND-A2 Science): the carrier moves to Site main 214749c0, the squash merge of
# Site #448 (window W1: the 21 lessons' rows and the fence's transition pair), bumped once and last.
# Digest derived with sha256 over the edited file, never transcribed.
# Re-cut 2026-09-25 (LAND-A2 Science, the pure carrier): the carrier moves to Site main 079fba99, the squash
# merge of Site #449 (window W2: the refresh, the fence collapsed to one digest, the EQUAL pins). Digest derived
# with sha256 over the edited file, never transcribed.
# Re-cut 2026-09-26 (DLG-1, LAND-A2 R8): the carrier moves to Site main de2ed592, the squash merge of
# Site #450 (window W1: the 194 transition pairs), bumped once and last. Digest derived with sha256 over the
# edited file, never transcribed.
# Re-cut 2026-09-26 (DLG-1, the pure carrier): the carrier moves to Site main 117d4cff, the squash merge of
# Site #451 (window W2: the five EQUAL pins onto Lessons #679 / Apps #189). Digest derived with sha256 over the
# edited file, never transcribed.
# Re-cut 2026-10-04 (Science Week 8, ruling eo): the carrier moves to Site main a71ee9d2, the squash merge of Site #453
# (window W1: the 47 ARRIVING rows and 11 transition pairs), bumped once and last. Digest derived with sha256
# over the edited file, never transcribed.
# Re-cut 2026-10-04 (Science Week 8, the pure carrier): the carrier moves to Site main 73712445, the squash merge of
# Site #454 (window W2: the refresh, the fence collapse and the five EQUAL pins onto Lessons #683 / Apps #191).
# Digest derived with sha256 over the edited file, never transcribed.
# Re-cut 2026-10-05 (RE Week 8, rulings fm-6, fp and fq): the carrier moves to Site main f1d0680c, the squash merge of Site #455
# (window W1: the 30 ARRIVING rows and 9 transition pairs), bumped once and last. Digest derived with sha256
# over the edited file, never transcribed.
# Re-cut 2026-10-05 (RE Week 8, the pure carrier): the carrier moves to Site main ebbc826c, the squash merge of
# Site #456 (window W2: the five EQUAL pins onto Lessons #685 / Apps #193). Digest derived with sha256 over the
# edited file, never transcribed.
# Re-cut 2026-10-06 (the names fix, rulings fv-1 and fv-2): the carrier moves to Site main 2dcb869e, the squash merge of Site #457
# (window W1: the 10 transition pairs), bumped once and last. Digest derived with sha256
# over the edited file, never transcribed.
# Re-cut 2026-10-08 (the names fix, the pure carrier): the carrier moves to Site main d250bfea, the squash merge of
# Site #459 (window W2: the five EQUAL pins onto Lessons #688 / Apps #195). Digest derived with sha256 over the
# edited file, never transcribed.
# Re-cut 2026-10-09 (names-fix PR 9, the pure carrier): the carrier moves to Site main 47276941, the squash merge of
# Site #462 (window W2: the five EQUAL pins onto Lessons #690 / Apps #198). Digest derived with sha256 over the
# edited file, never transcribed.
# Re-cut 2026-10-09 (the subject-hub noindex fix (jw-1), ruling ni): the carrier moves to Site main df664434, the squash merge of Site #465
# (window W1: the 0 ARRIVING rows and 1 transition pairs), bumped once and last. Digest derived with sha256
# over the edited file, never transcribed.
# Re-cut 2026-10-11 (os-4 patch set A25, ruling os-4): the carrier moves to Site main c1be14aa, the squash merge of Site #468
# (window W1: the 0 ARRIVING rows and 83 transition pairs), bumped once and last. Digest derived with sha256
# over the edited file, never transcribed.
# Re-cut 2026-10-12 (os-4 patch set A25, ruling os-4): the carrier moves to Site main 27f47031, the squash merge of Site #469
# (window W1: the 0 ARRIVING rows and 86 transition pairs), bumped once and last. Digest derived with sha256
# over the edited file, never transcribed.
# Re-cut 2026-10-13 (io-3 Autumn 2 Week 1, ruling rd): the carrier moves to Site main 9402e0a8, the squash merge of Site #471
# (window W1: the 110 ARRIVING rows and 1 transition pairs), bumped once and last. Digest derived with sha256
# over the edited file, never transcribed.
# Re-cut 2026-10-13 (io-3 Autumn 2 Week 1, ruling rf-4): the carrier moves to Site main 35251ca7, the squash merge of Site #474
# (the io-3 collapse window: no new rows), bumped once and last. Digest derived with sha256 over the edited file, never transcribed.
# Re-cut 2026-10-15 (Humanities Spring 1 window W1, ruling sd): the carrier moves to Site main a82d4d5b, the squash merge of Site #475
# (window W1: 26 transition pairs, 0 ARRIVING rows), bumped once. Digest derived with sha256
# over the edited file, never transcribed.
# Re-cut 2026-10-17 (RE Spring 1, rulings sr and ss): the carrier moves to Site main e076e4bd, the squash merge of Site #476
# (window W1: the 272 ARRIVING rows and 4 transition pairs), bumped once and last. Digest derived with sha256
# over the edited file, never transcribed.
# Re-cut 2026-10-18 (Week 8 Science, ruling sy): the carrier moves to Site main 6049e6f0, the squash merge of Site #477
# (window W1: the 51 ARRIVING rows and 50 transition pairs), bumped once and last. Digest derived with sha256
# over the edited file, never transcribed.
# Re-cut 2026-10-21 (the tm drawer and outcome changes, ruling tm): the carrier moves to Site main cfc92e84, the squash merge of Site #478
# (window W1: 16 moved rows, 0 arriving), bumped once and last. Digest derived with sha256
# over the edited file, never transcribed.
# Re-cut 2026-10-22 (TQ Week 8 pack reachability, ruling tq-1): the carrier moves to Site main 6ad7a729, the squash merge of Site #480
# (window W1: 14 moved rows, 0 arriving; the usage fence for tq's flight), bumped once and last. Digest derived with sha256
# over the edited file, never transcribed.
# Re-cut 2026-10-23 (uf, the two Assembly pages and decks, rulings uf, uh add.1, uf add.3): the carrier moves to Site main c6687cf6, the squash merge of Site #484
# (window W1: 4 ARRIVING rows, 9 pairs; the usage fence for uf's flight), bumped once and last. Digest derived with sha256
# over the edited file, never transcribed.
# Re-cut 2026-11-01 (Merge Letters A1-A6, LD28 standing step): the carrier moves to Site main e25aa76a, the squash merge of Site #533.
# Re-cut 2026-11-03 (Ruling M-AD): the carrier moves to Site main ca4b63ce, the squash merge of the admission PR #588 (Lessons f154ac7a).
# Re-cut 2026-11-04 (Ruling M-AE): the carrier moves to Site main 6aab2483, the squash merge of the admission PR #592 (Lessons fac84ac8).
# Re-cut 2026-11-04 (Ruling M-AE add.1): the carrier moves to Site main ede20ceb, the squash merge of the admission PR #593 (Lessons d406243e).
# Re-cut 2026-11-06 (owner pin edit 15b93935 on main, owner approved the re-cut): the carrier moves to Site main 6c62e842, the squash merge of Site #600.
# Re-cut 2026-11-06 (owner pin edit b4e6522c on main, owner approved the re-cut): the carrier moves to Site main fc91ab2a, the squash merge of Site #604.
# Re-cut 2026-11-06 (owner pin edit de25c187 on main, owner approved the merge): the carrier moves to Site main fb287c0c, the merge of Site #605 (the Humanities and RE Autumn 2 admission).
# Re-cut 2026-11-06 (owner pin edit d7c3a5de on main, owner approved the merge): the carrier moves to Site main e90a1c20, the merge of Site #606 (the site pages, sitemap and kitchen working-notes admission).
# Re-cut 2026-11-07 (owner pin edit on main, owner approved the merge): the carrier moves to Site main fba8a87f, the merge of Site #610 (the reviewed-title Humanities and RE pack pages admission).
# Re-cut 2026-11-07 (owner pin edit on main): the carrier moves to Site main 027fe921, the merge of Site #612 (the 41 pack manifests Lessons #816 publishes).
# Re-cut 2026-11-07 (owner pin edit on the pathway-labels branch): the carrier moves to Site main 3a89a748, the merge of Site #613 (the pathway-labels phase 1 admission rows).
# Re-cut 2026-11-07 (owner pin edit on the subject-page pathway-labels branch): the carrier moves to Site main 8ee4d3e6, the merge of Site #614 (admission rows for the four relabelled catalogue files).
# Re-cut 2026-11-07 (owner pin edit on the Autumn 2 lesson-list branch): the carrier moves to Site main 3cd0d4f2, the merge of Site #615 (admission of the files Lessons #821 changes). Re-cut from the caller bytes.
# Re-cut 2026-11-08 (owner pin edit on the Autumn 1 AAA lesson branch): the carrier moves to Site main 1b215d2d, the merge of Site #616 (admission of the files Lessons #822 adds and changes). Re-cut from the caller bytes.
# Re-cut 2026-11-08 (owner pin edit cc40d39c on the Science Autumn 1 list-fix branch): the carrier moves to Site main 0ac6944b, the merge of Site #617 (admission of the list fix: subject.html, terms-and-styles.json, the 15 unlisted SUMMIT pages).
# Re-cut 2026-11-08 (owner pin edit b91dcad6 on the Week 2 QR-page branch): the carrier moves to Site main 5d40754c, the merge of Site #619 (admission of the Week 2 QR-page edits); the caller digest is re-cut from those bytes.
# Re-cut 2026-11-08 (owner pin edit on this branch): the carrier moves to Site main 85b7bb5c, the merge of Site #621 (registry baseline for the Autumn 2 landing and the scheme-of-work label admission, after Site #620 admitted the Autumn 2 pages); the caller digest is re-cut from the owner's committed bytes (both pin lines moved, one trailing blank line).
# Pre-cut 2026-11-08 (owner pin edit on this branch): the carrier moves to Site 4288540e, the head of Site #622 (the publisher build job timeout raised from 15 to 30 minutes, the only change on top of Site main 85b7bb5c); the Autumn 2 publication run was cancelled twice by the 15-minute limit while its admission proof was passing. Pre-cut for both pin lines moved and nothing else changed; re-cut from the owner's committed bytes if they differ.
# Pre-cut 2026-11-09 (owner pin edit on this branch): the carrier moves to Site main 54c5c443, the merge of Site #623 (admission of the Tutor Time Autumn 2 landing, the pathway relabel and the plain catalogue labels, with the registry fence re-frozen) on top of Site #622 (the 30-minute publisher build job). The digest is cut from the caller with its two 4288540e lines (uses@ and builder_ref) replaced by 54c5c443 and nothing else changed.
# Pre-cut 2026-11-09 (owner pin edit on this branch): the carrier moves to Site main 33b5bf93, the merge of Site #624 (admission of the class tools: the catch-up tracker with name-and-adaptation labels, the tools tile and the new missed-last-week page) on top of Site #607 (the play renames) and Site #626 (the live checker reads the renamed routes). The digest is cut from the caller with its two 54c5c443 lines (uses@ and builder_ref) replaced by 33b5bf93 and nothing else changed.
# Re-cut 2026-11-09 (pin edit on this branch, made by the ruling side at the owner's word): the carrier moves to Site main 332c7c19, the merge of Site #627 (the education Pages deploy step waits 30 minutes instead of the default 10, after three green builds timed out at the upload) on top of Site #625. The digest is cut from the caller with its two 33b5bf93 lines (uses@ and builder_ref) replaced by 332c7c19 and nothing else changed.
# Re-cut 2026-11-10 (pin edit on this branch, made by the ruling side at the owner's word): the carrier moves to Site main 511cdc84, the merge of Site #628 (admission of the staff pages from Lessons #839: the grouped tools page, the tracker buttons, quick capture and lesson extras).
# Re-cut 2026-11-10 (pin edit on this branch, made by the ruling side at the owner's word): the carrier moves to Site main 5c7fa466, the merge of Site #629 (admission of the round-two staff pages from Lessons #841: tracker, tools page, class names and missed-last-week take new built digests; retrieval builder and coverage map arrive).
# Re-cut 2026-11-10 (pin edit on this branch, made by the ruling side at the owner's word): the carrier moves to Site main 9338868c, the merge of Site #630 (admission of quick capture v2 and the class names note carried by this same change).
# Re-cut 2026-11-10 (pin edit on this branch, made by the ruling side at the owner's word): the carrier moves to Site main 3ee9d28f, the merge of Site #631 (admission of the ten corrected class tools pages); no other line of the caller changes.
# Re-cut 2026-11-10 (pin edit on this branch, made by the ruling side at the owner's word): the carrier moves to Site main 1eaaf820, the merge of Site #632 (admission of the four class tools pages with minor corrections); no other line of the caller changes.
# Re-cut 2026-11-10 (pin edit on this branch, made by the ruling side at the owner's word): the carrier moves to Site main c149d318, the merge of Site #633 (admission of the six round three class tools pages); no other line of the caller changes.
# Re-cut 2026-11-11 (pin edit on this branch, made by the ruling side at the owner's word): the carrier moves to Site main b0549e44, which holds the merges of Site #634 (admission of the sitemap that follows links) and Site #589 (the audience pages rebuilt as static pages); no other line of the caller changes.
# Re-cut 2026-11-11 (pin edit on this branch, made by the ruling side at the owner's word): the carrier moves to Site main 07c96fdf, the merge of Site #635 (admission of the unlisted reading story page); no other line of the caller file changes.
# Re-cut 2026-11-11 (second pin edit of the day, made by the ruling side at the owner's word): the carrier moves to Site main 1a161f22, the merge of Site #637 (the five audience pages' main class renamed so content blockers stop hiding it); no other line of the caller file changes.
# Re-cut 2026-11-12 (pin edit on this branch, made by the ruling side at the owner's word): the carrier moves to Site main 60647ba7, the merge of Site #636 (admission of the unlisted awards tracker page and the My tools page that links to it).
# Re-cut 2026-11-12 (second pin edit of the day, made by the ruling side at the owner's word): the carrier moves to Site main b48f94a2, the merge of Site #638 (admission of the unlisted pupil CV builder page); no other line of the caller file changes.
# Re-cut 2026-11-13 (pin edit on this branch, made by the ruling side at the owner's word): the carrier moves to Site main 80069b0f, the merge of Site #639 (admission of the class tools tabs and books update with a home-screen manifest and three icons); no other line of the caller file changes.
# Re-cut 2026-11-13 (second pin edit of the day, made by the ruling side at the owner's word): the carrier moves to Site main db52baa4, the merge of Site #641 (admission of the class tools prompt studio on three unlisted staff pages), carrying Site #640; no other line of the caller file changes.
# Re-cut 2026-11-14 (pin edit on this branch, made at the owner's word): the carrier moves to Site main 2f12d3cf, the merge of Site #642 (security hardening and transition admission pairs); no other line of the caller file changes.
    "lessons": "66962b7a6aa8b126f9504db5d7b6836260339b278da8ca870525cc41cf8a1cfb",
# Advanced 2026-09-16 (served-defect amendment D-2): the Apps repository moved its own
# publisher pin to the Site carrier that carries EDU-D3, so its caller file changed. This is
# that file's digest on Apps main, re-cut from its bytes.
# Re-cut 2026-10-08 (the names fix, the pure carrier; fv-4): the Apps repository moves its own publisher pin to Site main d250bfea,
# the squash merge of Site #459, so its caller file changed. Digest derived with sha256 over the edited file, never transcribed.
# Re-cut 2026-10-22 (ruling ty, ty-2, option A): the Apps repository moves its own publisher pin d250bfea -> cfc92e84,
# the squash merge of Site #478 and the builder Lessons already publishes with, so its caller file changed. Digest
# derived with sha256 over the edited file, never transcribed.
# Re-cut 2026-11-01 (Merge Letters A1-A6, LD28 standing step): the Apps repository moves its own publisher pin cfc92e84 -> e25aa76a,
# the squash merge of Site #533. Digest derived with sha256 over the edited file, never transcribed.
# Re-cut 2026-11-14: the Apps repository moves its own publisher pin e25aa76a -> 2f12d3cf, the merge of Site #642. Digest derived with sha256 over the edited file, never transcribed.
    "apps": "a45cb563082a264192de486c9f0fdd82f8d15776a2537e5eb816b5c4aff02ba5"
}
PUBLICATION_GATE_WORKFLOW_PATH = ".github/workflows/mbm-cross-estate-unification.yml"


# HC3, 2026-09-06: exact reviewed CI-only LundyLoop proof transaction.
# Full hashes remain checked on every Apps run, including files not in the diff.
# No standalone payload or arbitrary CI path is granted. Both gate copies match.
LUNDYLOOP_CI_PINS = {
    # SW2-T5R1: the shared browser proof is also required at reviewed bytes.
    # Re-cut 2026-09-19 (SX3 PASS 6, STOP-P1 control): the PUBLISHED table on its line 24
    # is now DERIVED from the Site admission registry by tools/sw2/pin_published_digests.py
    # (lessons "" 5c4e3ced, subject.html 93a071a8, apps "" f15bc17d), so the reviewed bytes
    # moved; digest taken from the edited file, never typed.
    # Re-cut 2026-10-22 (ruling ty, ty-2, option A): PUBLISHED re-derived from the Site cfc92e84 registry, the one
    # builder both estates now publish with (lessons "" d74addfa, subject.html b2a6f3cb, apps "" 53d82c52); digest
    # taken from the edited file, never typed.
    "tools/sw2/check_tokens_inert.cjs": "4e52b917e475ff4de2bca91ace010e437f3d1738c86610367dfb4867bbfa90af",
    ".github/workflows/verify-lundyloop-professional-os.yml": "db2f0404944884869d84349a68b80858f81af8dbfb7eb64ddec71151f7928256",
    "tools/lundyloop/verify_live_bytes.py": "a27f791633260e7e2d8ba7ca2abe5a35db105b9ccbf96d26205628dcc1e636ad",
    "tools/lundyloop/test_live_bytes.py": "972ca2ae06da44722bfd011fda03a361c6011c699f95bb6ce78bca95b71f2e77"
}

ALLOWED_DIFF = {
    PUBLICATION_CALLER_PATH,
    "index.html",
    "apps.json",
    # Guarded by digest, not prohibition — the resources.json half of the same
    # ruling that pinned apps.json. The pin check above is what makes an edit
    # here deliberate-or-red; this entry only stops the boundary check from
    # forbidding the repository's ordinary business outright.
    "resources.json",
    "assets/mbm-platform.css",
    "assets/mbm-platform.js",
    "assets/mbm-theme.js",
    "assets/mbm-hub.css",
    "tools/verify_cross_estate_unification.py",
    "tools/verify_cross_estate_browser.mjs",
    # PIN1 Apps, 2026-09-12: exact internal trigger-derivation machinery.
    # Both workflows check its output; no payload or directory is exempted.
    "tools/pin1/derive_triggers.py",
    "tools/pin1/test_derive_triggers.py",
    # Git metadata, not a served file. It declares which payload docs carry
    # Markdown hard line breaks so the static-contract whitespace check stops
    # reading them as stray spaces. The first payload to need that ADDED the
    # file, which --diff-filter=MRD ignores; the second MODIFIES it, and a
    # boundary that reds on it would forbid the ordinary business of installing
    # a second bytes-unaltered payload. It cannot change a studio's bytes.
    ".gitattributes",
    ".github/workflows/mbm-cross-estate-unification.yml",
    "docs/MBM_CROSS_ESTATE_UNIFICATION.md",
    # renamed to pin_manifests.py under Ruling 3; the old entry stays so the
    # rename's deletion remains legal in any historical diff span.
    "tools/pin_apps_manifest.py",
    # RULING um, um add.1 (24 Oct 2026, reading (ii)): the 42 format collections a unit zip fully contains,
    # removed from the publication. Their deletions are admitted by exact path; nothing else, no folder, no pattern.
    "BUILD_ASDAN/FoodWise/Teaching_Packs/BUILD/downloads/BUILD_FoodWise_Autumn1_W1-W6_DOCX_Collection.zip",
    "BUILD_ASDAN/FoodWise/Teaching_Packs/BUILD/downloads/BUILD_FoodWise_Autumn1_W1-W6_PDF_Collection.zip",
    "BUILD_ASDAN/FoodWise/Teaching_Packs/BUILD/downloads/BUILD_FoodWise_Autumn1_W1-W6_PPTX_Collection.zip",
    "Careers/Teaching_Packs/BUILD/downloads/BUILD_Careers_Autumn1_W1-W7_DOCX_Collection.zip",
    "Careers/Teaching_Packs/BUILD/downloads/BUILD_Careers_Autumn1_W1-W7_PDF_Collection.zip",
    "Careers/Teaching_Packs/BUILD/downloads/BUILD_Careers_Autumn1_W1-W7_PPTX_Collection.zip",
    "Careers/Teaching_Packs/GROW/downloads/GROW_Careers_Autumn1_W1-W7_DOCX_Collection.zip",
    "Careers/Teaching_Packs/GROW/downloads/GROW_Careers_Autumn1_W1-W7_PDF_Collection.zip",
    "Careers/Teaching_Packs/GROW/downloads/GROW_Careers_Autumn1_W1-W7_PPTX_Collection.zip",
    "DT_Textiles/Teaching_Packs/BUILD/downloads/BUILD_Textiles_Autumn1_W5-W7_DOCX_Collection.zip",
    "DT_Textiles/Teaching_Packs/BUILD/downloads/BUILD_Textiles_Autumn1_W5-W7_PDF_Collection.zip",
    "DT_Textiles/Teaching_Packs/BUILD/downloads/BUILD_Textiles_Autumn1_W5-W7_PPTX_Collection.zip",
    "DT_Textiles/Teaching_Packs/GROW/downloads/GROW_Textiles_Autumn1_W5-W7_DOCX_Collection.zip",
    "DT_Textiles/Teaching_Packs/GROW/downloads/GROW_Textiles_Autumn1_W5-W7_PDF_Collection.zip",
    "DT_Textiles/Teaching_Packs/GROW/downloads/GROW_Textiles_Autumn1_W5-W7_PPTX_Collection.zip",
    "GROW_FoodWise/Teaching_Packs/GROW/downloads/GROW_FoodWise_Autumn1_W1-W4_DOCX_Collection.zip",
    "GROW_FoodWise/Teaching_Packs/GROW/downloads/GROW_FoodWise_Autumn1_W1-W4_PDF_Collection.zip",
    "GROW_FoodWise/Teaching_Packs/GROW/downloads/GROW_FoodWise_Autumn1_W1-W4_PPTX_Collection.zip",
    "Humanities/Teaching_Packs/BUILD/downloads/BUILD_Humanities_Autumn1_W3-W7_DOCX_Collection.zip",
    "Humanities/Teaching_Packs/BUILD/downloads/BUILD_Humanities_Autumn1_W3-W7_PDF_Collection.zip",
    "Humanities/Teaching_Packs/BUILD/downloads/BUILD_Humanities_Autumn1_W3-W7_PPTX_Collection.zip",
    "Humanities/Teaching_Packs/GROW/downloads/GROW_Humanities_Autumn1_W3-W7_DOCX_Collection.zip",
    "Humanities/Teaching_Packs/GROW/downloads/GROW_Humanities_Autumn1_W3-W7_PDF_Collection.zip",
    "Humanities/Teaching_Packs/GROW/downloads/GROW_Humanities_Autumn1_W3-W7_PPTX_Collection.zip",
    "Humanities/Teaching_Packs/LAUNCH/downloads/LAUNCH_Humanities_Autumn1_W3-W7_DOCX_Collection.zip",
    "Humanities/Teaching_Packs/LAUNCH/downloads/LAUNCH_Humanities_Autumn1_W3-W7_PDF_Collection.zip",
    "Humanities/Teaching_Packs/LAUNCH/downloads/LAUNCH_Humanities_Autumn1_W3-W7_PPTX_Collection.zip",
    "ICT/Teaching_Packs/GROW/downloads/GROW_ICT_Autumn1_W1-W7_DOCX_Collection.zip",
    "ICT/Teaching_Packs/GROW/downloads/GROW_ICT_Autumn1_W1-W7_PDF_Collection.zip",
    "ICT/Teaching_Packs/GROW/downloads/GROW_ICT_Autumn1_W1-W7_PPTX_Collection.zip",
    "ICT/Teaching_Packs/GROW_Computing/downloads/GROW_Computing_W1-W8_DOCX_Collection.zip",
    "ICT/Teaching_Packs/GROW_Computing/downloads/GROW_Computing_W1-W8_PDF_Collection.zip",
    "ICT/Teaching_Packs/GROW_Computing/downloads/GROW_Computing_W1-W8_PPTX_Collection.zip",
    "PSHE/Teaching_Packs/GROW/downloads/GROW_PSHE_All_About_Me_W1-W7_DOCX_Collection.zip",
    "PSHE/Teaching_Packs/GROW/downloads/GROW_PSHE_All_About_Me_W1-W7_PDF_Collection.zip",
    "PSHE/Teaching_Packs/GROW/downloads/GROW_PSHE_All_About_Me_W1-W7_PPTX_Collection.zip",
    "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W3-W7_DOCX_Collection.zip",
    "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W3-W7_PDF_Collection.zip",
    "Science/Teaching_Packs/BUILD/downloads/BUILD_Science_Autumn1_W3-W7_PPTX_Collection.zip",
    "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W3-W7_DOCX_Collection.zip",
    "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W3-W7_PDF_Collection.zip",
    "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W3-W7_PPTX_Collection.zip",
    "tools/pin_manifests.py",
    # The pass ledger. It exists to change on every pass — a boundary that reds
    # on the ledger guarantees false failures on exactly the well-behaved passes
    # that record their work. Ruled onto the list 2026-08-12 (Ruling 6). The
    # entry is harmless in the Apps copy, where no such file exists.
    "_teachgreen/DECISIONS.md",
    # ORDER AAV-NIGHT, 2026-09-05. The same shape as Ruling 6 above, recurring
    # because the campaign ledger was renamed and the boundary still names the
    # old one. A night order requires a ledger write on EVERY stage, so any pass
    # that touches the shared surface and records its work reds here on the
    # record rather than on the work — which is the failure Ruling 6 identified
    # and fixed for _teachgreen/DECISIONS.md.
    #
    # Every entry below is a file that cannot change a studio's served bytes:
    # two Markdown records, two gate tools that run in CI and ship nothing, the
    # CI job definition itself, and the §6c hub control. None is a served asset,
    # none is in CANONICAL_HASHES, and none can alter the standalone/offline
    # payload this boundary exists to protect.
    "_sownb/vb/EASTER_LEDGER.md",
    "_sownb/vb/EASTER_HUMAN.md",
    "_sownb/vb/tools/g26_reading_band.py",
    "_sownb/vb/tools/g28_cell_existence.py",
    "_sownb/vb/tools/mechanism_battery.py",
    ".github/workflows/fieldops-p2-and-sweep.yml",
    "tools/verify_hub_catalogue.py",
    # ORDER UX2, 2026-09-08 (Parts A and D). The same shape again: the order's
    # ledger (written on every part), the README (documents the size table), the
    # re-pointed chip gate, the UX2 gates workflow and its tools (run in CI, ship
    # nothing), and three DERIVED data files the hub reads at runtime. The data
    # files are regenerated by tools/ux2 and checked against their derivation by
    # .github/workflows/ux2-gates.yml on every change; a lesson edit regenerates
    # the size table, so a boundary that reds on it would red every ordinary
    # lesson pull request. None of these is a studio and none can alter one.
    "UX2_LEDGER.md",
    "README.md",
    # ORDER CX2, 2026-09-15. The same shape as the UX2 ledger: the order, its
    # working checkpoint (appended after every material result), the lesson
    # standard it cites and the recorded PLAY amendment. Documentation only;
    # none of these is a studio, none is served and none can alter one.
    "docs/orders/CX2_FINISH_2026-09-15.md",
    "docs/orders/CX2_CHECKPOINT.md",
    "docs/orders/LESSON_STANDARD_2026-27.md",
    "docs/orders/PLAY_BRAND_AMENDMENT_2026-09-15.md",
    # ORDER CX2, 2026-09-15. The source-admission tools. Each one stages one
    # reviewed replacement transaction: it declares the transaction in the GLV3
    # boundary, extends the reviewed-path list, refreshes the derived catalogue
    # records and re-cuts the pins. They run locally and in review, ship nothing
    # and are outside the publisher's public_file() admission, so none is served
    # and none can alter a studio.
    #
    # They are listed because of an asymmetry in this very check: the changed set
    # counts MODIFICATIONS, not additions, so each tool passed silently while it
    # was new and reds the first time it is touched after its branch merges. That
    # bit the CX2 checkpoint above and then tools/rw1/admit_w8.py, whose review
    # base must move to the current main on every re-admission. Listing the class
    # rather than the instance that happened to fail.
    "tools/grow_resources/admit_w3_friction.py",
    "tools/launch_resources/admit_w4l1.py",
    "tools/launch_resources/refresh_w4l1_pack_records.py",
    "tools/science_teaching_packs/cx2_sugar_r10.py",
    "tools/rw1/admit_w8.py",
    "tools/rw1/cx2_lane_d.py",
    "tools/verify_lessons_chips.mjs",
    ".github/workflows/ux2-gates.yml",
    # tp add.2: the UX2 census reporter and its controls follow ux2-gates.yml's proof
    # outputs; a proof added there must be added to the census in the same change.
    "tools/ux2/drift_census.py",
    "tools/ux2/test_drift_census.py",
    "tools/ux2/hub_gates.mjs",
    "tools/ux2/unit_tags.py",
    # UX2 D3 added the companion-pack deriver and its placement manifest but did
    # not list them here, though every peer is listed (build_spine, unit_tags,
    # resource_sizes, calendar-spine.json, resource-sizes.json ...). The gap was
    # invisible because it only bites a PR that changes one of them AND this
    # file, which only a contract re-pin forces. pin_catalogue_contract.py --
    # already allowed -- imports the deriver and reads the manifest to rebuild
    # the pack tail, so both are catalogue-record machinery, not lesson payload.
    "tools/ux2/companion_catalogue.py",
    "data/companion-packs.json",
    "tools/ux2/check_catalogue_schema.py",
    "tools/ux2/prove_catalogue_gate.py",
    "tools/ux2/build_spine.py",
    "tools/ux2/resource_sizes.py",
    "tools/ux2/fixtures/hub-hrefs-before-ux2.txt",
    "tools/ux2/fixtures/appendix-a-lessons.json",
    "tools/ux2/fixtures/retired-hrefs.json",
    "data/calendar-spine.json",
    "data/resource-sizes.json",
    "data/planning-keys.json",
    # ORDER UX2 Part D2 (2026-09-08): each subject's checksum manifest is
    # regenerated in the content PR that places companion packs (the order
    # requires it). A checksum list is a record of bytes, not a studio; the
    # gate that proves the packs is tools/ux2/check_companion_packs.py.
    "Humanities/Teaching_Packs/SHA256SUMS.txt",
    "Science/Teaching_Packs/BUILD/SHA256SUMS.txt",
    "Science/Teaching_Packs/GROW/SHA256SUMS.txt",
    "Science/Teaching_Packs/LAUNCH/SHA256SUMS.txt"
}

# rm-2 (13 Oct 2026; a red-first plan, local build): the ri-5 Group 1 scheme-source edits. These are
# workbooks and their text dumps, not served files. Each path is admitted through the boundary only while its
# bytes equal the sum below: no folder, no pattern, nothing else widened.
SCHEME_SOURCE_EXACT_SHA256 = {
    "_passpq/DECISIONS_YEAR2.md": "045146ae58357f4f92996be5d2f4a3c6e5293cffd19e1bd4d37e9064ea213461",   # rp-2 (a): Group 2 record line, not served
    "_sownb/VB_STATE.json": "fd21c2f5a6affaf7b5f495af3b2e8831897493e361ed7de50ae57e5bb85eb01d",   # rp-2 (a): Group 2 record line, not served
    "_sownb/vb/WRONG_BEFORE_RIGHT.md": "37adc9cf88a7f9832e8844e1f8681e9bfb76fb8866d6f53959a05add42b521bb",   # rp-2 (a): Group 2 record line, not served
    "Build/_Archive_VersionA_LivingIndependently/BUILD_SOW_2026-27_vA_with_LivingIndependently.xlsx": "b5cee8c3413e0487c630331057deb1b16c03805084e113e96094a3d2cadc397f",
    "_authoring/science_2026-27/_toolchain/scheme_references/BUILD_SOW.xlsx": "b5abd199abfa8c3de4608533fcef9e917a61b148419a102dfff6708302139cd0",
    "_authoring/science_2026-27/_toolchain/scheme_references/GROW_SOW.xlsx": "41ff0a4a4211da89466f5634f58a5074b6f4be6c7036118aab1e0e9d3145d7b3",
    "_authoring/science_2026-27/_toolchain/scheme_references/LAUNCH_SOW.xlsx": "b8063b7d6b3989f71375b5f2c3a62b9ebcd3be1bb1933706a009473c7b19ee02",
    "_passla/inputs/LAUNCH KS4 - 2026-27.xlsx": "92ceefa450b770af738a1a65797047555c796e890c19cb54286662968fde90a9",
    "_passsb/inputs/Build SOW 2026-2027.xlsx": "b5abd199abfa8c3de4608533fcef9e917a61b148419a102dfff6708302139cd0",
    "_passsg/inputs/GROW SOW 2026-27.xlsx": "41ff0a4a4211da89466f5634f58a5074b6f4be6c7036118aab1e0e9d3145d7b3",
    "_passsl/inputs/LAUNCH KS4 - 2026-27.xlsx": "b8063b7d6b3989f71375b5f2c3a62b9ebcd3be1bb1933706a009473c7b19ee02",
    "_sca1/inputs/BUILD_SOW.txt": "6491c014baba83b6091686a4e40156b94443341265432786db41c7c67a52df42",
    "_sca1/inputs/GROW_SOW.txt": "e034ba648284b16ac3388b6e0ea441e34072ac30ab7286780b243f41ef7f39c6",
    "_sca1/inputs/LAUNCH_KS4.xlsx": "92ceefa450b770af738a1a65797047555c796e890c19cb54286662968fde90a9",
    "_sca1/inputs/LAUNCH_SOW.txt": "5881aaaedc0fcb238ccac9549b79176fcac4a5cbdd7c610cd1e77b0ee3c85d1d"
}


# RULING wa-2 (c) (26 Oct 2026): M1, the subject-folder rename. The files M1 edits in place (outside the moved folders)
# whose new bytes are the rename map applied to their previous bytes (with M1's digest re-pins), each admitted by its exact
# reviewed digest -- the same rule as SCHEME_SOURCE_EXACT_SHA256, no folder, no pattern. Generated from the new digests
# of those files; the proof that each reproduces is in the readback. Any other byte in any of them reds as before.
M1_RENAME_EXACT_SHA256 = {
    ".github/workflows/arts-award-legacy-reader.yml": "7a913da583eb3af9ade0a5f0e434611f911da34c45f093a0169794ad1c9a6a7a",
    ".github/workflows/arts-award-reader.yml": "73fba96fa95fe427f490594011231376fe4df8b9cdb842721930cb4dffdc114e",
    ".github/workflows/glv3-production-byte-check.yml": "b0de87ca9bc68553b14a05c2f8c0ece512acc75ee1066d77aee6be3ea8f25f0e",
    "BUILD_Estate_v3/index.html": "302893d70d13f5ed91521614e9bc5f156f3a1fa32a93c32fce0d3cb465de3d1f",
    "GROW_Estate_v3/index.html": "e39e4acf6cf1b85b03cb444dc30380a88174ae9f302132b38da305e6decb148f",
    "LAUNCH_Estate_v3/index.html": "a1beccc6e45ac8484d2be9d56815fdec7cb3db99b9ed6599f52351df38b36255",
    "Launch/Slideshows/LAUNCH_ART_W8_Complete_The_Review.html": "cac083b1fa61722545dd14c4597aa3dcf236b5ed05eb8416d4276b71501406e8",
    "LundyLoop/tools/print_pack_audit.py": "a2297e2db4a0c91b4dcb5f54bc9254f28e7b5962442e806fe55cc6de30db26b0",
    "Teaching_Packs/LANDING_MANIFEST.json": "60db3016994171e92ee00e8ed76eaf39d4724f9b5322fbdab2ad64ba6f357078",
    "Teaching_Packs/index.html": "358d350e6bfd5bfd64d1e08745c3af0aafb73f2b4e1d09360b40085d45d5d461",
    "_glv3/COUNT_RECONCILIATION.json": "db359403e422d260bde5ad4800f31238ef72ef692de226dde937fc5c04b668ea",
    "_glv3/GATES_STATIC.json": "3dbfcc8a6b3ee1584e40151b7092b6562f5e52d5129ba43eb57195167e3b502f",
    "_glv3/INPUT_INTEGRITY.json": "9356996b209ea80db820a892afc2babf4499fa52f4dd2794439661306abe3020",
    "_glv3/PROTECTED_TREES.json": "88b091c791c5de41df74cb1176fff94a8508b83428ecfa00d7a1e9ffcdc05fef",
    "_glv3/run_manifest.json": "f56b52d992d6fd0ade237e4758e930512e741f7041dabc0cf33475f7e0d47fed",
    "_sownb/feb/tools/g18_content_floor.py": "7ba0fa91a6462a3603387bff57023ddb813e75f5fda0cb995c04b702776e3718",
    "_sownb/feb/tools/g18_measurement.py": "37d79bb3d0b3fab60abaca58b1da099b867cfe08f1f70b22a50a469d2c5758f5",
    "_sownb/vb/tools/attribution_control.py": "6583d41561555b64a1d01e92cf7b5c71ba52a50a1442eb60c664b8e2393708ab",
    "_sownb/vb/tools/cell_coverage.py": "255d6df5e9524aeb44ad186f2fb3ba46d4ed037d04a9a1e698d7f5a83409e17a",
    "_sownb/vb/tools/g18_v2_family_floor.py": "c368d6600e44a782c6499273664f7802282660554d3d72fa5eed701556937ea0",
    "_sownb/vb/tools/g29_plan_binding.py": "6cce40c3b0812e145209459b7d2228ebfc8131f80c966552ddbd7ee1ed966264",
    "build-anim/inject.py": "5aff881a7a3b874eede704128e44d20f2bb70105e21b74bf4cd042aedd2cbfa9",
    "checksums/SC3R2_BUILD_A1_W08/SHA256SUMS": "035dbbcec311aa22818ff362f7a72a74e58a9f4e2338ce98cb5d56a083fb0015",
    "checksums/SC3R2_GROW_A1_W08/SHA256SUMS": "771bcbae1b106f7621ab2d2e04540b208845fc587906afa939592b45fc8d1de9",
    "checksums/SC3R2_LAUNCH_A1_W08/SHA256SUMS": "6af50dd7e73bf6c53fbfd274384227f4491c7109bc6be6a956703123ffe922ab",
    "grow-anim/inject.py": "9e4713ce537b37692593e5c9a185e8a5f17f24e45782a768b1e39bbe6e256b0c",
    "grow-anim/wire_lessons.py": "f047f8e88fad8b22219a8bd005a1aa19c3d43bb835abf0dcd76d605669845720",
    "quality/LESSON_AUDIT_SCHEMA.json": "e8488124a719d0f8aa535fdfbbfbc1cb1b7ff2ace86d83090bb9494da2816406",
    "quality/LUNDY_HUMANITIES_SPECIMEN_MANIFEST.json": "9e4576581922d9a1673657175eb13a4089de73b369a194ec6466a35548c04b3a",
    "quality/QUALIFICATION_CLAIMS_REGISTRY.json": "94e863e707b5b0c1b434a6dd4d19f9a37738bc6ae6770ae6eda96e46c566e1f0",
    "review/estate-exec/validate_estate_exec.py": "7024b5dce23969ef3b809fefbedd8bfa2eb75ad3ec3614a9ab5939d59d4a4599",
    "tools/artsaward/BRONZE_ACTIVITY_TARGETS.json": "7b9b2d2ecb2a686db77d190ed18fe4cd6a7772ea2f6fe84c8a6cb4a831c665c3",
    "tools/artsaward/BRONZE_DONORS.json": "ed5db7ffec5ddafa8d1d8575a96392ea6e6824c494c724155f1dd60b8b86f21b",
    "tools/artsaward/BRONZE_TARGETS.json": "f6582503d52952a49a98d8d0dcef8f795f467428be24ebd728ee07e37b7bfcbd",
    "tools/artsaward/EXPLORE_ACTIVITY_TARGETS.json": "3f217eea5e576d71270a9892f4d077449d870e1ccd8c3f0c83b877b8253da6b6",
    "tools/artsaward/EXPLORE_DONORS.json": "b92450611a4af8a2e15156a12ae199fdaee2469123c5cbf6ae625e0dc5396234",
    "tools/artsaward/EXPLORE_TARGETS.json": "51445d99ee7c52a10c4d2f1788f216a07a8fb5755107a3217c325e2256ce1d8f",
    "tools/artsaward/SILVER_ACTIVITY_TARGETS.json": "7ad6ca91eef5092ba375056c5413391e5b8f08dcbc490567733175a4cb53280e",
    "tools/artsaward/SILVER_DONORS.json": "e155f4e35d2d63c9fce2d05bebaa711fc87d12de93ed3ad5495ea1fdd24622a1",
    "tools/artsaward/SILVER_TARGETS.json": "d42052c0da3faa5c415c6a6a5996b380881a145b5d9e4c36efce606e5a4ab097",
    "tools/artsaward/legacy_slot_adapter_selftest.cjs": "7b00b6819b6093d1528f1a4c8e6d2b9f1f10ccceec079c5b073018091285df1a",
    "tools/artsaward/legacy_slot_browser.cjs": "b75f066f982bc8887a47f1a8caadb8fd00d76390e66c68edb20ff103134d7d2c",
    "tools/artsaward/venue_classify.py": "c4e7a6ae50635e0832674640df3f008e33369d4f747dca67f1ba1c70a367ff1c",
    "tools/build_resources/W8A_ACCEPTANCE.json": "9475262a4e6389a5145f4c7f2af7c70e1d561eacd7160d56941726a2f70a7dde",
    "tools/build_resources/admit_sx3_release.py": "2d7c7309e81b1f7bddc82c03d5720116e2eac23a49626716d11b660f98e01515",
    "tools/build_resources/admit_w8a_chassis.py": "69ec305cb48ff64f232be7ee67dbd9bef8be789271d22a8b0e78bd97805d7c2c",
    "tools/build_resources/author_w8a_chassis.py": "88a3cefc8e7a6930d65afbe22d818008c9838347681622e7fe16c381e410acf4",
    "tools/build_staff_pack.py": "2e7d2063e10018004aad5c4439584377ef8316d5c48ba52d8280cf9c6a0d1cae",
    "tools/catalogue/PUBLICATION_ARCHIVE.json": "54f917e15f56f3988fed321e5696bc61ecaa234123599e539abf3863f909a729",
    "tools/catalogue/prepare_dy4_bind.py": "1dc4bccf7d53f042beaa6d42af638e25a6a17e121c309660ae1b1afcc19e273d",
    "tools/catalogue/test_build_catalogue_merge.py": "a059308af1159a27fcd66c88b3fd164122d918f82b3eb63ae22402ba9a5f7285",
    "tools/chassis_census.py": "6f32664de6cc0ed489b1298c552cd98c2b9adc5ec22467c48655af1cd55c932f",
    "tools/cx2_r10_estate_sweep.py": "2f61e24d93ff0d73383f0baa3c1b61e6bb30ecb9162fb97027901d8b480d9569",
    "tools/donors/ART_DONOR_v1/GROW_chassis.html": "2f24f54692fb7ab70799fc611eeaffb4b690f36031c40aba72e3f990493c8244",
    "tools/donors/ART_DONOR_v1/README.md": "5d0a13d1998c28f488cf36ddc54a33749c171ed235a5cf84806bbd3e7e5af5e6",
    "tools/downloads/definitions/bronze-arts-award-main.json": "0012f6ec4689b7d1157777ebe4c85084cfd8d867cbc0d4e20c2cd052373e66b6",
    "tools/downloads/definitions/build-science-aut1-main.json": "43ff4716dca29a734f54e77c8d1f889d250ae954a57ae8ffeaa116e9df081c88",
    "tools/downloads/definitions/build-science-aut2-main.json": "1114bdea6165202760e83e859dfa6ea57f636a717bb7c3daf8d9d34bfd4d4120",
    "tools/downloads/definitions/build-science-spr1-main.json": "d7a8866f53df4be8a26f47f1c869f6dcd70a0ab858606c0ce53c5e929b4c39d4",
    "tools/downloads/definitions/explore-arts-award-main.json": "0e38be04758decb564219c75d8a790228a89b59337c9c9efa52f387d9329d4ee",
    "tools/downloads/definitions/grow-science-aut1-main.json": "8f78d60e707a29a798bbca2cbd08cdfe59454cf5f3921e2346bee64d6353647b",
    "tools/downloads/definitions/grow-science-aut2-main.json": "f3bdc04b72895c032a24db6ea22caea65995c6c8b77bbfa84c85d441bac28552",
    "tools/downloads/definitions/grow-science-spr1-main.json": "2ee78a7886548383cd1d6836ad96883b3a7ae36f4752d4c3dab50db92a93efa0",
    "tools/downloads/definitions/launch-science-aut2-main.json": "4631fd2952e7e2165e15730de55db4ebddee6612230c6cffe0c205dd299a0398",
    "tools/downloads/definitions/launch-science-spr1-main.json": "1373c1fe6b5e847e27d38a11f913066ce6b192e96eaf1aab2d4ee6fc34153db8",
    "tools/downloads/definitions/silver-arts-award-main.json": "46d88cb7b4676dfec884a5016cf7e34485ecfeb51006faabc1d88a48082ac4e6",
    "tools/downloads/test_science_offline_pack.py": "0880a4cd3c298489e65a5d357806ddcfa7f36127d3c69b8103744019cd9564d7",
    "tools/downloads/verify_definitions.py": "c8e9c2e4b8b4d8cc2fa0605f645d95d72d6223d5ba7c69d1d52db015cb4a2443",
    "tools/easter/BATCH3_DONORS.json": "9cd370ae1d160870c008721b2342fe7638aaa19307863bd2ac6ac0f7bfe769ce",
    "tools/easter/BATCH3_TARGETS.json": "5fed7ba3d275f158d34322d348dc6fc9ff0e58357003e62382037ae31a12c107",
    "tools/easter/BATCH4_DONORS.json": "e7ecd9d778d662d474708a4b27ee002c9137424563ec06f90ffb32280c33d164",
    "tools/easter/BATCH4_TARGETS.json": "28f973153b4d4583d6cd03281b3997c5a89effa5b95c6cf66d8aeff39fe88cac",
    "tools/easter/CLASSROOM_LIGHTER_TARGETS.json": "abc8df5f4eae80145c26f44276be9a223a7b1a007d189f90975bc2cfbe735a10",
    "tools/easter/CLASSROOM_TARGETS.json": "891ae955f3b06229427a6e1041c463a027032b93f7881865c85747ec4f82c526",
    "tools/easter/EASTER_TARGETS.json": "3f67b567c4d8cd103bc183ac78afcea998a385e2a4e56e5903e2755b4408b89a",
    "tools/easter/GREEN_REFERENCE_DECKS.json": "9bca2e3db355e469df24498bd0543a93826fa180e29b3b8b3d0b440bcef90062",
    "tools/easter/award_browser_fixture.py": "a0980d43cf3e3db7be0478d8c78d1cd26343c0c8964328c4635e1e2cbf2dd29b",
    "tools/easter/build_batch_targets.py": "265958d5d8e9379cdafbee8b7120de614a5bd04d8186a717cc1605c9b82cf1bd",
    "tools/easter/build_from_specs.py": "462542d256dbfe617565b7bb416fc10e805e853398f8306a9d301e4088a8df82",
    "tools/easter/chrome_flip_list.py": "121ff7ec92c357532968b0b5359ca4ed4fdacc204c4f7686d6ebc56bea30e605",
    "tools/easter/dedupe_sweep.py": "2eedc923cb58920e444775d63fa05055359ad5d9013a989593192d71176d86a9",
    "tools/easter/manifest_sequence.py": "172503d7d5eb10a24eeca2ad7fda539b9921ffb11203e8b8b4e5a440ab1de877",
    "tools/easter/pick_art_donor.py": "089d04a5882f8161541e89eb6bc531971a1aa1c658c11acf9014e254216cf098",
    "tools/fieldops/README.md": "403825ff409337675d95ccde06fb5c022aeab1cee7fadb98ee21606605387460",
    "tools/fieldops/build.mjs": "216f493a1307b497ca75a0b1c7734bc3f18de572c2348676f83e3b08f533fe7c",
    "tools/fieldops/controls.mjs": "705af245197977fb47338155ad190942884fc6aceb9a914a77e0d7fe8f0ecab3",
    "tools/fieldops/split_transport.mjs": "3d818e13bd672bc294fa354bfe04ce0f502f90b2d9b8ce669b0bc126d25cbefe",
    "tools/fieldops/staging/00_BUILD_FieldOps_Teacher_Studio.html": "407439c9c76fcd87064b2e9ed1c31bd6d0d295dd89f4740062d263512720d3aa",
    "tools/fixtures/pr124/workflows/glv3-production-byte-check.yml": "b0de87ca9bc68553b14a05c2f8c0ece512acc75ee1066d77aee6be3ea8f25f0e",
    "tools/fixtures/pr124/workflows/glv3-verify.yml": "c9e59c8ae624c8a997b3bd9b3782afdcfbf73806969a6f6ebab66cd8d67bc983",
    "tools/grow_resources/arrival_checks.py": "bd8362be676e8fc7ce1dcc8e23af7c89ff67fe3ee3e2935565fe692ec166daf9",
    "tools/grow_resources/author_w3_feedback.py": "c94409a281b5c03c1c97ae03e5350ac747bd6e56d37859facd76af556aa4ace3",
    "tools/grow_resources/author_w3_slides.py": "4fceea67e275f6f1672fb968f4a30e57d76c47f68a445767527e4deae6540c25",
    "tools/grow_resources/author_w3a_arrival.py": "2738c0404563e2326a7502dee27be2aa5fae2d1c775dc49ec5d877ba0f98ab5a",
    "tools/grow_resources/author_w3a_organiser_exit.py": "cc8060cafea0014d7d1a55ad810c61ebd1da81d40cbb268ca9d1992fe5f7d854",
    "tools/grow_resources/browser_checks.cjs": "cc210c3e3c42c1a3c0427e01e34bc5bb1fb9635e6d2f147160f5ea375e5dc715",
    "tools/grow_resources/build_resources.py": "859e7401228a8d98b89f2ff0b0caee465b7ad4234f6650fa03fbaa5705d2d3e2",
    "tools/grow_resources/check_resources.py": "c471de9f2d24e4421c13102210d8c4a9a7e0d533e475ef532f442d3634731b1f",
    "tools/grow_resources/feedback_checks.py": "aefee5e30756327e49e5eefcba1a91090d4301ef36ebbc5b30f2d5a5a74bd5cf",
    "tools/grow_resources/focus_checks.cjs": "75d08c268252d1782daa5708ac63cec74e769754adb7d1a40de5c3a18727f7ce",
    "tools/grow_resources/friction_acceptance.py": "f9d71e35e83a16e0292f0f3ff6f769a5128b8952eff3d9e3075c02fb932ba6fb",
    "tools/grow_resources/organiser_exit_checks.py": "bfed534d64285302de29f3f4e841a15de7c34b48c0b8d124e0d9a05a86d1cd0a",
    "tools/grow_resources/refresh_w3_pack_records.py": "1f010687251fd64d4070992e7157e77de6c648b412999a42c9c639566a2d97df",
    "tools/hum/DLG1_PAIRS.json": "dd4c854af722e969c4261e748942a20f8f4db8ade44649538df0b0e16f8a1618",
    "tools/hum/arrival_week_exceptions.json": "ad0e1a8fea71ecccfb3707cefa423af4d027c02cd0602a4c4f6d67339aad3e87",
    "tools/hum/check_arrival_surfaces.py": "3aa54c8ab3946d2c078eca0073bb9a9369325d5f968e2e7e347e23b1e1431c34",
    "tools/hum/check_carrier_pure.py": "ca86a43031c4bfec0e559759d020ec5ef9029b56b16310cbe0fe57d381500ba6",
    "tools/hum/check_dialog_audience.cjs": "1a5eeb7f3ba5612bcaaecb8ed66c848917344185285fdab5df51889e83cbee52",
    "tools/hum/check_lesson_floor.cjs": "76bbb898e50f26e24c0f1a7a67c1246eeb114454745a9e834bd8d681352e9d87",
    "tools/hum/dialog_audience_exceptions.json": "65189ba6d94051d6a5fe098baac154dee4f7f6b0888cf7e3b3aa5cf80b3e2440",
    "tools/hum/fix_dialog_audience.py": "ebe88f05eb8cc8ee4ff7214e720e33ac1c4f2bdfcdc1d8f05876b7a868222f36",
    "tools/hum/lesson_floor_known_red.json": "2a3795e23fbd1d77bcd313ef2b60555ac1a716328ecc269625faf387ac12014f",
    "tools/humanities_resources/STATIC_CHECK_RESULTS.json": "d8512ae1801218656d880ae9cc2d54603633f074d1d5ad8dde52c35f95b5fae0",
    "tools/humanities_resources/browser_checks.cjs": "3cd28955bac641364275700c1021dd901691b14ed66dc2a678a79b2787ea677f",
    "tools/launch_resources/W4L1_ACCEPTANCE.json": "f76b26e3cccb5926665c0ad43cfc9de43434b12ce2fd2d35afb98dbad437fe0e",
    "tools/launch_resources/author_w4l1.py": "a4c97b467aa101320099ffb00605ab5e71d8c2895a6e4c8c8f79a494e0de9b9f",
    "tools/launch_resources/author_w4l1_natives.py": "62dd0ef2244c9833cbc63e1a865878ea854b3b4f194710f408c12641cd417a38",
    "tools/lf1/check_admission_move.py": "b3751f7b034ea3e677ba7e3851b1b799d98986bdb4e828e9a632f44a801b59e2",
    "tools/relabel_public.py": "c81e059367a92c4cd30559853aeec35e53c9a4c7ceed31dd249b21cf82df0b9d",
    "tools/rw1/clear_home_link.py": "4481025a3caa09ee04ac9b8adea6d228cff3f0cbcd285b643829366ada06924b",
    "tools/rw1/dock_guide.py": "90a29d9f5497d46c79b061cd7f9287cae4694da6f7005c62b775b4a4f5fc1610",
    "tools/rw1/edits/W8B_plain_language.json": "5f3fa6d7b60ce5fcee2e0c8a222b4d7fa96d96265b3628ddaa6e60602e209dbd",
    "tools/rw1/parity.py": "392a6c5c53903384efee998f7257cdef200adf957bfbff83f7f57d4ff92adecc",
    "tools/rw1/pathways.py": "5bdc3d505903925c1d4abd7cd89a0ea3150e237e287183b7e79ef8bfa4796889",
    "tools/rw1/restore_lesson_config.py": "61f6b614a4bb22b15e85be538704eee6aa7585e9a88de38818b93d9b96f7f7e5",
    "tools/rx3_land.py": "92751ac6fb8885ac5f67dd3333f8dc3f894d2951d087a9727a86596f48032c17",
    "tools/sci/select_manifest_decks.py": "94e410bf7039c2cfe3e8ef10c1fa55d788cffb2c11a91e987844f1c9b9721d7d",
    "tools/science_pack/RESOURCE_CONTENT.json": "499da104f87c775b6de314d78477decba79baf41cbcf8ae6ea60637c66c35c70",
    "tools/science_pack/check_resource_dom.cjs": "ea837caafd3e6ddc1e966d7e731272f314c129a69999bf747b3e8c946150640c",
    "tools/science_pack/model_fixtures.json": "0c1f9689780131efc3bc2c251176a36ba1aad206b2eb594034c0a21784719667",
    "tools/science_pack/rebuild_resources.py": "ca3d4f06c2bb929ca2432d633450be6ae06a2bc1566bf3c235e57c8e92e46c6f",
    "tools/science_teaching_packs/cx2_s3_offline_edition.py": "6bba82926beb47bc49f6dd8acd06b3753762880a48de1f25460caa22b987ad4a",
    "tools/science_teaching_packs/test_source_binding.py": "f076213cfe8f8dfeaccef780a746191d86412f29380be232696e67442eb4abbc",
    "tools/stage_b_announcer.py": "41c95d4a3dcccb871d9edc0d9e0f023bb8930dec14e0c1ad6b9d383322bd3f6b",
    "tools/sx3/admit_landing_decks.py": "2ec9498f93c74079c007f31c76ec3dd6a0b82f15c3faaf6172b5a8252f3c0d54",
    "tools/sx3/align_shelf_titles.py": "826fe78ab4781d3d49418c7a97f844695539c43190f6122bae5a351ef8615dce",
    "tools/sx3/check_landing_titles.py": "446ca22a7adf531211bc346aea29029593e5141c699185582d12d65951409e55",
    "tools/sx3/test_admit_landing_decks.py": "536d68a8292e096a02aea30131f7e555b7591eff0f21748c8ef7d10e5e2278a7",
    "tools/ux2/add_edu_q1_companions.py": "b176374b6be6b49575e6daf42b720cc40e2df7642cf683f639ebb3bea09c5d63",
    "tools/ux2/lesson-outcome-baseline.json": "6590bec9c3ad848e87f8fd1237abb140d0e566e33bedfece69391a980c29ff7f",
    "tools/ux2/place_companion_packs.py": "3b6396a5397b6eceaa42885986f9fb7b5acc37d653ff7c2e1c6e31a25c9379bc",
    "tools/verify_fieldops_served.mjs": "af04a4099c6bb89d7787b8057f80a4aa842495b90da18b357e5b5b977344b0d7"
}
# RULING wb-1 (26 Oct 2026): the two Art manifests of the GROW and LAUNCH v3 trees, moved by M1 outside the protected
# trees and rewritten by the rename map only (each reproduces byte for byte), by exact digest.
WB1_MOVED_EXACT_SHA256 = {
    "GROW_Estate_v3/Art/manifest-v3.json": "8f376fd9fbf6d808481ad49098c452d0eb97cf3af3a0fa73cfcf7fc8307a6af9",
    "LAUNCH_Estate_v3/Art/manifest-v3.json": "e76aa2a810ba4a958028096b9b80f25090feb0f97347f7acf55e70636244512d"
}
# RULING wa-3 (26 Oct 2026): the BUILD D&T community hub, title and heading only (the word dropped), by exact digest.
WA3_EXACT_SHA256 = {
    "build_dt_upcycling.html": "f051fa9845163b9bc321cc5b16402076d2e0ce93f5aa311c2e42c208156242cc"
}

# Ruling thread, 11 Nov 2026 (owner asked for the sitemap fix on 10 Nov): the sitemap derivation follows links from
# catalogued pages so lesson pages are listed (796 -> 1,671 URLs), and the sitemap it writes. Each admitted by its exact
# reviewed digest -- no folder, no pattern; any other byte in either reds as before, and build_sitemap.py --check
# ties the committed sitemap to the derivation.
# Public words fix, 29 Nov 2026 (ruling thread, owner's word 21:10): sitemap re-pinned after the lines for one
# noindexed cover folder and one noindexed kitchen timetable page were removed; no other URL changed. Reviewed page pins for that fix moved to their new digests.
SITEMAP_LINKS_EXACT_SHA256 = {
    "sitemap.xml": "af492dd77687e975670c484579543aceb32e4a3c1792c7d55f07fc373aac563a",
    "tools/catalogue/build_sitemap.py": "9ec82b2dac4cef9b1e2ad46cb3c2ead04258865d1671c44be018ee78b0b2e198"
}


def exact_byte_admitted(root: Path, changed: set[str]) -> set[str]:
    exact = {**SCHEME_SOURCE_EXACT_SHA256, **M1_RENAME_EXACT_SHA256, **WB1_MOVED_EXACT_SHA256, **WA3_EXACT_SHA256,
             **SITEMAP_LINKS_EXACT_SHA256}
    return {rel for rel in changed if rel in exact and (root / rel).is_file()
            and digest(root / rel) == exact[rel]}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def detect_kind(root: Path) -> str:
    if (root / "resources.json").is_file():
        return "lessons"
    if (root / "apps.json").is_file():
        return "apps"
    raise ValueError("Could not detect Lessons or Apps repository")


def extract(regex: str, text: str, label: str, errors: list[str], flags: int = re.S | re.I) -> str:
    match = re.search(regex, text, flags)
    if not match:
        errors.append(f"missing {label}")
        return ""
    return match.group(1)


def normalized_visible_body(text: str, kind: str) -> str:
    body = re.search(r"<body\b[^>]*>(.*)</body>", text, re.S | re.I)
    value = body.group(1) if body else text
    for tag in ("header", "script", "style", "noscript"):
        value = re.sub(fr"<{tag}\b.*?</{tag}>", " ", value, flags=re.S | re.I)
    value = re.sub(r"<!--.*?-->", " ", value, flags=re.S)
    value = re.sub(r"<[^>]+>", " ", value)
    value = html_module.unescape(value)
    value = re.sub(r"\s+", " ", value).strip()
    if kind == "apps":
        value = re.sub(
            # Normalised OUT of the wording comparison because the count is derived
            # from apps.json and asserted exactly, below, against number_word(total).
            # The old alternation enumerated "Twenty-eight|Thirty-one", so the next
            # legitimate count stopped matching and the gate reported Matt's authored
            # wording as changed when only the number had.
            r"(Your offline creative workshop\.\s+)"
            r"(?:[A-Z][a-z]+(?:-[a-z]+)?|\d+)"
            r"(\s+single-file studios)",
            r"\1{DERIVED_COUNT}\2",
            value,
            flags=re.I,
        )
    return value


# ORDER FINISH-2, manifest-pin ruling (2026-09-20). A pack-scale population cannot be
# carried as exact per-file pins. PIN1 materialises one trigger path per pinned file,
# and the HUM-D5 packs' 1750 pins took the derived workflow to 534,033 bytes -- which
# GitHub would not load at all: three push runs ended instantly with zero jobs, no
# pull_request run was ever created, and so this gate never ran on the pull request
# that landed them. A gate that cannot start is not a gate. The packs are therefore
# pinned by their own SHA256SUMS manifest.
#
# This function is what stops that being a loosening. Every member a pinned manifest
# lists is digest-checked here on every run, exactly as an individual pin would have
# been: the coverage is kept, only the indirection changes. The manifest's own bytes
# are pinned in CATALOGUE_PINS and checked by the loop above, so a manifest edited to
# admit a new file reds on the pin before the list it carries is ever honoured.
#
# Scope is exact and explicit: a pinned manifest is expanded only at
# <root>/<one path segment>/SHA256SUMS.txt for a root named in
# CATALOGUE_PACK_MANIFEST_ROOTS. The first root is the shape the HUM-D5 packs land
# in. The PIN1 re-pin ruling (7 Nov 2026) added the rest: PR #811's exact per-file
# pins took the derived workflow to 567,566 bytes and GitHub refused to load it
# again, so the non-HTML members of the Science Autumn 2 packs and of the Autumn 2
# engagement editions moved to manifests under the roots listed below, one root
# per pathway-term, lesson or pack folder. Members under every listed root are
# expanded and digest-checked here on every run. A root not listed is still not
# judged: the Science/Teaching_Packs manifests and the pathway-level Science
# manifests (W8-W13 and the like) stay outside it, so no file that was never part
# of a ruling is newly judged here.
CATALOGUE_PACK_MANIFEST_ROOTS = (
    "Humanities/Teaching_Packs",
    "Science/Build/Autumn_2_2026-27",
    "Science/Grow/Autumn_2_2026-27",
    "Science/Launch/Autumn_2_2026-27",
    "Art/Build/ART_BUILD_A2_W05_P1",
    "Art/Build/ART_BUILD_A2_W05_P2",
    "Art/Build/ART_BUILD_A2_W06_P1",
    "Art/Build/ART_BUILD_A2_W06_P2",
    "Art/Grow/ART_GROW_A2_W05_P1",
    "Art/Grow/ART_GROW_A2_W05_P2",
    "Art/Grow/ART_GROW_A2_W06_P1",
    "Art/Grow/ART_GROW_A2_W06_P2",
    "Art/Grow/ART_GROW_A2_W07_P1",
    "Art/Grow/ART_GROW_A2_W07_P2",
    "Careers/Build",
    "Careers/Launch",
    "DT/Launch",
    "PSHE/Grow",
    "RSE/Launch",
    "RSHE/Build",
    "Vocational/Build",
    "Vocational/Launch",
    "ICT/Teaching_Packs/GROW_Computing_Autumn2",
)
CATALOGUE_PACK_MANIFEST_NAME = "SHA256SUMS.txt"


def catalogue_pack_manifests(pins: dict) -> list[str]:
    """The pinned pack manifests whose listed members this gate expands."""
    roots = [root.split("/") for root in CATALOGUE_PACK_MANIFEST_ROOTS]
    return [rel for rel in sorted(pins)
            if rel.split("/")[-1] == CATALOGUE_PACK_MANIFEST_NAME
            and any(rel.split("/")[:len(root)] == root
                    and len(rel.split("/")) == len(root) + 2 for root in roots)]


def catalogue_manifest_entries(root: Path, rel: str) -> tuple[dict[str, str], list[str]]:
    """Parse one pinned pack manifest into {member path: reviewed digest}.

    An unreadable, malformed or empty manifest returns an ERROR, never an empty
    mapping. Treating it as "nothing to check" is precisely the silent gap this
    indirection would otherwise open, and it is the same refusal fence_errors
    makes for an unreadable fence.
    """
    try:
        text = (root / rel).read_text("utf-8")
    except (OSError, ValueError) as exc:
        return {}, [f"reviewed pack manifest could not be read, so its members cannot be honoured: {rel} ({exc})"]
    entries: dict[str, str] = {}
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        checksum, separator, name = line.partition("  ")
        name = name.strip()
        if not separator or not re.fullmatch(r"[0-9a-f]{64}", checksum) or not name:
            return {}, [f"reviewed pack manifest line {number} is not a sha256sum record: {rel}"]
        if name.startswith("/") or ".." in name.split("/") or name in entries:
            return {}, [f"reviewed pack manifest line {number} names an unusable or repeated member: {rel}"]
        entries[name] = checksum
    if not entries:
        return {}, [f"reviewed pack manifest names no member; refusing to treat an empty manifest as no manifest: {rel}"]
    return entries, []


def catalogue_manifest_errors(root: Path, pins: dict) -> list[str]:
    errors = []
    for rel in catalogue_pack_manifests(pins):
        base = rel[: -len(CATALOGUE_PACK_MANIFEST_NAME)]
        entries, problems = catalogue_manifest_entries(root, rel)
        errors.extend(problems)
        for name, expected in entries.items():
            member = base + name
            path = root / member
            if not path.is_file():
                errors.append(f"reviewed pack manifest member is missing: {member}")
            elif digest(path) != expected:
                errors.append(f"reviewed pack manifest member bytes differ: {member}")
    return errors


def catalogue_manifest_member_paths(root: Path) -> list[str]:
    """Every member path a pinned manifest admits, for the self-test fixture."""
    pins = CATALOGUE_PINS.get("files", {})
    members = []
    for rel in catalogue_pack_manifests(pins):
        base = rel[: -len(CATALOGUE_PACK_MANIFEST_NAME)]
        entries, _ = catalogue_manifest_entries(root, rel)
        members.extend(base + name for name in entries)
    return members


def catalogue_errors(root: Path, kind: str, text: str) -> list[str]:
    if kind != "lessons":
        return []
    errors = []
    wanted = CATALOGUE_PINS.get("visible_body_sha256")
    actual = hashlib.sha256(normalized_visible_body(text, kind).encode("utf-8")).hexdigest()
    if actual != wanted:
        errors.append("Lessons hub wording differs from the explicitly reviewed catalogue digest")
    try:
        rows = json.loads((root / "resources.json").read_text("utf-8"))
        if not isinstance(rows, list) or len(rows) != CATALOGUE_ORIGINAL_ROWS + CATALOGUE_SHELF_ROWS:
            errors.append(f"reviewed catalogue requires the original {CATALOGUE_ORIGINAL_ROWS} rows plus exactly the reviewed hub rows")
        else:
            def row_digest(value):
                encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                return hashlib.sha256(encoded).hexdigest()
            # UX2 A1 (2026-09-08): the two ADDITIVE tag keys, `halfTerm` and `unit`,
            # may be appended to an original row. Every other byte of every
            # original row stays under the digest: the keys are stripped before
            # hashing, so an edit to any existing value, a removal or a reorder
            # still reds here. The tag values themselves are gated by
            # tools/ux2/unit_tags.py --check (derivation) and
            # tools/ux2/check_catalogue_schema.py (enum/shape). Proved red on a
            # planted title edit and a planted unknown key by
            # tools/ux2/prove_catalogue_gate.py.
            def without_tags(value):
                return [{k: v for k, v in row.items() if k not in CATALOGUE_ADDITIVE_TAG_KEYS} for row in value]
            if row_digest(without_tags(rows[:CATALOGUE_ORIGINAL_ROWS])) != CATALOGUE_ORIGINAL_ROWS_SHA256:
                errors.append("an original catalogue row was removed, reordered or edited")
            for index, row in enumerate(rows[:CATALOGUE_ORIGINAL_ROWS]):
                for key in row:
                    if key in CATALOGUE_ADDITIVE_TAG_KEYS and key not in CATALOGUE_ORIGINAL_KEYS_BEFORE_TAGS:
                        continue
                    if key in CATALOGUE_ADDITIVE_TAG_KEYS:
                        errors.append(f"original row {index} carried {key} before the tag ruling; refusing to treat it as additive")
            if row_digest(without_tags(rows[CATALOGUE_ORIGINAL_ROWS:])) != CATALOGUE_SHELF_ROWS_SHA256:
                errors.append("the reviewed catalogue hub rows changed")
    except (ValueError, OSError) as exc:
        errors.append(f"reviewed catalogue row preservation could not be verified: {exc}")
    pins = CATALOGUE_PINS.get("files", {})
    if not pins or "index.html" not in pins or "humanities.html" not in pins:
        errors.append("reviewed catalogue file pins are incomplete")
    for rel, expected in pins.items():
        path = root / rel
        if Path(rel).is_absolute() or ".." in Path(rel).parts:
            errors.append(f"invalid reviewed catalogue path: {rel}")
        elif not path.is_file() or digest(path) != expected:
            errors.append(f"reviewed catalogue bytes differ: {rel}")
    errors.extend(catalogue_manifest_errors(root, pins))
    return errors


# SX3 FENCE. ORDER SX3-M4 §1(b). _sx3/FENCE.json names the decks whose proof
# the #586 limb narrowing removed. The loss is latent: the limb only runs when a
# deck's bytes drift from its recorded evidence sha256, and a drift on one of
# these drops its week binding SILENTLY, because none of them is
# style:recommended and so none raises. The fence holds until the fallback limb
# lands. It is enforced here, against the pull request's own diff, because this
# gate already runs on every pull request in both estates and already computes
# that diff — no new workflow, no new trigger to forget.
#
# A missing FENCE.json is not an error: the Apps estate has none, and the fence
# is retired by deleting the file once the fallback limb has landed.
FENCE_PATH = "_sx3/FENCE.json"

# RULING vz-4 (M1): the one rename map, every old path -> the new path it moved to. A move whose
# bytes are identical at the new path counts as unchanged; a moved file whose bytes changed is a
# change of its NEW path and meets the boundary and the fence like any other. The map is bound by
# its digest (a map whose bytes differ is refused, never read) and admits nothing by itself. A
# repository without the file (the Apps copy of this gate) has no moves to resolve.
RENAME_MAP_PATH = "tools/catalogue/M1_RENAME_MAP.json"
RENAME_MAP_SHA256 = "a815038114ff60fb7400d24a880a0a39ce7e678f483c9bd510346a63a6a83ce1"


def rename_map(root: Path) -> dict[str, str]:
    path = root / RENAME_MAP_PATH
    if not path.is_file():
        return {}
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != RENAME_MAP_SHA256:
        raise ValueError(f"unreviewed rename map: {RENAME_MAP_PATH}")
    declared = json.loads(data)
    # RULING wb-5: the moves are "pairs" only; "historicalPairs" (deleted before the move) are history and this gate,
    # which resolves moves and nothing else, never reads them.
    return dict(declared["pairs"])


def _tree_entries(root: Path, ref: str, paths: list[str]) -> dict[str, str]:
    found: dict[str, str] = {}
    paths = sorted(set(paths))
    for at in range(0, len(paths), 1000):
        raw = subprocess.run(["git", "ls-tree", "-z", ref, "--", *paths[at:at + 1000]],
                             cwd=root, capture_output=True, check=True).stdout.decode("utf-8")
        for record in raw.split("\0"):
            if record:
                fields, rel = record.split("\t", 1)
                mode, _kind, blob = fields.split()
                found[rel] = f"{mode} {blob}"
    return found


def changed_paths(root: Path, base_ref: str, rows: list[tuple[str, str]]) -> set[str]:
    """M and D rows of a --no-renames diff, with each move the rename map names resolved: the old
    path's deletion leaves the set, and the new path joins it only if its bytes differ."""
    changed = {rel for status, rel in rows if status in ("M", "D")}
    backwards = {new: old for old, new in rename_map(root).items()}
    added = [rel for status, rel in rows if status == "A" and rel in backwards]
    if not added:
        return changed
    merge_base = subprocess.run(["git", "merge-base", base_ref, "HEAD"], cwd=root,
                                capture_output=True, text=True, check=True).stdout.strip()
    olds = [backwards[rel] for rel in added]
    before = _tree_entries(root, merge_base, olds)
    head = _tree_entries(root, "HEAD", olds + added)
    for rel in added:
        old = backwards[rel]
        if old in before and old not in head and old in changed:
            changed.discard(old)
            if before[old] != head.get(rel):
                changed.add(rel)
    return changed


# RULING wb-2 (26 Oct 2026): the one M1 replacement transaction (the change-boundary verifier declares it), bound here by
# the same digest. A file whose bytes differ is refused, never read; a repository without it (Apps) has none.
M1_TRANSACTION_PATH = "_glv3/M1_REPLACEMENT_TRANSACTION.json"
M1_TRANSACTION_SHA256 = "c508f9b3471df8462761136d198f332349a71f756b76709e5afa5545ea0b2268"


def m1_transaction_after(root: Path) -> dict[str, str]:
    path = root / M1_TRANSACTION_PATH
    if not path.is_file():
        return {}
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != M1_TRANSACTION_SHA256:
        raise ValueError(f"unreviewed M1 replacement transaction: {M1_TRANSACTION_PATH}")
    return {rel: row["afterSha256"] for rel, row in json.loads(data)["files"].items()}


def fence_errors(root: Path, changed: set[str], kind: str) -> list[str]:
    if kind != "lessons":
        return []
    source = root / FENCE_PATH
    if not source.is_file():
        return []
    try:
        fence = json.loads(source.read_text("utf-8"))
    except (ValueError, OSError) as exc:
        return [f"{FENCE_PATH} could not be read, so the fence cannot be honoured: {exc}"]
    entries = fence.get("fenced")
    if not isinstance(entries, list):
        return [f"{FENCE_PATH} has no 'fenced' list; refusing to treat an unreadable fence as an empty one"]
    fenced = {row.get("path") for row in entries if isinstance(row, dict) and row.get("path")}
    if not fenced:
        return [f"{FENCE_PATH} names no fenced path; refusing to treat an empty fence as no fence"]
    hit = sorted(fenced & changed)
    # RULING wb-2 (26 Oct 2026): a fenced deck whose bytes are exactly its M1 transaction after-digest (the rename map
    # rewrite, declared in M1_TRANSACTION_PATH) is accepted; every other change to a fenced deck is refused as before.
    try:
        after = m1_transaction_after(root)
    except (ValueError, OSError) as exc:
        return [str(exc)]
    hit = [rel for rel in hit if not (rel in after and (root / rel).is_file() and digest(root / rel) == after[rel])]
    return [f"fenced deck modified before the fallback limb landed: {rel} "
            f"(see {FENCE_PATH} and _sx3/STOP_L_limb_population.md)" for rel in hit]


def publication_trigger_errors(root: Path) -> list[str]:
    workflow = root / PUBLICATION_GATE_WORKFLOW_PATH
    if not workflow.is_file():
        return ["education publisher guard workflow is missing"]
    # These existing workflows use explicit YAML block lists. Read only their
    # top-level `on` block; comments or similarly named job text cannot qualify.
    lines = workflow.read_text("utf-8").splitlines()
    starts = [i for i, line in enumerate(lines) if line == "on:"]
    if len(starts) != 1:
        return ["education publisher guard requires one explicit on block"]
    body = []
    for line in lines[starts[0] + 1:]:
        if line and not line[0].isspace() and not line.lstrip().startswith("#"):
            break
        body.append(line)
    errors = []
    for event in ("pull_request", "push"):
        positions = [i for i, line in enumerate(body) if line == "  " + event + ":"]
        if len(positions) != 1:
            errors.append("education publisher guard lacks explicit " + event + " trigger")
            continue
        event_lines = []
        for line in body[positions[0] + 1:]:
            if line.startswith("  ") and not line.startswith("   ") and line.strip() and not line.lstrip().startswith("#"):
                break
            event_lines.append(line)
        paths = [i for i, line in enumerate(event_lines) if line == "    paths:"]
        if len(paths) != 1:
            # 2026-11-07: a push event with no path filter at all watches every path,
            # the publisher caller included. The Lessons guard runs unfiltered on push
            # because the PIN1-derived list on both events took the file past GitHub's
            # 512 KiB workflow limit and every direct run died at startup. Accepted only
            # as the exact unfiltered form: branches: [main], no paths, no paths-ignore.
            # A paths-ignore, or any other branch filter, is still a red.
            unfiltered = (event == "push" and not paths
                          and "    branches: [main]" in event_lines
                          and not any(line.startswith("    paths-ignore:") for line in event_lines))
            if unfiltered:
                continue
            errors.append("education publisher guard lacks explicit " + event + " paths")
            continue
        values = []
        for line in event_lines[paths[0] + 1:]:
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if not line.startswith("      - "):
                break
            values.append(line[len("      - "):].strip().strip("\"'"))
        if values.count(PUBLICATION_CALLER_PATH) != 1:
            errors.append("education publisher caller must be watched exactly once by " + event)
    return errors


def publication_errors(root: Path, kind: str = "lessons") -> list[str]:
    errors = publication_trigger_errors(root)
    caller = root / PUBLICATION_CALLER_PATH
    if not caller.is_file():
        errors.append("reviewed education publication caller is missing")
    elif digest(caller) != PUBLICATION_CALLER_SHA256_BY_KIND.get(kind, PUBLICATION_CALLER_SHA256):
        errors.append("education publication caller differs from the reviewed immutable publisher pin")
    return errors


def lundyloop_ci_errors(root: Path, kind: str) -> list[str]:
    if kind != "apps":
        return []
    return ["reviewed LundyLoop CI bytes differ or are missing: " + rel
            for rel, expected in LUNDYLOOP_CI_PINS.items()
            if not (root / rel).is_file() or digest(root / rel) != expected]


def boundary_errors(changed: set[str], kind: str) -> list[str]:
    # SW2-T5R1 retires AR3: shared assets are admitted only through their
    # required exact-byte registry, checked on every run above.
    allowed = ALLOWED_DIFF | set(CANONICAL_HASHES)
    if kind == "apps":
        allowed = allowed | set(LUNDYLOOP_CI_PINS)
    if kind == "lessons":
        allowed = allowed | set(CATALOGUE_PINS.get("files", {})) | CATALOGUE_RECORD_PATHS
    unexpected = sorted(changed - allowed)
    if not unexpected:
        return []
    errors = [f"standalone/offline boundary violated by changed files: {unexpected}"]
    # ORDER SX3-M5 §2: name the CAUSE, not just the symptom. A lesson deck that
    # reaches this line has not been admitted, and "boundary violated" reads like
    # the change is forbidden when what is missing is the admission. The estate
    # admits a deck by naming it in CATALOGUE_PINS; tools/pin1/derive_triggers.py
    # --write then materialises the matching trigger path, and PIN1 asserts the
    # two sets are equal in both directions. This is the remedy, in one line,
    # where the refusal is read.
    decks = [rel for rel in unexpected
             if rel.startswith("Science/") and rel.endswith(".html")]
    if decks:
        errors.append(
            "deck not admitted; add to the boundary set (CATALOGUE_PINS, via "
            "tools/catalogue/pin_catalogue_contract.py) and to the trigger list "
            "(tools/pin1/derive_triggers.py --write), which PIN1 then asserts as "
            f"a pair: {decks}")
    return errors


def css_balanced(text: str) -> bool:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    quote = None
    escape = False
    depth = 0
    for char in text:
        if escape:
            escape = False
            continue
        if char == "\\":
            escape = True
            continue
        if quote:
            if char == quote:
                quote = None
            continue
        if char in "\"'":
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0 and quote is None


def git_text(root: Path, ref: str, path: str) -> str:
    proc = subprocess.run(
        ["git", "show", f"{ref}:{path}"], cwd=root, text=True, capture_output=True
    )
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or f"git show failed for {ref}:{path}")
    return proc.stdout


def number_word(n: int) -> str:
    one = [
        "Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
        "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
        "Seventeen", "Eighteen", "Nineteen",
    ]
    tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]
    if 0 <= n < 20:
        return one[n]
    if 20 <= n < 100:
        return tens[n // 10] + ("-" + one[n % 10].lower() if n % 10 else "")
    return str(n)


def run_checks(
    root: Path,
    *,
    kind: str,
    canonical: Path,
    base_html: str | None = None,
    check_git: bool = False,
    base_ref: str | None = None,
) -> list[str]:
    errors: list[str] = publication_errors(root, kind) + lundyloop_ci_errors(root, kind)
    index_path = root / "index.html"
    if not index_path.is_file():
        return ["missing index.html"]
    text = index_path.read_text("utf-8")
    errors.extend(catalogue_errors(root, kind, text))

    if SENTINEL not in text:
        errors.append("sentinel/version marker missing from index.html")
    expected_body = f'mbm-hub mbm-hub-{kind}'
    if expected_body not in text:
        errors.append(f"missing {expected_body} body classes")
    if 'class="header mbm-site-header"' not in text:
        errors.append("canonical platform header class missing")
    if 'class="menu" id="menu"' not in text or 'aria-controls="nav"' not in text:
        errors.append("responsive menu button contract missing")
    if 'id="nav" aria-label="Site navigation"' not in text:
        errors.append("named site navigation landmark missing")
    if '<summary>More</summary>' not in text or '<summary>Display</summary>' not in text:
        errors.append("More/Display disclosure contract missing")
    if "data-mbm-theme-slot" not in text:
        errors.append("reading-background slot missing")

    primary = extract(r'<div class="mbm-primary-links">(.*?)</div>', text, "primary navigation", errors)
    primary_hrefs = re.findall(r'<a\b[^>]*href="([^"]+)"', primary, re.I)
    if primary_hrefs != PRIMARY_ROUTES:
        errors.append(f"primary route order/casing drift: {primary_hrefs!r}")
    more = extract(r'<div class="mbm-nav-panel">(.*?)</div>', text, "More panel", errors)
    more_hrefs = re.findall(r'<a\b[^>]*href="([^"]+)"', more, re.I)
    if more_hrefs != MORE_ROUTES:
        errors.append(f"More route order/casing drift: {more_hrefs!r}")
    active = re.findall(r'<a\b[^>]*href="([^"]+)"[^>]*aria-current="page"', primary, re.I)
    expected_active = "/Lessons/" if kind == "lessons" else "/Matt-s-Apps-/"
    if active != [expected_active]:
        errors.append(f"active navigation must be exactly {expected_active}: {active!r}")

    ids = re.findall(r'\bid="([^"]+)"', text, re.I)
    duplicates = sorted(k for k, count in Counter(ids).items() if count > 1)
    if duplicates:
        errors.append(f"duplicate IDs: {duplicates}")

    for rel, expected in CANONICAL_HASHES.items():
        path = root / rel
        if not path.is_file():
            errors.append(f"missing shared local asset {rel}")
        elif digest(path) != expected:
            hint = f" — run: {SYNC_COMMAND}" if rel == THEME_COPY else ""
            errors.append(f"shared asset hash drift: {rel}{hint}")
    # Pins are checked on EVERY run, not only when git reports the file changed: a
    # gate that looks only when it is told something moved cannot catch the case
    # where nobody told it.
    for manifest, pinned in MANIFEST_PINS.items():
        path = root / manifest
        if not path.is_file():
            continue          # the other estate does not carry this manifest
        if digest(path) != pinned:
            errors.append(
                f"{manifest} does not match its pinned digest — if you changed it on "
                f"purpose, re-pin it in the same commit: {PIN_COMMAND}")

    theme_path = root / THEME_COPY
    if theme_path.is_file() and not theme_path.read_bytes().startswith(GENERATED_HEADER):
        errors.append(
            f"{THEME_COPY} has lost its generated-file header, so the next person to open "
            f"it has nothing telling them it is output — run: {SYNC_COMMAND}")
    # Unconditional, and that is the point. This block used to sit behind
    # `if canonical:`, with --canonical an optional argument. Run without it the
    # gate skipped every cross-estate comparison and still printed
    # "[PASS] <kind> cross-estate static contract" and exited 0 — a green naming
    # the one thing it had not done. That is how three different versions of
    # mbm-platform.css/js coexisted across the estate with every pin green:
    # Lessons ccfb0fd9/0841046b, Apps e3eb9b83/0958a73a, site b520cf36/095a29e6.
    # `canonical` is now a required parameter with no default, so omitting it is
    # a TypeError here and an argparse error at the boundary, not a quiet pass.
    pairs = {
        "assets/mbm-platform.css": canonical / "assets/mbm-platform.css",
        "assets/mbm-platform.js": canonical / "assets/mbm-platform.js",
        THEME_COPY: canonical / "theme.js"
    }
    for local_rel, reference in pairs.items():
        if not reference.is_file():
            errors.append(f"canonical reference missing: {reference}")
            continue
        expected_bytes = reference.read_bytes()
        if local_rel == THEME_COPY:
            expected_bytes = GENERATED_HEADER + expected_bytes
        if (root / local_rel).read_bytes() == expected_bytes:
            continue
        if local_rel == THEME_COPY:
            errors.append(
                f"{local_rel} is not the generated copy of the canonical theme.js. "
                f"Do not edit it here — edit theme.js in the site repository, then run: "
                f"{SYNC_COMMAND}")
        else:
            errors.append(f"local copy no longer equals canonical source: {local_rel}")

    if 'href="assets/mbm-platform.css"' not in text or 'href="assets/mbm-hub.css"' not in text:
        errors.append("hub must use repo-local CSS assets")
    if 'src="assets/mbm-theme.js"' not in text or 'src="assets/mbm-platform.js"' not in text:
        errors.append("hub must use repo-local JavaScript assets")
    if 'src="/theme.js"' in text or 'src="/assets/mbm-platform' in text:
        errors.append("network/root dependency introduced for the hub shell")
    external_scripts = re.findall(r'<script\b[^>]*\bsrc="(https?:[^"]+)"', text, re.I)
    if external_scripts:
        errors.append(f"unexpected external hub scripts: {external_scripts}")

    for rel in ("assets/mbm-platform.css", "assets/mbm-hub.css"):
        path = root / rel
        if path.is_file() and not css_balanced(path.read_text("utf-8")):
            errors.append(f"unbalanced CSS: {rel}")
    platform_js = (root / "assets/mbm-platform.js").read_text("utf-8") if (root / "assets/mbm-platform.js").is_file() else ""
    theme_js = (root / "assets/mbm-theme.js").read_text("utf-8") if (root / "assets/mbm-theme.js").is_file() else ""
    for required in ("Escape", "pointerdown", "aria-expanded", "ResizeObserver", "mbm-nav-open"):
        if required not in platform_js:
            errors.append(f"platform interaction contract missing {required}")
    if "mbm_reading_theme" not in theme_js:
        errors.append("shared reading-theme storage key missing")

    suspicious = re.findall(
        r"(?i)(?:password\s*=|hard.?coded\s+password|localStorage\.(?:setItem|getItem)\([^)]*(?:auth|login|password)|api[_-]?key\s*=)",
        text + platform_js + theme_js,
    )
    if suspicious:
        errors.append("credential/fake-auth pattern detected")

    if kind == "apps":
        try:
            data = json.loads((root / "apps.json").read_text("utf-8"))
            spaces = data.get("spaces")
            if not isinstance(spaces, list) or not all(isinstance(s.get("items"), list) for s in spaces):
                raise ValueError("invalid spaces")
            total = sum(len(s["items"]) for s in spaces)
            expected_word = number_word(total)
            if f'<span id="leadCount">{expected_word}</span>' not in text:
                errors.append(f"no-JS lead count does not match apps.json ({expected_word})")
            for token in ("numberWord(total)", "leadCount", "${shown} of ${total} studios"):
                if token not in text:
                    errors.append(f"derived Apps count contract missing: {token}")
        except Exception as exc:  # pragma: no cover - diagnostic path
            errors.append(f"invalid apps.json: {exc}")
    else:
        try:
            data = json.loads((root / "resources.json").read_text("utf-8"))
            if not isinstance(data, list) or not data:
                raise ValueError("expected non-empty list")
            years = Counter(item.get("year") for item in data)
            if not years.get("2026-27") or not years.get("2025-26"):
                errors.append(f"academic collection data missing: {dict(years)}")
            # UX2 A2 (2026-09-08): the hub derives both count lines from the catalogue it
            # fetches at runtime — the browse line "<M> resources · <S> subjects" and the
            # results line "<n> of <M> resources". The retired year tabs and subject
            # chips (fillTabCounts, buildQuicknav) no longer exist, so the contract names
            # the expressions that replace them and the fetch they derive from.
            for token in ("${rows.length} of ${H.state.rows.length} resources",
                          "${rows.length} resources · ${cards.length} subjects", "H.loadAll()"):
                if token not in text:
                    errors.append(f"derived Lessons count contract missing: {token}")
        except Exception as exc:  # pragma: no cover - diagnostic path
            errors.append(f"invalid resources.json: {exc}")

    if base_html is not None:
        base_brand = extract(r'(<a class="brand"[^>]*>.*?</a>)', base_html, "base brand", errors)
        current_brand = extract(r'(<a class="brand"[^>]*>.*?</a>)', text, "current brand", errors)
        if base_brand and current_brand and base_brand != current_brand:
            errors.append("Made by Matt logo/brand markup changed")
        if kind == "apps" and normalized_visible_body(base_html, kind) != normalized_visible_body(text, kind):
            # HC5 D2 (Matt's ruling, 2026-09-07): support buttons live on adult
            # pages only, so the Creator Hub's "Buy me a coffee" line leaves the
            # pupil surface. The reviewed result is admitted by exact digest of
            # its normalised visible body; any other wording change still reds.
            current = hashlib.sha256(normalized_visible_body(text, kind).encode("utf-8")).hexdigest()
            if current != APPS_HUB_REVIEWED_WORDING_SHA256:
                errors.append("existing authored hub wording changed outside the derived Apps count")

    if check_git and base_ref:
        proc = subprocess.run(
            # M/R/D, not A. The invariant is stated at the top of this file: "no
            # standalone lesson or studio is CHANGED by this release". An ADDED file
            # changes nothing — it cannot modify an existing studio — and counting
            # additions as violations meant every new studio, tool and dotfile had to
            # be hand-added to ALLOWED_DIFF forever. Proven both ways: modifying or
            # deleting an existing studio still reddens this check.
            # RULING vz-4: --no-renames, so a move is its deletion and its addition, and the
            # rename map (changed_paths) resolves each one it names; nothing else is resolved.
            ["git", "diff", "--name-status", "-z", "--no-renames", "--diff-filter=AMD", f"{base_ref}...HEAD"],
            cwd=root,
            text=True,
            capture_output=True,
        )
        if proc.returncode:
            errors.append(f"git diff failed: {proc.stderr.strip()}")
        else:
            fields = proc.stdout.split("\0")
            if fields and fields[-1] == "":
                fields.pop()
            changed = changed_paths(root, base_ref, list(zip(fields[::2], fields[1::2])))
            errors.extend(boundary_errors(changed - exact_byte_admitted(root, changed), kind))   # rm-2
            errors.extend(fence_errors(root, changed, kind))
            for manifest in ("resources.json", "apps.json"):
                if manifest in changed and manifest not in MANIFEST_PINS:
                    errors.append(f"source manifest unexpectedly changed: {manifest}")

    return errors


def self_test(root: Path, kind: str, canonical: Path) -> None:
    # The fixture copies this repository's own CANONICAL_HASHES assets, so with
    # the tree in a good state they already equal the canonical ones and the
    # comparison passes. Threading `canonical` through is not bookkeeping for the
    # new required argument: it means the positive control now exercises the
    # cross-estate leg as well, and "fixture was not initially valid" below would
    # catch that leg being broken, not only the local ones.
    with tempfile.TemporaryDirectory(prefix="mbm-cross-estate-positive-control-") as temp:
        fixture = Path(temp)
        for rel in set(["index.html", "resources.json" if kind == "lessons" else "apps.json", PUBLICATION_CALLER_PATH, PUBLICATION_GATE_WORKFLOW_PATH, *CANONICAL_HASHES] + (list(CATALOGUE_PINS.get("files", {})) + catalogue_manifest_member_paths(root) if kind == "lessons" else list(LUNDYLOOP_CI_PINS))):
            src = root / rel
            dst = fixture / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        good = run_checks(fixture, kind=kind, canonical=canonical)
        if good:
            raise RuntimeError(f"positive-control fixture was not initially valid: {good}")
        if kind == "apps":
            for rel in LUNDYLOOP_CI_PINS:
                target = fixture / rel
                original = target.read_bytes()
                target.write_bytes(original + b"\n# planted unreviewed byte\n")
                if not lundyloop_ci_errors(fixture, kind):
                    raise RuntimeError("LundyLoop CI byte mutation was not detected: " + rel)
                target.write_bytes(original)
                if lundyloop_ci_errors(fixture, kind):
                    raise RuntimeError("Restored LundyLoop CI bytes did not pass")
            if not boundary_errors({"tools/unreviewed.py"}, kind):
                raise RuntimeError("An arbitrary CI path escaped the boundary")
            if not boundary_errors({"LundyLoop_Professional_OS.html"}, kind):
                raise RuntimeError("A standalone payload escaped the boundary")
            print("LundyLoop CI controls: real green / planted byte red / restored green; unrelated paths red")
        if kind == "lessons":
            # The fence must go red on a fenced path and stay quiet on anything
            # else, and it must REFUSE rather than pass when the file it depends
            # on is unreadable or empty. A fence that cannot go red is not a fence.
            fence_file = root / FENCE_PATH
            if fence_file.is_file():
                fenced = json.loads(fence_file.read_text("utf-8"))["fenced"]
                admitted = m1_transaction_after(root)
                # The red control uses a fenced deck the M1 transaction does not admit at its current bytes (wb-2).
                one = next(row["path"] for row in fenced if row["path"] not in admitted)
                if not fence_errors(root, {one}, "lessons"):
                    raise RuntimeError("the fence let a fenced deck through: " + one)
                if fence_errors(root, {"Science/Build/does-not-exist.html"}, "lessons"):
                    raise RuntimeError("the fence objected to an unfenced path")
                if fence_errors(root, {one}, "apps"):
                    raise RuntimeError("the fence fired on the apps estate, which has no fence")
                with tempfile.TemporaryDirectory(prefix="mbm-fence-control-") as broken:
                    empty = Path(broken)
                    (empty / FENCE_PATH).parent.mkdir(parents=True, exist_ok=True)
                    (empty / FENCE_PATH).write_text('{"fenced": []}', encoding="utf-8")
                    if not fence_errors(empty, {one}, "lessons"):
                        raise RuntimeError("an empty fence was treated as no fence")
                    (empty / FENCE_PATH).write_text("not json", encoding="utf-8")
                    if not fence_errors(empty, {one}, "lessons"):
                        raise RuntimeError("an unreadable fence was treated as no fence")
                # RULING wb-2: a fenced deck at exactly its transaction after-digest is accepted; one changed byte is refused.
                taken = [row["path"] for row in fenced if row["path"] in admitted]
                for rel in taken:
                    if fence_errors(root, {rel}, "lessons"):
                        raise RuntimeError("the fence refused a fenced deck at its M1 transaction bytes: " + rel)
                    with tempfile.TemporaryDirectory(prefix="mbm-fence-m1-") as scratch:
                        fence_fixture = Path(scratch)
                        for copy in (FENCE_PATH, M1_TRANSACTION_PATH, rel):
                            (fence_fixture / copy).parent.mkdir(parents=True, exist_ok=True)
                            shutil.copyfile(root / copy, fence_fixture / copy)
                        if fence_errors(fence_fixture, {rel}, "lessons"):
                            raise RuntimeError("the fence refused the transaction bytes in a fence_fixture: " + rel)
                        data = bytearray((fence_fixture / rel).read_bytes())
                        data[len(data) // 2] ^= 0x01
                        (fence_fixture / rel).write_bytes(bytes(data))
                        if not fence_errors(fence_fixture, {rel}, "lessons"):
                            raise RuntimeError("the fence let a one-byte change to a fenced deck through: " + rel)
                # RULING wb-5: a historical pair of the rename map cannot admit a move here.
                declared = json.loads((root / RENAME_MAP_PATH).read_bytes()) if (root / RENAME_MAP_PATH).is_file() else {}
                for old, new in declared.get("historicalPairs", {}).items():
                    if changed_paths(root, "HEAD", [("D", old), ("A", new)]) != {old}:
                        raise RuntimeError("a historical rename pair was resolved as a move: " + new)
                print(f"SX3 fence controls: {len(fenced)} fenced path(s) red / unfenced path green / apps estate quiet / empty and unreadable fence red / {len(taken)} at M1 transaction bytes green, one byte off red")
            # ORDER FINISH-2 manifest-pin ruling: 1605 pack members are admitted by
            # their manifest rather than by 1605 individual pins, so the expansion
            # must be PROVED able to go red on every way that can be abused. A
            # manifest check that cannot go red is a 1605-file hole, and this control
            # is the whole reason the indirection is not a loosening.
            pins = CATALOGUE_PINS.get("files", {})
            manifests = catalogue_pack_manifests(pins)
            if manifests:
                index_text = (fixture / "index.html").read_text("utf-8")
                one = manifests[0]
                base = one[: -len(CATALOGUE_PACK_MANIFEST_NAME)]
                entries, problems = catalogue_manifest_entries(fixture, one)
                if problems:
                    raise RuntimeError("a pinned pack manifest did not parse in the fixture: " + "; ".join(problems))
                member = base + sorted(entries)[0]
                target = fixture / member
                kept_member = target.read_bytes()
                target.write_bytes(kept_member + b"\n<!-- planted unreviewed byte -->\n")
                if not catalogue_manifest_errors(fixture, pins):
                    raise RuntimeError("a manifest-listed pack member's byte drift was not detected: " + member)
                target.unlink()
                if not catalogue_manifest_errors(fixture, pins):
                    raise RuntimeError("a missing manifest-listed pack member was not detected: " + member)
                target.write_bytes(kept_member)
                if catalogue_manifest_errors(fixture, pins):
                    raise RuntimeError("the restored pack member did not pass")
                manifest_file = fixture / one
                kept_manifest = manifest_file.read_bytes()
                manifest_file.write_bytes(kept_manifest + b"0" * 64 + b"  planted/unreviewed_addition.pptx\n")
                if not catalogue_manifest_errors(fixture, pins):
                    raise RuntimeError("a manifest enlarged to admit an unreviewed file was not caught by the expansion")
                if ("reviewed catalogue bytes differ: " + one) not in catalogue_errors(fixture, "lessons", index_text):
                    raise RuntimeError("a manifest enlarged to admit an unreviewed file was not caught by its own pin")
                manifest_file.write_bytes(b"not a sha256sum manifest\n")
                if not catalogue_manifest_errors(fixture, pins):
                    raise RuntimeError("an unreadable manifest was treated as no manifest")
                manifest_file.write_bytes(b"")
                if not catalogue_manifest_errors(fixture, pins):
                    raise RuntimeError("an empty manifest was treated as no manifest")
                manifest_file.write_bytes(kept_manifest)
                if catalogue_manifest_errors(fixture, pins):
                    raise RuntimeError("the restored manifest did not pass")
                listed = sum(len(catalogue_manifest_entries(fixture, rel)[0]) for rel in manifests)
                print(f"pack manifest controls: {len(manifests)} pinned manifest(s) admitting {listed} member(s); "
                      f"member drift red / member missing red / manifest enlargement red on BOTH the expansion and its pin / "
                      f"unreadable manifest red / empty manifest red / restored green")
        index = fixture / "index.html"
        text = index.read_text("utf-8")
        index.write_text(text.replace('<a href="/Lessons/"', '<a href="/lessons/"', 1), "utf-8")
        bad = run_checks(fixture, kind=kind, canonical=canonical)
        if not bad:
            raise RuntimeError("positive-control mutation was not detected")
        print(f"positive-control: PASS ({len(bad)} detected error(s))")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--base", help="Git ref used to prove wording/logo and diff boundaries")
    parser.add_argument(
        "--canonical",
        required=True,
        help="Checked-out canonical site repository. Required, and deliberately so: "
             "without it the cross-estate comparison does not run at all, and this "
             "gate would print [PASS] cross-estate static contract having compared "
             "nothing across estates.")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    kind = detect_kind(root)
    base_html = git_text(root, args.base, "index.html") if args.base else None
    # required=True stops a missing flag. It does not stop --canonical "" — an
    # empty string satisfies argparse and used to be falsy at the `if canonical:`
    # that no longer exists, so it would have skipped the comparison silently.
    # Nor does it stop a path that is not the site repository, which would fail
    # later as three "canonical reference missing" lines rather than as the one
    # thing that is actually wrong. Both are named here instead.
    if not args.canonical.strip():
        parser.error("--canonical was given an empty path; pass the checked-out site repository")
    canonical = Path(args.canonical).resolve()
    if not (canonical / "assets/mbm-platform.css").is_file():
        parser.error(
            f"--canonical does not look like the site repository: {canonical} "
            f"(no assets/mbm-platform.css under it)")
    errors = run_checks(
        root,
        kind=kind,
        base_html=base_html,
        canonical=canonical,
        check_git=bool(args.base),
        base_ref=args.base,
    )
    if errors:
        for error in errors:
            print(f"[FAIL] {error}")
        return 1
    print(f"[PASS] {kind} cross-estate static contract")
    if args.self_test:
        self_test(root, kind, canonical)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
