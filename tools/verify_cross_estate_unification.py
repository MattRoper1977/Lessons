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
    "apps.json": "bf2b9813c812f43847cc1b731766242fc316144b93592957e7cef0324b3b31fb",
    # Ruled onto the pin 2026-08-12 (Ruling 3): the deck install is a
    # resources.json edit, and the blanket rule forbade it the same way it
    # once forbade studio adds. Same pattern, same tool, same commit rule.
    "resources.json": "0bc65d8ab35e61c833e0dadd92702777589d9198ba996d95e6d8f2c530edf1a0"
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
    "visible_body_sha256": "76f45851561d8982b0fea2315b0ff703c5c2f52dcc40d9315eb33f57b0deb475",
    "files": {
        "assets/catalogue/old-ids.json": "539af073f6c3bbc99390b1963162039fec18e273e2fc05c76dab623d072091ac",
        "tools/catalogue/NAMES_ALLOW.json": "7df3fb29a4b624c2c870be65d41f49e6df211749aff06fb5f1528389faf53e8a",
        "tools/catalogue/PUBLIC_NAMES_MAP.json": "26ae02c86e41a4846e951c5220fee8d3c704a735485995b253a8e624db728840",
        "tools/catalogue/apply_public_names.py": "5a7b3c3a249f5d4f01bec91952315ecdca7180d6e7a858379d16e46841ea8c1c",
        "tools/catalogue/build_old_ids.py": "be1a596a3b1a1b9f7a89f9e86cc9c500d4def426c4ff60bab83e552cc4aa54cd",
        "tools/catalogue/test_public_names_map.py": "669edcb4920ffb9b1d21e30b20cee29f77c4c3c1ef8e890b296ada8061b90adf",
        "BUILD_ASDAN/Autumn1_W1-W7_2026-27/SHA256SUMS.txt": "7fd0d9cd981cf6efe7b466050d673e52a46484c7cc61ecd94ee74d618e19f12f",
        "Science/Build/v3_40min/SCI_B_W3B_Backbone_Detectives_Do.html": "b63a2a5d2ee9af25bf6f4268691a0b7809bc06c0089af7e8ebb70896e15f72fa",
        "Science/Build/v3_40min/SCI_B_W4A_Muscles_Explore.html": "be9d48215184b4fd9149009fe53d1a89bc4b833db74dffcc2fde5d3e654b44d2",
        "Science/Build/v3_40min/SCI_B_W4B_Muscle_Model_Do.html": "167892c2c9dcd31e35b07c516004510752df72a043e3d1a316c1bccb9db927f7",
        "Science/Build/v3_40min/SCI_B_W5A_Body_Needs_Explore.html": "dee3d6931d512b67f6831395a2c9134c11830aef917a4029baca68496649eeef",
        "Science/Build/v3_40min/SCI_B_W5B_Nutrition_Mission_Do.html": "4f9b43fd9b5ab03a1bd21c8a79e0ca8e65903ea7acf2cded6d9b026f9304f1b7",
        "Science/Build/v3_40min/SCI_B_W6A_Balanced_Plate_Explore.html": "8a4987732b7874c4d7fe0d16f8d6415ef851d2525136da69aa92136777113980",
        "Science/Build/v3_40min/SCI_B_W6B_Balanced_Plate_Do.html": "2227e2e5d82a97632374db0674d1e6fe421b7eccf23afb60e722a986294c7e52",
        "Science/Build/v3_40min/SCI_B_W7A_Food_Sources_Explore.html": "8cad0b6d07c245a47143ffc7e4b002ea73f51db611274982271585e6e4a9c2ac",
        "Science/Build/v3_40min/SCI_B_W7B_Food_Chain_Do.html": "9557217ff000cc0ab88721d128317260cce67fcc0f1c6e6feeb65b2183876a9d",
        "DT_Textiles/Teaching_Packs/BUILD/SOURCES.html": "0fd02232921de6a9ba61cec219e293759ab4f333626f34a6eaac6042dc0c03b1",
        "DT_Textiles/Teaching_Packs/BUILD/Teacher_Notes.html": "054eae73f87e69887d7b7980a5dd74b1eee6d81c2d6c6b789cbd2a6b173fda0d",
        "DT_Textiles/Teaching_Packs/GROW/SOURCES.html": "0fd02232921de6a9ba61cec219e293759ab4f333626f34a6eaac6042dc0c03b1",
        "DT_Textiles/Teaching_Packs/GROW/Teacher_Notes.html": "c721cf2684aba378823f44c8777df47e08cc72db91f61b5e8592ca707a04d771",
        "hub-health.html": "239da13cc387af4e141ef0b24cab65dbfda6f016d0e5de3080c5402825002c9a",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_Humanities_W3_Listen_to_Ruth_Then_Point_at_the_Line.html": "f07a23dfea6b4d573608ae59302c2d7d869f03b02c046d3b6b9c736fb5a4b7bf",
        "Humanities/GROW_W1-W8_2026-27/SHA256SUMS.txt": "a8d98dc2e118a8e93557a42fde106557b4ad52ba9a850db261c56d994d405ea8",
        "Humanities/LAUNCH_W1-W8_2026-27/SHA256SUMS.txt": "5e18338cd6c00e3393059e9dc8fff89910da5504f3c2ff1357aee4197d18ed90",
        "Humanities/Teaching_Packs/GROW/Week_10/GROW_Humanities_Autumn2_W10_Connected_World_Pupil.pdf": "df8534dbe5e2f4f9137923ae956728ffa516d32094214e7e456211067a6bfa9b",
        "Humanities/Teaching_Packs/GROW/Week_11/GROW_Humanities_Autumn2_W11_Light_Across_The_Map_Pupil.pdf": "33835070f716b7e44638e09f90907d7af3919c09d3bcfba79c9c5c0bd9b55fd9",
        "Humanities/Teaching_Packs/GROW/Week_12/GROW_Humanities_Autumn2_W12_Compare_With_Care_Pupil.pdf": "ca3eccdf00f07e846c4d3cc66972aae7d1b95f823c01ecf6e1605df9f52af108",
        "Humanities/Teaching_Packs/GROW/Week_13/GROW_Humanities_Autumn2_W13_Belonging_Briefing_Pupil.pdf": "c76f9dbb5e88e3a5e9502d2c738c0b7fb515cbc0f20ca5ad0a95eabc0732ca1d",
        "Humanities/Teaching_Packs/GROW/Week_9/GROW_Humanities_Autumn2_W9_Pinpoint_The_Place_Pupil.pdf": "7ca68c39318535717a7d5223746e0f7cbe1b86c0270448be91563e692e06372b",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W03/SCI_BUILD_A2_W03_L1_Pupil_Resources.pdf": "a9f155e6bb2a2227b7a9115964f925918345f38ab53a3c170af310f29f7a9341",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W03/SCI_BUILD_A2_W03_L1_Staff_Answers.pdf": "055c7a955b510a6fd31a057d71648bd5ebeeda88eb07a9cbd07cd6b7788f385b",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W03/SCI_BUILD_A2_W03_L1_TA_Brief.pdf": "230a8cd3b6e8a47435c60c4050579f05919936ff7841074e45d0ed59ba23e527",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W03/SCI_BUILD_A2_W03_L1_Teacher_and_Cover_Plan.pdf": "8d6a14d92995a6f600706c6982d758e301e944dcac0e17039507f220409f564d",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W04/SCI_BUILD_A2_W04_L1_Pupil_Resources.pdf": "37cfdea30a088ddaef52ec2ec100d1c079026f27c5d1a6c3f1ea522701337005",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W04/SCI_BUILD_A2_W04_L1_Staff_Answers.pdf": "734bc240b5acd72cbfd88ba43eaab145cb6ce69d480f71b0b5a9aacad017ef1d",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W04/SCI_BUILD_A2_W04_L1_Teacher_and_Cover_Plan.pdf": "b01fe34defee409a7e6481c4fe632cf1daa7d1f0ac72bb147d83312d5b6f122d",
        "Science/Build/SCI_B_W3_Backbones.html": "da0bd0458ef161d7f6f305b1dbe8fca9b436174e9727e9c3a69c475627f7abed",
        "Science/Build/SCI_B_W4_Muscle_Pairs.html": "fa5092b3bdbc59a7a6c6dd53a384263cf4e13d2c082281d648a2eb828d3a692b",
        "Science/Build/SCI_B_W5_Right_Nutrition.html": "440b1bf001b39ead565b2c3ea5c2a765235df9d4f07ac930fcb0d63998b0020c",
        "Science/Build/SCI_B_W6_Balanced_Plate.html": "3dc66f6ac52d80dc0a7437928bab7adcebd9fe809c40c2a6101676fc4101f216",
        "Science/Build/SCI_B_W7_Where_Food_Comes_From.html": "a1337f1325651ccfa7fd8a43ef66c1530556017b20b675eb1e8e11ee5a46e4e9",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W03/GROW_SCI_A2_W03_P1_Staff_Answers.pdf": "64d57a224cf3ba900b606ca569e6273f85876bccb7a26fb16b4bfde9ae4fda2f",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W03/GROW_SCI_A2_W03_P1_Teacher_and_Cover_Plan.pdf": "4416d7a1c9b4550f055f136ecbb93d4189bdd0d32c2f24dd912369d18b74aaf7",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W03/GROW_SCI_A2_W03_P2_Knowledge_Organiser.pdf": "0bafcf15a3ab204efca12345804ed4a87d44ae5c09c874bb9baeca01fcef7132",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W03/GROW_SCI_A2_W03_P2_Pupil_Resources.pdf": "a2c49a21829e80489c0942647ce6ccc555400a2c9d495d74df146524a411f122",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W03/GROW_SCI_A2_W03_P2_Staff_Answers.pdf": "02fdf8d98f6bb32777ac19a13ecc403c6144a3961bf21b6ef5ec470c8a125ed9",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W03/GROW_SCI_A2_W03_P2_TA_Brief.pdf": "526052b550c6e8b80bf9284abd086acf81a26c5509218d11a2757edc6d29adab",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W03/GROW_SCI_A2_W03_P2_Teacher_and_Cover_Plan.pdf": "0490da043c548b3f055ef5d0e81e1f0c31f8c8c8d1951644fe63500f8bc0c2e4",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W03/GROW_SCI_A2_W03_P2_Tier_Pack_Standard.pdf": "5d16d4ff437de9093225f5cc25f76744d2129f8d8a158a731646b8216d812505",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W03/GROW_SCI_A2_W03_P2_Tier_Pack_Stretch.pdf": "dd766c1e1973cabf45d4e7b0fd4ab1815e204e1e140fd0b4e8026dfc8dac71ae",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W03/GROW_SCI_A2_W03_P2_Tier_Pack_Supported.pdf": "3a5690c14cf9ab37807ce0a3c683fb292ddbec2156390c8cff536d167f3c3f63",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W03/GROW_SCI_A2_W03_P2_Word_Page.pdf": "928d677ca26a3f6c7b4c19b932174e9de42bc18681be113735b9106a03605511",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/GROW_SCI_A2_W04_P1_Staff_Answers.pdf": "a0af971e5ffd2210f0d6598a993173b1c74479d93817369f6b16fab7fb01f5b3",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/GROW_SCI_A2_W04_P1_TA_Brief.pdf": "dced38195c3626edf18e9cc66230c38befc54ea54d6abd8ba714f067d248adc3",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/GROW_SCI_A2_W04_P1_Teacher_and_Cover_Plan.pdf": "cd5e7b8ea1b66e741c052d89556f84de592af6d918f87de69b6e36a55b9ca905",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/GROW_SCI_A2_W04_P2_Knowledge_Organiser.pdf": "2e10f209f9893e30f4383c3fda11d878c59c5cd8c6098baeb8c7ec5042a9c9f3",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/GROW_SCI_A2_W04_P2_Pupil_Resources.pdf": "c9b1851c2151ec91778bf365e3d3cc6bf792cc485dc26438d3cce2881a277ed5",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/GROW_SCI_A2_W04_P2_Staff_Answers.pdf": "6e0223dbfcc7e73458ff47925e97f4de2aa129123ee6495ac5f09eab7f4467fd",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/GROW_SCI_A2_W04_P2_TA_Brief.pdf": "fa1b8d84a8679099c3c0bbfffd67c6b6f2ab904c9e28e84ab4b69eb7048ec216",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/GROW_SCI_A2_W04_P2_Teacher_and_Cover_Plan.pdf": "3268dba7eca736a0f7f761ce7a59db00df5d1712f4b68fdcfb0f0efda65d0709",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/GROW_SCI_A2_W04_P2_Tier_Pack_Standard.pdf": "951d55518394fdebe9cfa5f096ea30eac131f2a0ccf267e8adcc158d68f69168",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/GROW_SCI_A2_W04_P2_Tier_Pack_Stretch.pdf": "0270156504a40324e51940c822e3d6af5435135d3404b3b69af9abee7ca081c2",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/GROW_SCI_A2_W04_P2_Tier_Pack_Supported.pdf": "bfc60564347e1ceae788769affee56558ede5e53e22d54a6e8ef781b6959f05d",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/GROW_SCI_A2_W04_P2_Word_Page.pdf": "f291391dc0e07cbd4e4e70d37e7c08b6068811aae3cf49dd7cec4c746f107933",
        "Science/Grow/SCI_G_W4_Mechanisms.html": "11b7f6d89022a9498a81bd2befcf023d922f8eb437c2eb3deabaae9be4b8150d",
        "Science/Grow/SCI_G_W5_Fair_Test.html": "7e76e6297940e846defb24fbffa24c68b725508ecea469005138b788f5db3885",
        "Science/Grow/SCI_G_W6_Earth_And_Planets.html": "bb77172b4663ed0529410c62370dd86570f4858db22c31d8da7ad3d3e3ff0d9e",
        "Science/Grow/SCI_G_W7_The_Moon.html": "02d1a529e06f505850d28e74daba2220620751e1516351fa6a508c22834e5f49",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W02/SCI_LAUNCH_A2_W02_L1_Staff_Answers.pdf": "19c6fb9ae3b2b0ad90bd075c18ee9e4436a1471c9acfa099a774a733f8e37c86",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W02/SCI_LAUNCH_A2_W02_L1_Teacher_and_Cover_Plan.pdf": "7607b3dd2a8b79906b82fe89a181683e0dd02934dd45859cdd4dd9074b59e227",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W03/SCI_LAUNCH_A2_W03_L1_Staff_Answers.pdf": "ca0d63167dfd6edeceac1b586e0a71f42d66617b84faee35f565210ada11e885",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W03/SCI_LAUNCH_A2_W03_L1_Teacher_and_Cover_Plan.pdf": "7e5419941a99dcc61c1a55dc4a90ae0231f7c5ea17c9ed772af799ed22755683",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SCI_LAUNCH_A2_W04_L1_Staff_Answers.pdf": "da732f659be067405bf97f9f6e7831f92215463d25d2c960bc786096731e747e",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SCI_LAUNCH_A2_W04_L1_TA_Brief.pdf": "2d4ad182bb7c4aaa4db57a9fa0853902efa2b2ecd647715ad1b95856ac207420",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SCI_LAUNCH_A2_W04_L1_Teacher_and_Cover_Plan.pdf": "adf5ea452d991d46475d3a77b1817d2cb655f5cde2b79916c7cb62bc023d5df2",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SCI_LAUNCH_A2_W04_L3_Knowledge_Organiser.pdf": "8af573fd9345ad71a813f6e4b35ceb7fd287fc7fff52267beacfeaac998031af",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SCI_LAUNCH_A2_W04_L3_Pupil_Resources.pdf": "4fe0d56541f4f5a13ea722842b6da68665d114b4627325f300843b5f5b56c8cd",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SCI_LAUNCH_A2_W04_L3_Staff_Answers.pdf": "3792916df9c8d898eb190fb228e481bfae8716b1ba4e01c05e320487774e4372",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SCI_LAUNCH_A2_W04_L3_TA_Brief.pdf": "b2ef062c167a403237fc11bd3f9c60fedeb9136ac4cdd30db9307dc80fbd95ff",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SCI_LAUNCH_A2_W04_L3_Teacher_and_Cover_Plan.pdf": "3b0845b1a422e84ae6334707cc83799038a4b84582109520920542c10ae6c6b6",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SCI_LAUNCH_A2_W04_L3_Tier_Pack_Standard.pdf": "5110523487d43e834894e2452cec622832449196020501c699b2e28a30276620",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SCI_LAUNCH_A2_W04_L3_Tier_Pack_Stretch.pdf": "bccd0178c1267283ffe10bf791163f147eba0867a5aad10e0fb934277ebe7006",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SCI_LAUNCH_A2_W04_L3_Tier_Pack_Supported.pdf": "d8f10476a644d8fca8b3c4ae988dc0bc995d1b0dbb162b22cf12da5adc093d8e",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SCI_LAUNCH_A2_W04_L3_Word_Page.pdf": "0927f8ff35621bede6fd069d7a47632a9f0e60323f36e314e0fb58b93f6636f2",
        "Science/Teaching_Packs/BUILD/lessons/W14A/BUILD_Science_Autumn2_W14A_Autumn_Science_Review_Map_Teacher.pdf": "378861dcd772200c633001ba839184f60378bf604807830c505d9bd30d778747",
        "Science/Teaching_Packs/BUILD/lessons/W14B/BUILD_Science_Autumn2_W14B_Autumn_Science_Evidence_Teacher.pdf": "4547110fab0bf33f52ffaa6c0a92b9fec0faf5fcf58f15ca754f567d9e716473",
        "Science/Teaching_Packs/BUILD/lessons/W15A/BUILD_Science_Autumn2_W15A_Fossil_Formation_Story_Teacher.pdf": "43cf90be260de5eab3fe373261bb5cf89a9d02773b5a744ba3c71509dc735fce",
        "Science/Teaching_Packs/BUILD/lessons/W15B/BUILD_Science_Autumn2_W15B_Fossil_Formation_Evidence_Teacher.pdf": "f49316a4f3791804a9d02a6f60f06cbacf2405035d1b49103206ceff5d0f5105",
        "Science/Teaching_Packs/GROW/lessons/A2_W7B/GROW_Science_Autumn2_A2_W7B_Autumn_Science_Explain_Check_Improve_Pupil.pdf": "2053f06c3dc9cf1a1702df98abdc96cc79478e698baf3bf59bd1827379e166a1",
        "Science/Teaching_Packs/LAUNCH/lessons/A2_W7L1/LAUNCH_Science_Autumn2_A2_W7L1_Topics_2_And_3_Assessment_Review_Map_Teacher.pdf": "21be6100d43551f6e924923bdd87c886bb20a64044c3593379c270546d15c1fa",
        "Science/Teaching_Packs/LAUNCH/lessons/A2_W7L2/LAUNCH_Science_Autumn2_A2_W7L2_Topics_2_And_3_Evidence_Task_Lab_Teacher.pdf": "88f9f33d3131fd2835cdb16eff43476196e905e83fe9d43df8154ef77c7b47fb",
        "Science/Teaching_Packs/LAUNCH/lessons/W14L1/LAUNCH_Science_Autumn2_W14L1_Genetic_Conditions_Frame_A_Safe_Research_Question_Pupil.pdf": "af5ce77fe82891da1423bbf15116745423bb193e07d5d803d4693d83c86a9417",
        "Science/Teaching_Packs/LAUNCH/lessons/W14L2/LAUNCH_Science_Autumn2_W14L2_Genetic_Conditions_Triangulate_Source_Evidence_Pupil.pdf": "a9bbd8f5875c75a5693c94801a244b5d7ecc7036b44c8b599bce4b456c17a386",
        "Science/Teaching_Packs/LAUNCH/lessons/W14L3/LAUNCH_Science_Autumn2_W14L3_Genetic_Conditions_Present_Evidence_With_Care_Pupil.pdf": "f2ad39ebd7b5929bdc15aed344c5f80ccaa1f6499732a66122995aa501287ef8",
        "tools/mytools/day-prompt.test.js": "93416b66536d9b0f668fbd7dbefe89aedaf0beb5e5c4d3395fa47a0cb0c3400f",
        "tools/mytools/spring-catchup.test.js": "c87207046f5972b524369f71c9e74638bc1bb37a009df02995d1b9b0956f27b8",
        "tools/mytools/spring-readiness.test.js": "93ac9e241817dbc4e579898c0ad9e8eef6a349e2c6270044908bd0f190c2e49c",
        "tools/mytools/tuesday-panel.test.js": "78e02efb3de5092594b26bc03f3d0f568194827ea0dbe9505564b2b1521182f4",
        "tools/mytools/lesson-verdicts.test.js": "2cb8a25d010ec86c243ae7bf96f2ac34a58d8884ddf08f243384f319098fead7",
        "_sownb/CALENDAR_2026_27.json": "1a99bac148910225ddcd09a9ecc5247819bb31686180d20b7e71edd793a384ea",
        "_sownb/TERM_DATES.md": "de70a1f03dc0bcfb759524a14c0997f7ffc775d1208cba6f0035ba7c67df9c51",
        "tools/mytools/spring-links.test.js": "9cadf59e8d0968392213a0894c3bb0b027829bd7eaba3a65a015ba4674a98980",
        "tools/mytools/finished-early-cards.test.js": "d5d6d1fdc8efc9e7d6acb51b7cdb4d8ec5719c3dcdb069c8494b57e47069fe18",
        "tools/mytools/class-names-keeps-levels.test.js": "a337baf3cecf9e75a0913e16068301cfdd3394f92534f2f145774ecc9c50ac15",
        "tools/mytools/class-names-two-tabs.test.js": "07e448bc3c117747660e5addae3676935e9e6c98174c6fd55a78519463a3cab8",
        "tools/mytools/class-names-pupil-left.test.js": "a327df97599f9aaa7e84ca4c4a4a65a49dc418ae591ba08f8e1c123a77580f26",
        "tools/mytools/packed-card-words.test.js": "94a00f76e7d346ef12b27f5a677c6c1a72aaa8b408fd66f06b3b2c803bb0d2f2",
        "tools/mytools/old-tool-forwards.test.js": "72ad026221d85e3bb5f7762c57776cf6678492285738f4a2cbffa09021709584",
        "tools/mytools/old-app-bridge-closed.test.js": "a4f404316b56cdcc3607f27fba4e207b31a386ac5062f8520cae6aa35bb8125a",
        "tools/mytools/february-set-periods.test.js": "925125012551fdf792ad18e7e05822dc0d0aa80328b751919c285211ce8165eb",
        "tools/mytools/spring2-lessons-in-spring1.test.js": "69eb03202f11ebd97c9816ee6657580ff9451d7ae913c55b0245ab0ac15378bc",
        "tools/mytools/print-count-and-hexagon.test.js": "dd28f846f975f25d3839ea77f3538ec1c4a58a2bc251923172ea585d4b03b97b",
        "tools/mytools/spring2-packs.test.js": "453c1547ebcd931d5a68a1d8cfa232cdb2f8f9c98128d9050d426ca2125ef51e",
        "tools/mytools/spring-term.test.js": "54cd03da8e8061427932c24ee5a7a8b785da058f76c44c1023ad8fae4796582c",
        "tools/mytools/spring-teaching-queue.test.js": "945b10a944954d0bcc6829c6398f2cade05fc6702dce8739716f71714c721579",
        "_sownb/CALENDAR_SPINE.json": "610aeb1a1cd34858c216a5aaf7c899d06b0099f6e9a30cac226a2b86748b7ee6",
        "_sx3/SX3_PASSES_LEDGER.md": "7f81038f4c08bfaa0601b7d9354bfa77200dd39bf627120d2df4450ab42a2fd1",
        "tools/sx3/pre_ci_catalogue_sweep.sh": "9848b9e4e9ccab0bd8225d26d7ffa4683c59c249bff688f33c5d665671d9f818",
        "assets/catalogue/display-titles.json": "efd858098095ffc14c6603e43e80516f69fc2a3f64951b97094204eaedbbab9b",
        "tools/catalogue/build_display_titles.py": "02c273ff45b553708e6cd770d6ecb0647d925548be911c6b7fe1370061f458e8",
        "tools/catalogue/check_display_titles.cjs": "ef27c6fabcafd05015ba988ee99b0906cabe1a519c1049635ee92b7e7c361ce1",
        "tools/catalogue/check_display_titles_browser.cjs": "0c193780f901cf4d3b7013819a7488567bf7ce40a75d05dbe43c7a6971877344",
        "tools/verify_lessons_chips.mjs": "c1930865005698a8d1e3f3eed3df9792e3385a9f2beb70d22fbbd40ad41f78a9",
        "tools/mbm_adapt/adaptive_teaching_lint.py": "8b3c82b5dee7d8b34a22ae9df9d19baf7b5b0381289380a02fb3f61ec2f00cb8",
        "tools/mbm_adapt/README.md": "26de882d7426de753d2725a9fd0ed5629456beee29ea8b92f1ef124d4b4c9663",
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
        # Site #1068 changed the Lessons hub wording. Use the newly admitted bytes verified by the live run.
        "tools/sw2/check_tokens_inert.cjs": "fa152e7e5ef0a65f754e46fc0bf6b54e6ee6dac7f8f737b7cd49b35038161a17",
        # RECONCILE 2026-11-24 (ruling thread 24 Nov): lesson-order.json rebuilt by tools/catalogue/build_lesson_order.py; five
        # stale sourceSha256 values left by b072c487 (#854) now equal their pages. Digest taken from the rebuilt file, never typed.
        "assets/catalogue/lesson-order.json": "2e7514bdec45d54060581e6843e13c5e3b709eb10843bbdfd457c3ad236079b3",
        "tools/catalogue/build_lesson_order.py": "eb36963a4195463457e6a3cc9d1b056c4c2b23b906c0193f060e230acf838e3a",
        "tools/ux2/hub_gates.mjs": "d24a3551338a24073630792520e3ed1487d823c6394059268e23d48525b0d57c",
        "index.html": "0e33b9783334c733202fce0f5b8c75b05d388614566c6da068e878ac157a65c5",
        "Science/index.html": "37a3791bf7a8c208e8f9023e39c22cff34a8d6df91e5ef6c349f0a5f27fe990d",
        "Humanities/index.html": "ec66de6066f453b0f5f3d45099568123dc72db449999b7284e554e8d7feb5ea7",
        "humanities.html": "2a850f3ff6e8e90a68a47dbb342f075c7de254727da177102ead66de3d0f6419",
        "pack.html": "42935782c353525d28b9263a90a8c48e4b5ca764226444edfa68d6f664862be1",
        "assets/catalogue/public-words.js": "72265519f0a8004c06afc83818fd1aa8dd69ec1da5f84b1cd7858779d0efe9b8",
        "assets/catalogue/pack.js": "361c4fc61faa81e8645647edd53e45fe41c3cd9ee4fbff6181f15f8fcc5692dc",
        "assets/catalogue/pack.css": "ba6c5c84bcff84c023f2f10ac345a159f48ea97b2e8eb542cb3e56435204d63a",
        "assets/catalogue/pack-notes.json": "e5a898e3d1e4a6812ca7eb7b4feddf3f494c66ca9d5c7565cd326e12dc577ec9",
        "tools/sw2/pack_notes.py": "a81a187002a69bcecca28c9c3130f546e1aae279d5af92cf750a6f9fb04c8fe6",
        "tools/sw2/stamp_pack_page.py": "7d751c25a0a00a1602388537df236c0f79dee6facd31be15fc6e7bce38512149",
        "tools/sw2/check_pack_page.cjs": "89f6a087381c5a34342dc5738f67ad0a3d9f4bc8cfb684da451125617a606235",
        "subject.html": "4f907064c51e6013c99d6cf3e405871bce2dc1f3b202cff40980aa72a186bf0d",
        "assets/catalogue/hub.js": "cb8ee54023ef8d2c478c28f224859156b414c6b0cc02c326591ca8fc983b00ed",
        "assets/catalogue/hub.css": "1f9ac46a1d7876963e5d143e18d8375f798a1344d16c806e3b14fb1d8e145d64",
        "data/calendar-spine.json": "4f5da28ccc6fc47e890dcf056501d565678b2c6880190c4432563e81bf3c41be",
        "assets/catalogue/catalogue.css": "59abee137c41a8a015e42cf0b32d20b7f4e5fc8e3d236a1cd735322386bf8569",
        "assets/catalogue/catalogue.js": "a0fd3efc8356377effad7249be7222984ce92947a8143259148851dc399de5c7",
        "assets/catalogue/lesson-navigation.js": "0485f3e27ca7de77d6a492ff6d919a70306ec2a723f0c4c6ffdfa4fb5cebae11",
        "assets/catalogue/science-shelf.css": "b2b1eb328662d841add139ccfff107f985f17373f1ee82b8762475663097ab60",
        "assets/catalogue/science-shelf.js": "a59fe0c988a5de7d614afc6a36d7dacf14c6e3fa92c732740442e4914d00f356",
        "assets/catalogue/terms-and-styles.json": "04f4e81b3f019772e42fe405659dcb3ce7158fb94700fd24af502608d95146c5",
        "assets/catalogue/science-shelf.json": "56390dfd787e1d24c3b0b5f2a2177e4256a05ee3b6c02e204dfe986a7c27d9e8",
        "assets/catalogue/humanities-shelf.json": "dc205c81c6627392e97433bea97ec89e50bd1cc831bdf1f7f21f1efad21e610e",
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
        "tools/catalogue/restamp_evidence_sha256.py": "63737e9b407845195b3063c43659a604c295614e52dc0fcfdbfa8cc2b8efad0a",
        "Science/Build/START_HERE.html": "acac26140f5aeef22292e6ce3831fa61aaf5e62432cc3998b340918c8bfaee7f",
        "Science/Grow/START_HERE.html": "d2bec305dec3212215c6f599cad3925c571f9a34ca6e85268893c8ed142170dd",
        "Science/Launch/START_HERE.html": "10b46e7cf26e3aa4b7f1fb4758a039bcbec7000bc2ec8d30dfe3ce0e0b966353",
        "tools/catalogue/SHELF_SELECTION.json": "3e93eba98592d24a6d568d33cf7b4b683007603f7340370c4a390d49ee118d88",
        "tools/catalogue/HUMANITIES_SELECTION.json": "8956628812fc66ccbc9f9bf100ea35e06f46f3aba330923967310954ce517941",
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
        ".github/workflows/watch-main.yml": "481408175fbc55f42f9d753212bda46fe55b211fe0471ee73af1a977d77e3aaa",
        ".github/workflows/v6fin-w7-r1-r7.yml": "e7c3ff84c2f72d9e24797e318827b78a582f0d5b2b64399bb0a44502482bcff2",
        "tools/verify_v6fin_w7_r1_r7.py": "28ccdbbea0accee8a00b9415ae3fa5cfeb99b3a1fa9d6d61336a281f4042e6ab",
        "_sx3/FENCE.json": "74968424f5140f92633a7185e2e2e5f95f5335fe2e4edd57705adae3e95f696b",
        "_sci/HELD.md": "2443f349c9cf1784e1e91ed1e93851e04cd50795403a5c1310c07946aeedd07e",
        "_sx3/RELEASE_LEDGER.md": "7660093eb5e1466af2b4edbbb8766994b5f25ec98e9b582798c34117609f6188",
        "_sci/WEEK_TOKEN_DISAGREEMENTS.md": "2ece32469fe9212d22dad5cfe7741b7f6cd06bba5429cbe74cb52185161c2858",
        "_passhumd5/CHECKS.md": "53128441515e578baf2e756bf9e49186d0ad95ddc44675f8f02104d393a79d83",
        "_passhumd5/build_text_index.py": "6239cbfed4f5a6b239655de67bd20aa4bd377205806ab479a23578a85b5eacd0",
        "_passhumd5/scan_gvocab.py": "01baaadc2d96cc06e7b458dc19b9734d96d84291e2d1b5c8ab43b08ec43edb58",
        "_passhumd5/p0_cell_map.py": "82d5786ba53cceedf35565ddebee3462c5e33a82536e4376ec73f635539a9158",
        "_passhumd5/CELL_MAP.md": "7c99de6f4ebae890cf2bf989bfae0298fbd3202dd41365a674e079d7e41c57e8",
        "_passhumd5/RETIRE_LIST.md": "ae6243ef7e517632d7c7c24e9196d178cc15760b250fb5fc591e5f12b65d3fe7",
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
        ".github/workflows/glv3-verify.yml": "fb7b79a8e5e0eb8b0834e7a6b0d3a11f332d7f85f1d1185e866c488947fe42a9",
        "_glv3/tools/verify_change_boundary.py": "a560611de186f0c65e8362dd797f5a5fb2a17167723d54b5974140dfb8bf6779",
        "_glv3/tools/browser_verify.mjs": "737ad30f297e061407161743f017614179cc6c56f1c9a3904bbe7c98df38c888",
        "_glv3/tools/chip_gate.mjs": "6e5d07c0c4a4855442c09c4c6ae259acfbbe123c8bbb9e643eb21c980c562a67",
        "_glv3/tools/catalogue_membership.mjs": "4d7ab03e23ee0d3c3fc934f4f0a901afc61169754db099f4f5c24dd9cce058ec",
        "tools/humanities_resources/SOURCE_MANIFEST.json": "fdb8ea668129be8e4f2026d6ed19f04ed9b5c1515d55e53e640160c81c447f63",
        "tools/humanities_resources/DOWNLOAD_MANIFEST.json": "4a6303c089094f43fd5c236526380474f7b9692b99c222cf38375917f1b42292",
        "tools/humanities_resources/CONTENT.json": "2e59238d307a882bf8b6fe5880df96a505d8a90dcc7f8550f11637881b7ed0ce",
        "tools/humanities_resources/ORIGINAL_MEMBER_MANIFEST.json": "ab80c19803884fc73ee0c9284385b694a85a5240b49a81fb8d25bc4267aa85af",
        "tools/humanities_resources/build_resources.py": "6f4cd8e2c05d1c6befbd8e4394e93fab616c7f4abe8f37ae0329f5048362947f",
        "tools/humanities_resources/check_resources.py": "4ec87c509f872db0067170b6f08a518488f9a7c2ef1f08a9ec6e340752f47778",
        "tools/humanities_resources/resource.css": "1aed9aaca0d73a4b200c4e5d0977e73f4e906c747d7340c7a62f4197a8344bae",
        "tools/humanities_resources/resource.js": "ad40afed95490bfcce92dc062da46e1b27bcb96bdc80e37eabdfe02bf6ffc446",
        "tools/humanities_resources/RETIRED.json": "395c4f6151b8c471e6bac8cebab062d69a0c14dc00dac3179a3e763d684f603c",
        "tools/humanities_resources/check_print_content.py": "a0b4f78bfb8198485e1197403ad863b6f5718127802a3f16880885c79d5d3497",
        "tools/catalogue/TERM_AND_STYLE_EVIDENCE.json": "16ce7095bd9fe1fabf1f9f16b8c4e3e35236008460a079193aea55d95a4a75a6",
        "tools/catalogue/TERM_REVIEW.json": "183145c016b8b6ee72c4b5a5cfb981de7614e9fb36de5fd293a65861efb6a16f",
        "tools/catalogue/SCIENCE_WEEK_BINDINGS.json": "9fa98ad78b0bd3c3f3ee15f88a7b2fd40eea810e6c9fb65ee93b3c5192888071",
        "primary/year5/science/autumn/forces/Lesson8_ExploreGravity.html": "20047720bf1d309055abdf232d341b6fd99b833631efa0bcbfb3dabed9671196",
        "primary/year5/science/autumn/forces/Y5_Forces_SoW_and_Plans.docx": "ca36cfd92f1c768ea66f0eb748d47e6227f67569f77b5472d0da13d03f92f2e6",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_HUM_W1_People_Special_To_Me.html": "030be544f76147106e1a7f817ddca11142fcbaef168c28ef2397316a069f384a",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_HUM_W2_A_Special_Book_A_Special_Place.html": "1030a2fdf175961cbfd8edf9e1cfd36d6e88cd3cf45fbb2841192ec166c683d3",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_HUM_W2_People_Who_Help_Us.html": "7b90dbfb9e82e1a4d20dda3703e68086c5367643bd3b58c8533e97836dc80521",
        "Humanities/BUILD_W1-W8_2026-27/BUILD_HUM_W8_A_Festival_Of_Light.html": "a91c419bde53ffefe77b17db0e8ebb9973b4df447690c6a41a94c76210a654f5",
        "Humanities/BUILD_W14-W20_2026-27/BUILD_HUM_W14_Festivals_Display_and_Reflection.html": "bf14c15092537d25d1b067d5cc32bba8b5ded673e2d8247b352b0431c8abbe59",
        "Humanities/BUILD_W14-W20_2026-27/BUILD_HUM_W15_My_Week_Timeline_and_Caring_Stories.html": "97e71086dcda835b431f9cf94d545f802429faabbb0bd76d26a30987c70ae8fc",
        "_sx3/CHASSIS_CONTRACT.md": "7bcbd67432df1edcedcccacffbeae56b16ab933cea6dd6ada761a263781930d8",
        "_hum/EVIDENCE_LIMB_CENSUS.md": "df23b7d642ee17411814d95f68104bbbc6f55adfe071d4572fa119d83536e535",
        "tools/hum/evidence_limb_census.py": "299d637d527f81808943f58bec039e51f4b930b25b62a1ad3743ba6346a23481",
        "Humanities/GROW_W1-W8_2026-27/GROW_HUM_W1_Beliefs_And_Worldviews_Around_Us.html": "5f0c64ac4b752a1f8f40b72077cb1ac5e0a08617a799161cf75ca64686eeb42d",
        "Humanities/GROW_W1-W8_2026-27/GROW_HUM_W1_Migration_On_A_Timeline.html": "dbf44fe5be6e352cd6210d1b7426c15bfd4e00dd6f02a9f1643ab41d90ee75ce",
        "Humanities/GROW_W1-W8_2026-27/GROW_HUM_W2_How_Beliefs_Shape_Who_We_Are.html": "7ff19a7790d290e29b61d6e7552989020ccaa02d45f39332bb62378d75a850a8",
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
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_HUM_W1_Belief_Identity_And_Belonging.html": "a0c74c54c24b7a295889b6a56fcb1b1accc0a682bea0a4fb80ce976194c714cb",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_HUM_W1_Migration_And_Identity_In_Modern_Britain.html": "b965d521d918cd24408059c8d940966c16c138f2a8c40fc51860e2f8d67ea9c3",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_HUM_W2_Cause_And_Consequence_Of_Migration.html": "c49b62b36952fbe4da9cbd19dfc7401a628ecbc423451a188fa3fd9b55d8dd0a",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_HUM_W2_Two_Worldviews_Side_By_Side.html": "9b9fa2cbb7dbf4374af393ae4e5e4e879a07750378022e22ec80db6376f92e75",
        "Humanities/LAUNCH_W1-W8_2026-27/LAUNCH_HUM_W3_Can_this_record_prove_it_Classic.html": "42ccf04fafa30fa58d78717e5ddd0e46494fc780ea8bab92e5475c82f7d5cbbf",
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
        "Humanities/BUILD_W1-W8_2026-27/BUILD_HUM_W7_A_place_in_the_group_Classic.html": "20adc2508864d62b6fa4f9566b05b66a7033774ea277216163df5c5373b8c6d3",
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
        "tools/hum/admit_transaction.py": "5170d7c9315f8193dce7ba20bc1af34d06056b6440ac3596fbbf3a66c09e6325",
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
        "tools/catalogue/SCIENCE_CHASSIS_CENSUS.json": "37f21583eb78e11db28ebccd0dae05cb2968de0d4f4effffe27d466fc50f4185",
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
        "Life_Skills/Consent_Aimee_La.html": "fba7cf591575cee56f8c8d0ce77d2f03062a4331452c3ff59049310da2780243",
        "Life_Skills/Consent_Aimee_P2.html": "9f2c79180c0e6fafda27db94028c53576e3095f80b8b950bf20aa2c6336f1f92",
        "5_6 Local Choice/Rivers/L1e_Final_Briefing.html": "36c042c860537077496228e60939250cff49f9026a69c225b1a4d74d6424156a",
        "tools/liveteach/lt-pick.test.js": "2dc2ed2e3cd21c315f4dd3d7b9000cf6a4b05b299cba8941a5f64db138e76c98",
        "LIVETEACH_LT1_CONTACT_SHEET.md": "364c10fc887179c0ae28bec0919146c64f4ba5960026b213d732263c047cf98c",
        "LIVETEACH_RESIDUE.md": "5a18069638e4bbfb6a4da111f68e4ac3a17f5de4c8aead731d718f794d89e400",
        "404.html": "08abbae83ea2e304b14ff8470651fb75de7f5c0edd2a6364ad739afcffaac53c",
        "Build/README.txt": "84aa743004ececee3d3e9aedc295f0afc0f686124dd1b2f2f422b38c7b282a61",
        "Games/Cup_Final.html": "0eb50a25eb3b107388cad05b92179e024928bf718cbcf004c5f0f492b03472d7",
        "Grow/README.txt": "9c2c46c4ebfb56c1ae99c7c20ee2bb73a623a3525c8f3daedf718599b7e7cfc6",
        "HANDOVER.md": "b2e4979f17db2ac9dcf2ed8eeb3461ffbdba19ad8713a40b33388132c18381ce",
        "Humanities/BUILD_Scheme_of_Work.html": "87769767e53a21544429d0b5ab7717f7f2cc30edd8a8e077af02c100e9cf1d98",
        "Humanities/GROW_Scheme_of_Work.html": "180504260c1ff98b2596eb6e74226c0dacd291e6567b1a5fa80cf5967b128e17",
        "Humanities/LAUNCH_Scheme_of_Work.html": "fb64b82078bed7b3b3f46833f171cc24ac26e16fd2440a9c1d5d114cacfd93aa",
        "Humanities/Pathway_Tracker.html": "64f4f5d260e9de82135ab8aa55837c26e76df2a78eafff03387938eebea4d8c3",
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
        # 27 Dec 2026: the companion guide takes a plain file name; its links follow the Life Skills pupil voice folder and two dead ones become text.
        "LundyLoop/3_subject_guides/pfa_assessment_companion.html": "63425a213462ea2332140d4b7eaa373829069e7b95d777019d1cde63582af0d2",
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
        "tools/science_teaching_packs/check_packs.py": "0ef54affb26bfbbb8a4cacb780c99e50e77a03f680417b1a3dfdbbae3fdb5297",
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
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W03/GROW_A1_W03_Pupil_Resources.pdf": "74b89a85ae290c7a92aaa294b63cc11d95ad910104736514f0b5e1d0ed06e478",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W03/GROW_A1_W03_Teacher_Notes.pdf": "ca45b2898bbdbf042eb133888c55024f773f45d6ab8eac0776e3b9fd7f811853",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W04/GROW_A1_W04_Captioned_Model.mp4": "f8508413835f4f6b7da9560df5a34be4576fd28103321fa87dde8e02548f24b8",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W04/GROW_A1_W04_Editable_Pack.docx": "8e59d4a336e345822969c7d278507d0b87d82258f19a2f0e8d0cb69b245d2cc9",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W04/GROW_A1_W04_Editable_Slides.pptx": "f91ce4ef835e9d92a9568a4f461c4bf0488eb79c9eedd01530da603c731d3f9d",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W04/GROW_A1_W04_Knowledge_Organiser.html": "5e07a502976e39e47f86b48d32a83c578670c2da5f4096571d1931f97f03fd08",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W04/GROW_A1_W04_Knowledge_Organiser.pdf": "756a7d988c9b4557214e294ebfe609350faa3574b608b8e1acf54406a89cce60",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W04/GROW_A1_W04_Lesson.html": "827586049083e26f9cf0766a714503f9811328364755c71ff6095a2b56160889",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W04/GROW_A1_W04_Pupil_Resources.pdf": "dc0063c6a349deb1e5fdf7334212d3fbbc7599947f5c6df7cc5b5820c1f3aaf1",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W04/GROW_A1_W04_Teacher_Notes.pdf": "484edbedd4f36b652e9edbb678392653226c76dcf7ad33d8d6e2cb3fa782c617",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W05/GROW_A1_W05_Captioned_Model.mp4": "d7901902a1df8f0427406ef698a7fc00080139c11f866935cba3b323d8e2f4e7",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W05/GROW_A1_W05_Editable_Pack.docx": "43deca2b5d9cb14440ef2766e061f3e290ffc73771ba31e551afc5305a30f71f",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W05/GROW_A1_W05_Editable_Slides.pptx": "563437d8138ef940fd094ea27502eab86ec37223e5bfa418b79c806b1e6ac4b8",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W05/GROW_A1_W05_Knowledge_Organiser.html": "0048c8d0598c8eacdab502d66b52aea2d2e8ba8b9608ad020cb88e3c8047bea3",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W05/GROW_A1_W05_Knowledge_Organiser.pdf": "54c070b18901980996718efa64cf0a26a638cf68bc9008d58bedf76d805b4fe3",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W05/GROW_A1_W05_Lesson.html": "5afbf764a5ed15a8d4676cfc5c6b44738ccf1faf04f2d070f46e327f59eb1df9",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W05/GROW_A1_W05_Pupil_Resources.pdf": "1629c9c31a3fdc5fb126a6f5b2d6a0a6503a358ae73ac5a426e978eb048eb0aa",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W05/GROW_A1_W05_Teacher_Notes.pdf": "ad9fc3e249146af8f50a2dd68680aa097b7e50be02f5aa62d036e01e467dd6dd",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W06/GROW_A1_W06_Captioned_Model.mp4": "48d1104447ee11372b61673d71ba3057d4495c125c0f9b54411f0e729fcec5f2",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W06/GROW_A1_W06_Editable_Pack.docx": "21eee128ab8ecc639e32f0d068c1cd5ebf532d11c80ed0a10aa1414e0cf76bbe",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W06/GROW_A1_W06_Editable_Slides.pptx": "eada084af4c4f1c5e337f1121487d10165a13802a2f4465f5d4c06978f722d92",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W06/GROW_A1_W06_Knowledge_Organiser.html": "3ca5600ac5639520240bb60edc07715d7157b132056173dc971d829cc629d52b",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W06/GROW_A1_W06_Knowledge_Organiser.pdf": "bed02b4dc5cc31134965d6ae14f33463ce27f98820789306f266333b726cf5d8",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W06/GROW_A1_W06_Lesson.html": "5a14e462a87c9a741f14f709efdf6d0bb4974358e5b86812883a91e0387c8e39",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W06/GROW_A1_W06_Pupil_Resources.pdf": "05a3df175825afcbee8c0d2b0b930f73202ed48cfa85e2cf446926879e890231",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W06/GROW_A1_W06_Teacher_Notes.pdf": "6cd6af07cc07ec35202709612498fd108441519f91fac5459294e7468c3dbfec",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W07/GROW_A1_W07_Captioned_Model.mp4": "1bca4e415328a017f3494bf4d4b7db779544b01173cc07e07562bd5d19b34464",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W07/GROW_A1_W07_Editable_Pack.docx": "55518db545be873b113a766f5f2184b3d75e8f092e2533d7c6e4c980c3c26965",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W07/GROW_A1_W07_Editable_Slides.pptx": "d852d22e6cc2788dca4d284b4bd31122cb60f1d6eccb382014746da0fb1add60",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W07/GROW_A1_W07_Knowledge_Organiser.html": "decc5a8f6a0710d77bf59a9f545e207a29caa1f87442af93b6299656c2d6787d",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W07/GROW_A1_W07_Knowledge_Organiser.pdf": "a15d9bc8ef7b7b8e3c144df48337926e3d3965b4a15d70d0055ef15777d41a17",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W07/GROW_A1_W07_Lesson.html": "f168ce4cd63b189ff6ba819cbaf744975670ae1a54230bb6b147f87b8325a7bc",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W07/GROW_A1_W07_Pupil_Resources.pdf": "95731f0c7778302038af6829e4f4f843fa33d9093fbd78cc09b1a24b6e316e7d",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W07/GROW_A1_W07_Teacher_Notes.pdf": "c0c7129f507d9ae462fdde108823ade704edb5d435c4c1919d408843647d1380",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/MANIFEST.json": "6cd175cc1cc25fcc69dc579e7b1750545d7fcb1cac849196ca72134b8708b766",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/READ_ME_FALLBACK.txt": "be8efb425b2248d5b755d816383d8854e0fed26d99b108bbf898b5f68d96695b",
        "Humanities/Teaching_Packs/HUM_Autumn_1_LAUNCH_Reviewed/SHA256SUMS.txt": "480587877c978b6792d8107131157de7264cfc8b38743ae3eba36abf36cc66c7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/SHA256SUMS.txt": "e02a5e9c69a4f89c89db97f9cfc021f142ca391d7ea3ed063c597d9090c934db",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/SHA256SUMS.txt": "2b4b67ace56960017c5f7128de2489a9eb78187c3d62b773cf343c0bdf6aac0d",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/SHA256SUMS.txt": "f274ad67757070e6417a75b44785903f6577398bb59fa455012c586ed5f206b5",
        "Humanities/Teaching_Packs/HUM_Spring_1_BUILD_GROW_Reviewed/SHA256SUMS.txt": "ea6408bea002de712ce88b86ef3a9bf8c10ba9883ca07f9672dd1cd7ae26c09b",
        "Humanities/Teaching_Packs/HUM_Spring_1_LAUNCH_Reviewed/SHA256SUMS.txt": "bc16f31e639bf89b0c4bc14ae07439f5aacf0a646d7f4639a6d66e51bce86f9e",
        "Humanities/Teaching_Packs/HUM_Spring_2_BUILD_GROW_Reviewed/SHA256SUMS.txt": "423cf78757820f83ea54bdb970d528649179a719d9fd75a3b059075dbaaeade0",
        "Humanities/Teaching_Packs/HUM_Spring_2_LAUNCH_Reviewed/SHA256SUMS.txt": "50cb5d58839fc4942693a01850a137497a4361bb467a4ee3b658d86793ac74ca",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/SHA256SUMS.txt": "ccc10683c49aaaf9fc3e57b34f6e1a90d77ef3eeb72c9bd716fcc40a8cf00cd9",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/SHA256SUMS.txt": "871fa30a1d1355372c39218f3794a082a8823a5003fcde28c2683ccf5ce3c343",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/SHA256SUMS.txt": "1aef26713d7bb00458ed20e3b76c5ccecdf3ba703786cfef073b7893c3a1d913",
        ".github/workflows/cross-estate-on-content.yml": "c4633ce892f0c8c585dd55663f563912c8ae1953b745f1ea4b626f1f5c81aaac",
        "tools/humanities_resources/PUBLIC_LABEL_CHANGES.json": "07d313864f568b9546fb8dd3fd390db3e7700ee96cef23d4b70cdc6c90db3702",
        "Science/Teaching_Packs/BUILD/SOURCE_MAPPING.json": "7e30e48fc01940656077ed1932c3132c425ddca908c73db6f0b409b5e8664988",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_W3-W7_DOCX_Collection.zip": "2482706e4f9c7e192287acfd02e7c09381597a1a9fc772c9d39fe630eba5a3aa",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_W3-W7_PDF_Collection.zip": "b3116412bb38368b96c0236e2b41902deb76e96461f1ca1c3fb134d878f842f0",
        "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_W3-W7_PPTX_Collection.zip": "592f59c2ccae4f9531af5296eb30064c8fee92c44ba2b896db8038cf2a93dce8",
        "Science/Teaching_Packs/LAUNCH/DOWNLOAD_INDEX.json": "e2907a8f829cde9c8ab4b8f012cd49ce89daac86ee09b2b3554da07bb0aa4d89",
        "Science/Teaching_Packs/LAUNCH/Pupil_Worksheets.pdf": "40b4561e417afebf2cae6a5eae1ade45859a9dd462bf69e8dd4135c836d3f7bc",
        "Science/Teaching_Packs/LAUNCH/SOURCE_MANIFEST.json": "3bbd898b418638248906d177138ec8bf0232753814f07a837ee50b6b08f3b9a5",
        "Science/Teaching_Packs/LAUNCH/START_HERE.txt": "2b7b55ab005abea12229d54ef4f8f5389cd6c0714078284537844e62b69ac3e0",
        "Science/Teaching_Packs/LAUNCH/Teacher_Guide_And_Answers.docx": "407a1c8c72112dded2dc9c89d3a73c6b5834cabcb743d8bd6f436c412ef1656e",
        "Science/Teaching_Packs/LAUNCH/Teacher_Guide_And_Answers.pdf": "f359887eabd99b868f1741b65ddc0a16b0eb2d5909d127f166926aa877657fb2",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L1_Microscopy.pdf": "411edd8b048c842593c1121f8bc834e5317d37a7a14e63750eba2b9b37429f88",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L1_Microscopy.pptx": "a68b061201d1fe625fdc94bfee4fa2fdd0cc223557c24a959999cac21c195d50",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L1_Worksheet.docx": "578c8ea466beaef599c1d7f903a47356548b775352993f87ac73d714a97d8b86",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L1_Worksheet.pdf": "5a19b3f2ca31014d262fed5fa07132b1fb13b28faa10c64b896eaee3f12a6450",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L1_depth.pdf": "005e8b95cb519d392b039cfd83aad453f4658b6e8e8aa64033a8b3bf8d92f301",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L1_standard.pdf": "82063ab1b999b329d78a05d9cb26080946bbe2a7dcdb8e5173e6ccc79a9f8496",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L1_supported.pdf": "cc8711966739a08fcffd0a83101a6447b3df3b0f467e97a758716ea20c82b2c1",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L2_Magnification.pdf": "26f6f2663f3a38537d233a9c94861408c0a23ab01770ec64be8cb0c0b8c811ff",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L2_Magnification.pptx": "1fb4bd94df2a29ab0af72db475b8929bdb22aaa9cce4ee4a5bba89175f897286",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L2_Worksheet.docx": "910725485910dc58e2b030f28b0610e31a7c4b2891422ae67816799ca544e710",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L2_Worksheet.pdf": "1f619b4d341c9a2a339fbace64d0ff0ad7511bc3fd29ef07efc9f56f58eb6b3e",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L2_depth.pdf": "cb100881ed59102fccd6ffefb85fbfbb984d20658249cffde5f3f0ad1bb832aa",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L2_standard.pdf": "9ce05f7ee4e095294ea461fdd5f838ef4ef9f0783842898d36468e2f7aada8ac",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L2_supported.pdf": "7b56ab3c793ac029fd751fd279e542e74fa42f9a01bf99fac3708177b38559ed",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L3_Scale_Bars.pdf": "9acb60d205a4e7a4c83a146b7c2a4547d540e9eb5dc6cbccca7e70e0e55f830a",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L3_Scale_Bars.pptx": "ebf8d69debb79a17020e22a0b234ad5300319bd9d149e64f2996526db507a441",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L3_Worksheet.docx": "77497a489ddc7c0ff48ac4a208832e28b6022f20de6e1ae225d59b27c6d78d92",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L3_Worksheet.pdf": "ffec01cd95a2ef8d9e1aa87d8b5e07f99d938b5bc7a6858c357388374f3bac8e",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L3_depth.pdf": "53184ecb48997a1e102ad0903760a103522c6adaeb52b1c112759b9c2209e435",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L3_standard.pdf": "ac051b2f92d89fdf77253f8edf3c4429fa89d398d40d0ee2606cf0f02d22b260",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3L3_supported.pdf": "e0e52afc7e76fabaf33ef82f3704f1d0eec08bd0fb4097c72bce38468f4aaed0",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3_Weekly_Plan.docx": "0ff2731c3812884f5662f488a0eedd24f4e9689a9a58800125416d0666c66ecb",
        "Science/Teaching_Packs/LAUNCH/Week_3/W3_Weekly_Plan.pdf": "b2827f23371b7874d89245a7dd75e410cb7e9f45beb43ee564988a7d9a000de5",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L1_Diffusion.pdf": "0641dbde7d35b8d98332c864eb419b7f0d18610b79e96c2439c5cd741803f6ec",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L1_Diffusion.pptx": "a61a92cb908959617c5e62440bdf18c8fce41a5a5c91eb348086d4fc687b32fe",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L1_Worksheet.docx": "587d0c554d8f496b13bfa4f35cd91e4fc6e5e9618059b73cf2a5a9131e2ada75",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L1_Worksheet.pdf": "9ce702ccc29bfb3eecf02e6f73df2de5cb96a6e695962e79fb49c8ea90ce414e",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L1_depth.pdf": "e4414be692a08830b502d4565df44f3e92a3f01f0acfa014eb04d4da3638b7d7",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L1_standard.pdf": "1559958acc64bc63d89be2aad107ecbfcd9790ac2197999e8f7afa841ca18938",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L1_supported.pdf": "24b69c4457b50caa801d8f4ab70a2a7ab09a94e6332d9f933fb26b9a0b39452d",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L2_Gas_Exchange.pdf": "b3652f52606f1fc860735976363e37b5224327692d32a600e7acdc56ab62359a",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L2_Gas_Exchange.pptx": "6cb8a1c32ebbe00111b4ba7187f992a89d367864d5f80bd518525016056cb66a",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L2_Worksheet.docx": "ce22594dac00e13df8b079f3c16f0abfe44f2c821d85162206eddcb454291082",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L2_Worksheet.pdf": "52574a3978cdc979e213f4f6f895fe8b375514b306de19844486297190b972cd",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L2_depth.pdf": "e47ff950834a3e008590d3e3aacd023035099c9a690478937ee898f27230ceed",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L2_standard.pdf": "00a824d2d52417a7fc1add1376937a9a55a6cae32c160f00491997044e41649c",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L2_supported.pdf": "bb56237271dcaf6c0ea670f2f1d35b31299d4b07afbd02b18e21b2e3dc4513e7",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L3_Diffusion_Evidence.pdf": "61ae806cd59bfd578a9a231bf59bb85082718dc8b509b0e55eecc95a5679478c",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L3_Diffusion_Evidence.pptx": "4eee78c7dc875371151c4a2309b1539c894a04e63d8b635676c825ca401f8834",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L3_Worksheet.docx": "f98364c37342b2c7e1d8852b3e9480c56608087c553509d190c246264e3bd55c",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L3_Worksheet.pdf": "7c788728303715a6d3801eea275715dc127bbbda1060fdb5a3059ec0fa3f6ef1",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L3_depth.pdf": "8110273a50fa1e3ee30af9634015dd60910d01c274f2747dad22de7e1c43571f",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L3_standard.pdf": "1bbcbea02fd6a38295d7cbeb4e750cf90794a1376ef38a0d8f46e64419f7facd",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4L3_supported.pdf": "a1eb3480ff04ec86f2e2bba418f200fd29c831f419efb28ce8caa1fa0e39b8ca",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4_Weekly_Plan.docx": "8908c707b8a70a5ec32231750fd2997c72803de0be7c140266753597cce870ee",
        "Science/Teaching_Packs/LAUNCH/Week_4/W4_Weekly_Plan.pdf": "b51e3e4d7842e2eb79d1d68746bdae2815890a729c2392f746425eb7fbc8d4a1",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L1_Osmosis.pdf": "c480c3dded76690daf3a246be25c46638de5591b2c376e42fb19d9f4c7016558",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L1_Osmosis.pptx": "710ae7a5ab374e599d710279e21984619f6f2acd958ff06c4365080fa8467f32",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L1_Worksheet.docx": "9a46502209db857d1ef7cb407c65e5cb0fde6877ce225f55bb88b3dbe4bdb81b",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L1_Worksheet.pdf": "533ffbba83bc6a18cb44a9af3723e727af41c73b0dc7becfd8a4684ecec2f769",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L1_depth.pdf": "153c07f6d4174b9ced5537a34cc39e0129dc9fca4ce86f30710d5fe0e61abebc",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L1_standard.pdf": "c450cb8ca0c00a54c088790805d1629f6225fafa7f20f2ed85e231980e12b23a",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L1_supported.pdf": "ddbdaab0499efb7e0407d7085c8768c032d130b0e0945efc28f423113f955773",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L2_Osmosis_Investigation.pdf": "45f9117690a893731d768d95778a635d7c6b6d324b803c383e4020dcf14f879a",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L2_Osmosis_Investigation.pptx": "dfb1a60077b8bc34cc5737c1f4551a18f20b65d3b42acd3161abdac911dc4735",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L2_Worksheet.docx": "78f94b01728e94f2edc93bf884018c84a411e71f9db8b7035d02159287895a2e",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L2_Worksheet.pdf": "e96884229cdc695046cb0fe6960404e4407da72d0d489cd3fe43e3613e59af53",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L2_depth.pdf": "a9127c50279abc4874aefdbd6e78d02da91aa0faf5d861820173558a263505f9",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L2_standard.pdf": "6c80296e85da6fe98231d1ed4cdaa56191c6ec1962ccf247badc85186591df01",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L2_supported.pdf": "bd98b8c86d0dbd4bf75e2c19c20413250bbac9f976bdaa42698b69cab230134a",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L3_Osmosis_Data.pdf": "5ff00817f0e9629d974c4a260116044f986978960a46554bb6d32f3798dfd980",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L3_Osmosis_Data.pptx": "59bfe0fa66da6413fad107598fd5eab556324da67068d343d7024ed9fd96c4d6",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L3_Worksheet.docx": "a88ec8ac1d32332cca655187aa319c387a384da783f4f8a5328775bad6ab1b48",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L3_Worksheet.pdf": "2f45e3db7c25cb4be482c47a3ea674baab297ab8fac06530152dc710050eb6a8",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L3_depth.pdf": "11d54d8a1c7b08056ee672e0c393b4c423d9e487cc473ef5b83888fe54a0e1b7",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L3_standard.pdf": "29abc6f371bb8ea82846b3a8a8e8eb3f5b4d2cd641eacf4c91c3cfc298486857",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5L3_supported.pdf": "984c6ecf259beafe41c77e60af240495f6f32715dd1c2c7ece6121888bfa0e10",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5_Weekly_Plan.docx": "dc6175157f80ed060f6dc829204758b6ca079fc3a7d0156648a495a31bf77a11",
        "Science/Teaching_Packs/LAUNCH/Week_5/W5_Weekly_Plan.pdf": "9d9f05619d7368418e717af6dda8158786f025fa217639090886a2f0ced4126b",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L1_Active_Transport.pdf": "a877671f4bce8b6ec20dbdffc31005d7a8913420a21e4a50521bf46095c56ab0",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L1_Active_Transport.pptx": "6fc2f87c44239ffb9b6e84a692c27f463bee58ef6e88eba54dfd19009b6646f3",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L1_Worksheet.docx": "a0db709628b013be34cb431640a4d6353c08899275e69c7048ee9eb5906556e1",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L1_Worksheet.pdf": "dbb36ee694301b2454c5d25784899e39f4c8645bb24a4323611c118da2ff3091",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L1_depth.pdf": "0d645d463c3440e8f162066073976948d17113c3c04b9a1389cc9936e352e434",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L1_standard.pdf": "3cec9853fcbe51f60e2fc49d51ef01196b9dbc7255813485666bedd8c64b3730",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L1_supported.pdf": "e31ae68717e48acb5d1a49c466a319aa4c4d9e896ea2ada6072f94123d68ba19",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L2_Root_Hairs_And_Gut.pdf": "8e48afe3ccca498f510b45c3a0cbecb63c4ba943a425294a00610b8f0bc82a49",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L2_Root_Hairs_And_Gut.pptx": "7127955eb2c1e2f38541286be5d238ad9c26ba8c35dbd1cc3c3ee27aecc71592",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L2_Worksheet.docx": "ca371afe8188dea2a79b4f8d01dc6d443382395bb0f753bc52ea0f34753a4f85",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L2_Worksheet.pdf": "e2ae0ea71b98613bfa02e4ebb00931c3cf00ebd0ab1533e9dd9c0be49a254a4a",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L2_depth.pdf": "46dc11aeeed02b38f81b2deee28c89adf809c261a0828d65d0772ff80f3ec0d9",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L2_standard.pdf": "4b18f94880cd466e663925c6b601697d3d47c68f63b21aeb98efe5581a9c822d",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L2_supported.pdf": "2e454bb29b5debe12fa5dfc89951bf473822ae664cf1f96e1f7706e78832fde6",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L3_Compare_Transport.pdf": "7ab6dcc9e5b8b8174eb9c9fc48a384e1d6d518b81562f0fde795976b998b02eb",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L3_Compare_Transport.pptx": "5c36b70c325b6102025f253d2664d1589ce5820758006dbb50e634bd8a1bcdae",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L3_Worksheet.docx": "ada63ec53ae3feada8f75a624f3a1e4c7b20dc22d02866c53fedaa6033cedbf1",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L3_Worksheet.pdf": "67908331e90ad45815a5dfab1391fd1f58e1b21636bf9ee50c85a4571b0f20d4",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L3_depth.pdf": "dea895c6bad53c4060b1bc15184a21631285451d8a820a0a7ee4903a13b386a3",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L3_standard.pdf": "28b4f3cab0a6dbfce5d2e72c7e63be6c983a4a65ec5b8b4b8e93221174e2ff57",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6L3_supported.pdf": "71e97b4a48ae5192af0075a4b0be4fad52d31f1432e78a5c559527179be25b29",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6_Weekly_Plan.docx": "b6b26aafedca7a02a28881ab8c00e9a07a333e5cec4c7aa21a648ab6545e098a",
        "Science/Teaching_Packs/LAUNCH/Week_6/W6_Weekly_Plan.pdf": "0d00dc615fd0dd0de39caaf8b3075a720662d2ea565850fef0ad56fa2ae6f707",
        "Science/Teaching_Packs/LAUNCH/Week_7/LAUNCH_Science_Assessment.docx": "504dbb695495660c2141b79f01e7cc71457a9d4659595ff55c8b610cbc7c110e",
        "Science/Teaching_Packs/LAUNCH/Week_7/LAUNCH_Science_Assessment.pdf": "eea71d1a3b9a105542fa566a1c39adb0cdba3fd138d84b64ff25985275838af9",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L1_Review.pdf": "e2899621b752d69f1cf73da996cf698e7875b041da0bc1663686740578c0ba1c",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L1_Review.pptx": "a820db909139c864f44133b2f461acc0fc49b3f3eb77f3c59b5c3f579e73dcb8",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L1_Worksheet.docx": "25d14dff4c4f6e4ab56609b9af1e67597270a970e85151db273ffe98f2631aea",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L1_Worksheet.pdf": "7b307bef4e082bfdf7225530b121095810480ce52761068a21843cc7c412c096",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L1_depth.pdf": "7427ebdc876c5bf9ba137ee6b2b30f44c6e3cb791e9c70900bae83ceb980c0c1",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L1_standard.pdf": "f6cbc794175f8c62cfa3098b1afa6374fde6d94997dbc416df5a4dd5dceb7008",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L1_supported.pdf": "633dbf208b8c32c18e5985bd5e09c8e29234ce1533c584fe0a0b073d8fa7513c",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L2_Command_Words.pdf": "61617770ba69ea6d85fe37533191878c61d54aeb526f8e9053daebac0c415531",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L2_Command_Words.pptx": "305f7a0940b08a66a5963acc5efb07827c256552bdaa6158f0c0ce966b88e250",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L2_Worksheet.docx": "7c25d67a7c637c567f447aa655fd272ff6f1efe7dcdcd54c7dc40c77e1e1f887",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L2_Worksheet.pdf": "2742657e67b01f9fda32b27ff1704239f0e45fc5f4d445561dca3f041d37d2b0",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L2_depth.pdf": "59eca019f32fd0dc59f1cd9b153a4a4d337d419bf970194217edb58bd5ad754f",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L2_standard.pdf": "895a72d288f1041ea15c9ee7d91713cae7aa8dcdb7362c4ef6f7467964afccc7",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L2_supported.pdf": "be095c3778f0bde0f3f36a41cef54cdd7b3a720c44ba1eca17ace9007c297723",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L3_Assessment_And_Response.pdf": "d01342b1d3f5a7950c5459591199fce745083f4cdaf99e4f292379e9a1cf03b9",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L3_Assessment_And_Response.pptx": "6097b44ad6a0321335fac1bb72c3de07f0ada203431c36cf40156097fd7297cb",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L3_Worksheet.docx": "9d7b617f9ab63a6f7dbdf05ae27e7f089a907f88d41889fcf441140af86fb101",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L3_Worksheet.pdf": "0343a92d5d13872a021e14e334086f513e9f645ca14a9059e381d13e50b92acc",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L3_depth.pdf": "177602c03c56f61bbd03cd4b537d21c4c22dce607e85c322954b675490195c42",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L3_standard.pdf": "1499987c069be0d685c72ddfe9e3b5e021df258002a52244a470e4c3e7dc7dd9",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7L3_supported.pdf": "c5ee897b1129bb86eb0813c08af7df11bf4f42e4b70f5b79c7ccc1402ee0f770",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7_Weekly_Plan.docx": "499928095b9cd9aaba5f0b09a40d101ea40f98d41b574ca0f1fc410a50688605",
        "Science/Teaching_Packs/LAUNCH/Week_7/W7_Weekly_Plan.pdf": "4ec297f090a8d5983b03a7ca23b866ef0e166c0f603f0963fa7c7dab075dbc35",
        "Science/Teaching_Packs/LAUNCH/Weekly_Plans.pdf": "5bfbdf746dd1b83c93ca12c9c5f10f5f8051be30ed4efc1344caa49cac578dc9",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W3-W7_Complete_Pack.zip": "2c4e45a5cb2dfeddab2eab0894250a9bb23e11f8558a7a1b41181ab861de6829",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W3L1_Lesson_Pack.zip": "2635ad9fcb128c7e100f3f0270c72394809dc2a4e6d5a1a484ef09b7fd50be4f",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W3L2_Lesson_Pack.zip": "51b8d2a4e8e79ffc71eea2aa0073ee7c7d8ed738a88963f6da8730e8b01b2efa",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W3L3_Lesson_Pack.zip": "ff7a9c6d7175db2be41b96bb5df27ec9dfce144ea7fda1f9e2eb998bec89b997",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W3_Teaching_Pack.zip": "33d73973583e1a66e28610c7081801a697f562889d91e330290105de06d97df7",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W4L1_Lesson_Pack.zip": "681efca90ccd4fe7143578e9771c905f0f90cf2e7688c6ac5ff0ad94014e24bf",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W4L2_Lesson_Pack.zip": "66f6e1a5c82175bcbeb6c103dda4b166067ddedefe75a48c1c9e729ee04244f2",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W4L3_Lesson_Pack.zip": "af858882f4eb585529e7a96934c5d874c52d6564e3cf6c6ca3023d6c484abf53",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W4_Teaching_Pack.zip": "f83dfca777feae79489aeb521135864304f62d1ff38bc4978659af316e7d00c5",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W5L1_Lesson_Pack.zip": "f9d699fed947c921f5fe17cf5a858b7b7de3436ef6f7ec3a88fcd0b0b8b3569f",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W5L2_Lesson_Pack.zip": "88f02bb5be1377604ac31ca5249925790f74fa255ac4c3ccc9cdfd76f945fd12",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W5L3_Lesson_Pack.zip": "1a9dcea48a1aac5e576148f0d908e2f2a5823f1e1747860019a0c8f20750f3a5",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W5_Teaching_Pack.zip": "339d9b737ef1b0023fe12803e83bd4d41c196afccc0c52344f6b83fca8f4a1b7",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W6L1_Lesson_Pack.zip": "0f62f3d193e36443328ccf553b15bba3f0e75ddc8f76b2a72f8333035d317fcc",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W6L2_Lesson_Pack.zip": "58a424aacd37371cfe42911a82d08e36c674aa36b700811961648a43d2c13de9",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W6L3_Lesson_Pack.zip": "71dc842201fd627ae1766ede91dba65acf183514291fbafcc49cf3717f06aa93",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W6_Teaching_Pack.zip": "dd36acf680333cc56b54bf6dafba51c6eb00a85801a6333cb9c6613c5702ba12",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W7L1_Lesson_Pack.zip": "db6a470dc5e60cf36f75bff48167943f4e5421a681927ce424928db27ad822ed",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W7L2_Lesson_Pack.zip": "164e9da79876bc77853614b679b45597894b8c25802b67fe8dfda02ff781e98f",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W7L3_Lesson_Pack.zip": "28327f9ecf4367a3153a16d04e496433645c16a59bc55f46d2646f7ba9f9d985",
        "Science/Teaching_Packs/LAUNCH/downloads/LAUNCH_Science_Autumn1_W7_Teaching_Pack.zip": "0f97ddebf0447024b936ed8c5b2053afcd8578911f64e1a2e1c560d2c3db1ad6",
        "tools/science_teaching_packs/refresh_packs.py": "1c9c3e0a4d79323c115015257c9a6adcbb69cf229e7922b14dafcf06bdc1fe58",
        "Science/Teaching_Packs/GROW/Image_Credits.docx": "b7fe4b107695458bd8138170b0c98d14adddfe156871bd228db798790dbf3786",
        "Science/Teaching_Packs/GROW/Image_Credits.pdf": "651dcd9f749c6cfb5ffccd73eb9ffb14a57f8ff8a8860f348969b34114396f86",
        "tools/science_teaching_packs/check_hub_browser.cjs": "6338d249ff058a168078efc9681b9fb8a31643ea0092752598a9fb8f02c8781a",
        "tools/science_teaching_packs/VISUAL_REFRESH_QA.json": "3ce5b90abaf89fc5a2a4085791bb16e09667545cf489a985c1c525bd7698fc80",
        ".github/workflows/science-teaching-packs.yml": "b7d8d1f291d05b9397d8e221a16295fb506991c5118fb24d5d66da3ef074018f",
        "tools/stale_evidence_sweep.mjs": "17813c59e3752fb9843374a302895d0d4710fb2c749d29af81a77873ff9d3677",
        "Science/Build/W8-W13_2026-27/SCI_B_W8A_Sugar_Labels_Explore.html": "74d17d4e0f6873f094691daa753539f8a351887160beea6a8a8d727bba864d2d",
        "Science/Teaching_Packs/BUILD/lessons/W8A/BUILD_Science_Autumn1_W8A_Sugar_Evidence_Read_The_Label.pdf": "fc9ba726c94177000d872c28e3c7db3812c268d6552e936a316c38654a95a0dd",
        "Science/Teaching_Packs/BUILD/lessons/W8A/BUILD_Science_Autumn1_W8A_Sugar_Evidence_Read_The_Label.pptx": "d93b814710bcf57ece951ba0aaf82ed41320247571ec48147e26a5423b3c07e3",
        "Science/Teaching_Packs/BUILD/lessons/W8A/BUILD_Science_Autumn1_W8A_Sugar_Evidence_Read_The_Label_Pupil.docx": "be71bc9be6c6d9c23383ee35ec739df80830ad5e336e7095098deaf3003a6d64",
        "Science/Teaching_Packs/BUILD/lessons/W8A/BUILD_Science_Autumn1_W8A_Sugar_Evidence_Read_The_Label_Pupil.pdf": "25544b193963f552a1511ac17bd5b5353cbeeca71d6788ac4deddbc61f905dc4",
        "Science/Teaching_Packs/BUILD/lessons/W8A/BUILD_Science_Autumn1_W8A_Sugar_Evidence_Read_The_Label_Teacher.docx": "7932493b683f1ac4ab7fbaabef8f55ec13e0db311dc63334788dc88e9fc5d099",
        "Science/Teaching_Packs/BUILD/lessons/W8A/BUILD_Science_Autumn1_W8A_Sugar_Evidence_Read_The_Label_Teacher.pdf": "8c9984c7683196b03a8acdf90764d7136f390f4fb0e28211077eb4184311f5a5",
        "tools/downloads/offline_pack_browser.cjs": "017782ecf949ee7c3030c4f872c2c532e0178ccb03cc39c8c636acf257623a95",
        "tools/downloads/prepare_pack_browser.py": "24446fbd47fa0a8b4de2ae1f79185206ecc042ccc72dfcdec8076c3bc38e9ada",
        "tools/downloads/test_download_pack.py": "e92134b5766893b784f58b95c7239c404e1481b9a3363f57de3e3d37fb0f687c",
        "tools/science_teaching_packs/check_build_sugar_browser.cjs": "f0b3b44a025131f16d2085f26ca7a2d9d19e2dbb58a6d692d309a49f3d3a1f2c",
        "tools/science_teaching_packs/check_build_sugar_pdfs.py": "62f8d1d1989be600374fdae1dbda9c7ebf407711cfb572123a3f9c31c4442a03",
        "Science/Teaching_Packs/web-slides.html": "f31f09d03f5d8c417af1745b38309fa537afb8bb4c6a08f387db3349d9e1cba2",
        "Science/Grow/SCI_G_W3_Friction.html": "508f1967b6481671dafb149d7177b620b194074312cee0dbdd30553c166b634a",
        "Science/Grow/resources/GS_W3A.html": "e5bfaf2bc70912aeb59fe9a2eb1032d86c7a473a1059ba782fee1be7b3513dc1",
        "Science/Grow/resources/GS_W3B.html": "fb6580bfd1e02d82627d60e1c2e08c3a34b227d0cbe760545502a8e51ab91208",
        "Science/Teaching_Packs/GROW/SHA256SUMS.txt": "1c01dac097e562a5bfc4b25dd5aa2f9d57bc9df7bea2048b405a646172a0f176",
        "tools/easter/SCIENCE_ORIGINAL_TARGETS.json": "70c36c0cc8126616938e28b9edf1d3e91bcb30b25bde30afb521f8d41cf57c22",
        "tools/grow_resources/CONTENT.json": "d8e39cef0051046bee5f1044e0cf2e412b3b4ebf8480361d6ddf298b667a6903",
        "tools/grow_resources/BROWSER_TARGETS.json": "2c7b75baca7bc4536a740ba49b56d260895e29e574285ed9b0e7e66d339fd859",
        "Science/Grow/resources/GS_W3A_Worksheet.pdf": "edc59c311565a830cf1bbaac60ae856646b9a8ff641720c11081a3cc6d3c20c4",
        "Science/Grow/resources/GS_W3B_Worksheet.pdf": "aad5936d2109efdc619a3138bcd64a89139d57b21e590bee2e6a85d79be8ee1a",
        "Science/Grow/resources/GS_W4A_Worksheet.pdf": "ed890b103a9cb8a375640bd29a97acd8bf08b5cd27ec6009faff9eeef4dc1ccf",
        "Science/Grow/resources/GS_W4B_Worksheet.pdf": "cf98747dc77819a8c2bfd7c952fe015143944229ac606ae0d958b8630551dfd3",
        "Science/Grow/resources/GS_W5A_Worksheet.pdf": "3cef206f535587162c7c526f24893e359672b3435a80cdfd1f809b83a91943ae",
        "Science/Grow/resources/GS_W5B_Worksheet.pdf": "fde64bef2f50d8ab31517ba564ce6cd441b950577734383bbbb49b80a07487fb",
        "Science/Grow/resources/GS_W6A_Worksheet.pdf": "0f538449466df103574539d5574d3afa7fca0ab99e3030cda4fc980a6fb54854",
        "Science/Grow/resources/GS_W6B_Worksheet.pdf": "3298c186beda247da6d72d014cabecf02b7d5078bf37ce132039e21dea2495d7",
        "Science/Grow/resources/GS_W7A_Worksheet.pdf": "81b08750f767b48d5d8c6fae26180dcdd2705e0bf390d79970d608fa1bff2383",
        "Science/Grow/resources/GS_W7B_Worksheet.pdf": "1f5b7b3402c8beccffe41fb9f7d1b54ed2ede4033a7a074e4a6432225d7506ca",
        "Science/Launch/SCI_L_W4_L1_Diffusion.html": "563e0bddc7049afb1dfc7245b1810da5094c19bca8027a08bbaf4c26d5a0dc54",
        "Science/Teaching_Packs/LAUNCH/SHA256SUMS.txt": "07622ac070a271f744063db2591f01b187c1dcb65d5dde99e7d32996efe25f3c",
        "Science/Teaching_Packs/BUILD/SHA256SUMS.txt": "4bdbeb6751612a51cdab69a4ef00a5144ff9342f8dac634b5979d4cac5835c00",
        "Science/Build/W8-W13_2026-27/SCI_B_W8B_Autumn_Science_Checkpoint_Do.html": "d322ddd9f668ad164c9628756aacc1c3b227c055d984bdd31ff8b6b0ee4357a4",
        "Science/Grow/W8-W13_2026-27/SCI_G_W8A_Day_And_Night_Explore.html": "a5c6fb99587b2d9d715b116cfe7b0c706abe186bd386cc23b72f4fb2b5984493",
        "Science/Grow/W8-W13_2026-27/SCI_G_W8B_Day_And_Night_Do.html": "32c49a121b8d9ed7f2af13c038117bdf4fbb0e9f23232f91a0015040843d6a00",
        "Science/Launch/W8-W13_2026-27/SCI_L_W8L1_Enzyme_Action_Introduce.html": "125bd365d7c46d62b3867ef226c3197e715d6d6834895ca1e228e5219d1dfa0c",
        "Science/Launch/W8-W13_2026-27/SCI_L_W8L2_Amylase_pH_Core_Practical_Explore.html": "cd724ac40006a40abee3b6bc958f6fcdb3c44af017ad2564f4a601154c4a65c6",
        "Science/Launch/W8-W13_2026-27/SCI_L_W8L3_Amylase_Rate_And_Topic_1_Do.html": "d415a934d0ab0e0de37b8f75bcfc5a3c3410fb8cdaf8ff1b187400cd3d1f75c8",
        "LundyLoop/1_whole_school/Day_to_Day_Desk_Sheet.html": "3d5fc8fe3563ed7e7d00df8a022b1888ef6f427579a607944c81594454311062",
        "LundyLoop/1_whole_school/Whole_School_Reference_v2.html": "5d23f9bea424c84383db9d711f86b9a3905fe0c8966fc81a6fbf37b00d268ad0",
        "LundyLoop/2_leadership/Impact_Framework.html": "d2ede4fa93500dc48af37b8464ea85fa597cf2896042ccfbd43f3e78ae765bdc",
        "LundyLoop/2_leadership/Impact_Monitoring_Crib.html": "81768b7b14461872d2219b80a5c3e20f6d7b00ba85e4c60a60f86b9c3f825154",
        "LundyLoop/2_leadership/Ofsted_LAUNCH_Loop_Sheet.html": "52b6264b88e156160f22cb6052f117627469aaeeef2b8a2925a93cdb6a22786b",
        "LundyLoop/3_subject_guides/science.html": "734d2e53f6a7c28fe7e52c66d3ee4661b2557682acb30cc2e77d7e0b9eb19c03",
        "Science/Grow/v3_40min/LUNDY_DAILY_REFLECTION_EVIDENCE_WINDOW.html": "84cf35283c32e3255c325ae89eda862e416af5a659ee1a1456289eb00858ca17",
        "Science/Grow/v3_40min/SCI_G_W3B_Friction_Do.html": "cc6db07c2a4710a1048ec37a633fb5da8e635356a31d6ec6407ae2114a16e0f6",
        "Science/Grow/v3_40min/SCI_G_W4A_Mechanisms_Explore.html": "ebbae9ca480760ec9c59be1ea885f3225bcd2987884a2c7c2192420b42e7cfd1",
        "Science/Grow/v3_40min/SCI_G_W4B_Mechanisms_Do.html": "f44ce85f2b476b485f191f3f345ffb78961db9054ad2b5205e6bd9c8042a8fdb",
        "Science/Grow/v3_40min/SCI_G_W5A_Fair_Test_Explore.html": "047a6403912dbc260feada224cb7696ecb8ab138d7d82e5ad5e4bda06fb4bbfd",
        "Science/Grow/v3_40min/SCI_G_W5B_Fair_Test_Do.html": "028c2cf0eed71b6c9c9f79dab0b444b256799fbd8fdf7a272ad59be091f85c8c",
        "Science/Grow/v3_40min/SCI_G_W6A_Earth_And_Planets_Explore.html": "22bafaa6dbd57fe86ad05b084e728f61a949b0c6fabc2cce06ec1df2c0822412",
        "Science/Grow/v3_40min/SCI_G_W6B_Earth_And_Planets_Do.html": "133c466e2756ec680dcf9d002ad2a2dd75edfe614a1713a43e733eb1dfa47f48",
        "Science/Grow/v3_40min/SCI_G_W7A_The_Moon_Explore.html": "ad468bcf0af2363928520e294d528eaf78551a3575afc3e8a00e6afb900b8434",
        "Science/Grow/v3_40min/SCI_G_W7B_The_Moon_Do.html": "da31991b95ca458f307a39e9883f3ed50437427748086f121e0aae9c84247385",
        "Science/Grow/Autumn2_W7_2026-27/START_HERE.html": "f622a175ee731616dbe8bdd6a7f84bb4d6451a4d43a59941c38ee20471ba3124",
        "Science/Grow/Autumn2_W7_2026-27/SHA256SUMS.txt": "e88397a60cd35bee4ca9a41928a0aa6e5629afc6aad121be314fed6b32112c88",
        "Science/Grow/Autumn2_W7_2026-27/SCI_G_A2_W7B_Autumn_Science_Evidence_Do.html": "be8dc50b6ba351a0b328e3bbbb5e47408f2aa3b0392bd87142518e7201275c65",
        "Science/Grow/Autumn2_W7_2026-27/SCI_G_A2_W7A_Autumn_Science_Review_Explore.html": "974b6f7db366c69ac14ec19fb76d1273cc8f940da58fb60d4577547055504e28",
        "Science/Build/W8-W13_2026-27/SHA256SUMS.txt": "ef236048d091540d6da3cb839f9ef178d9228cedc4f8984e4df9dd9990eda3be",
        "data/chassis-census.json": "1c5718630df847e592b6f2a00d3d36acb18b9bb02d133b8023fec4c7bfa0c91b",
        "tools/downloads/definitions/launch-science-aut1-main.json": "b42288f072512eaa9e0e954a6927d1247640dfbf6daac31fcfec4b80b59cb0c6",
        "tools/launch_resources/lesson_acceptance.py": "bbebaeb821f32c04eb1b2e01e819795ffa97cd851f33d7c22fec0b0505a9fe21",
        "tools/easter/refresh_pack_checksums.py": "7248b8424c6435f3637a7e3414e38fbab9f67e6b2a0f6f34fc8a586dc4e9c126",
        "tools/sx3/split_arrival_stage.py": "995e325aa9e5a157232cc63fd242207ecd1c9906ec43774611b47bb53f2d4ab7",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W01/SCI_BUILD_A2_W01.html": "8aa212b808412a58145e4cd66f8340feb51da865eb5f8600a15ed5813ec8e6b2",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W02/SCI_BUILD_A2_W02.html": "c50ed117c8637f20a99df353017a100ce9cc423d697e4a284c82c717ed191729",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W03/SCI_BUILD_A2_W03.html": "e498181851be764a17e0f56537f427c3b6434ae2620f6de6791c3767385a8830",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W04/SCI_BUILD_A2_W04.html": "e236155bca8b61a6792788d303555d550c8cca644678337468182e304b396a5d",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05.html": "ec41c2b95467add3eaf6f8978e7a090dbfbc90c36e135d885e7067df125ea3d6",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06.html": "f8e430f241026be6166efe2ed43ab8170f4662cf0042fcb93bca9784fbfdea5a",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07.html": "1f0eaded9642c3fa66d37cff4c84878df7e671922ca787e656c9f492a99844e8",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W01/GROW_SCI_A2_W01.html": "7ac238c37f22bd73e1a3030533ef95acc842f5ef1c5b63ec1fccfcfe6170ddc1",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W02/GROW_SCI_A2_W02.html": "c45c77b2c19abb443570e768ff9a5e3f0274ec0d2001ae8ec2f417905fed6080",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W03/GROW_SCI_A2_W03.html": "66350093c8ce6d76abae1413654f4f38fb154b48f88059458ee519a4b5005203",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/GROW_SCI_A2_W04.html": "c55a36af14216f2272a09df6773cf23178e29c4eb8c169d7dd74065d59bc9554",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05.html": "db517047cfc9f334dfce022a381b34af6eda307aa18638b8e63be49383836eb2",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06.html": "cf99dea4ef7a92539ea44aad8097d513d4976b10f9a47ee7d7f7a4ea09a65117",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07.html": "96eda8f2cfd118768ae5daa09837fff62eb82f3727cd7ca0311152c68c11dd4c",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W01/SCI_LAUNCH_A2_W01.html": "68f551d7fad64a4044ff94a5ec5e51ef50fdbf610cde86e52a167b29c1e57e87",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W02/SCI_LAUNCH_A2_W02.html": "557f591ff51ba7386db0749302a5a375d7032095d2b442de847a9c25d3bf109c",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W03/SCI_LAUNCH_A2_W03.html": "31539459d094abc4df7f72a81e70a28521dc3522d82d8aa74602c2bc97e17d1d",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SCI_LAUNCH_A2_W04.html": "8f0ff0382d8b081d619462db3d99df733ee294e95092c157a26f6a9ebfa58f18",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05.html": "87f56b1679f1898ab2fd2f131c231aa9623ca32c5ea0c970c3b7e240b4b09c04",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06.html": "3b77933ff22b9d4f2d42dfacfdf63616e6afc5ecfc4b7071721b2bb25965f3df",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07.html": "7b0222fcc21e8f5915c169d4a9555598bf31eda46f72c0c085e7c78f16f4a727",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P1.html": "4101d4f0db45c0acdaf024c55f43b16bfd4c0ce27a2713ac938f4334f45524a8",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P1_Editable_Pack.docx": "bd312c7f1b0ed68783b007471db4358c05b2c5152a5cb47db009a032a8357a58",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P1_Knowledge_Organiser.pdf": "21267a597ce2579b2850547acf74baba4bfaf554a48c4818d3f2107018232973",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P1_Pupil_Resources.pdf": "9d71b77d7521ea2025f43f9ea8213a1a4313015ef4eaa6ecc080308f4f456c13",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P1_Word_Page.pdf": "853bb9327e38312513f7e79bc0ed10b6bdecd0ae0cb201d1793bc87a184320a6",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P2.html": "f214e7c79ddd8a404472450684f8ec4ad57fd1175862b6fce783defc5fb9c625",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P2_Editable_Pack.docx": "5aaf766e14a746497f3c98307e33613d3a75328a63fdf28ce6e58938b1db5612",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P2_Knowledge_Organiser.pdf": "d4df2abc39a9d292d21478ee0c3aeb0455d247810b3117bc1b3cac28c0f22765",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P2_Pupil_Resources.pdf": "5092013b135085f18d15969eb71973c4ea13743f30d8cb5cf3311078d10707ab",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P2_Word_Page.pdf": "55cc746f0041fbd95d3b8456fb05d80a402bc99d9890bbd2cf4cb10f9ed46d65",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P1.html": "5e35b7109b12a895f6998434e67332fbd8f38816946a25075477dabb89018efd",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P1_Editable_Pack.docx": "bcfa61d6d54b055ea9a9a8da8873820821a96d8d0a287c0afb882e32c44158df",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P1_Knowledge_Organiser.pdf": "dbb249607040477365cc69f953ec9eedf47d7b167e5f40b82dc4faf56e69eab1",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P1_LESSON_SOURCE.json": "da18c08addd8cf72645eaf8f7d40b8bb9bc3237b014c6307ec9f709add0ce0e9",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P1_Pupil_Resources.pdf": "0c58e7d7504eaeebd1c441311b8ce832b2b9f267ee11228e5c52a6c7bf7e5bf7",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P1_TA_Brief.pdf": "77e93101f105892305490a8c9204f011c05ff93c53db51b4d1fd62deb0e3fd97",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P1_Word_Page.pdf": "01fcdbc3c143cb240d0e7092ca54da6c2c9aa52788105c9eaa29cfb94e33f626",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P2.html": "c41eadc19905777d2e4d90a8ef57f7e96e1cd5f742f5c3aa2286c4fabb3f49d1",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P2_Editable_Pack.docx": "25613d500cf28ec9f16869ab15a69ab087b2b6978c381635ee0aa8ebf5ac45a0",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P2_Knowledge_Organiser.pdf": "5df32ce8cd04373d0d221af878a078161e98a4d3fdc974d7b8372267fd6a9179",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P2_LESSON_SOURCE.json": "b1a39d01a1ddaf5b1ebbbb4cdc5404fe581a0109a371ead52ad5c99fcf1325ae",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P2_Pupil_Resources.pdf": "aa4a557ef387354a5ab097d61827f5715c406fee1a9f86926963f6117a03d5f1",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P2_TA_Brief.pdf": "52c8864f6226a9d65fcd8548d18f22a7efcc4263a7f448d6dc6cfce8d524abba",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P2_Word_Page.pdf": "d54b741b2e6b545d4025dff3f17a0583ea5bdf7e4cf5923f6a6fd25b905aa2de",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L1.html": "bbad38953184059cf55a6484eda364d583688b0f747308d6f7e581424c61df8e",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L1_Editable_Pack.docx": "3819492eb5e69f6272c9bdf8d6b67ad505c403ff6d12126c6aa89bcb94353061",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L1_Knowledge_Organiser.pdf": "0be94a336b15aa90ff2d8ad6bd083c50a594b0772b2c34f40e0733210f9c8359",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L1_Pupil_Resources.pdf": "90d96ae7c9db767121ad2bd02b32e9e9a6d0bc27c881a6dd6c251f0f9717ffa5",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L1_TA_Brief.pdf": "2529ab39a331969e9ce36ef52a7cdfc647c542df3733060a57af63ae8753bad7",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L1_Teacher_Notes.pdf": "ef57de1400a162a050df6d99a0eecb4fc05d0e5459d667245cb7a5950b33e72b",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L1_Word_Page.pdf": "07394707d6fe82e4e615c89edb7ec1ee00291bf673a13a3be9705b5101adead7",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L2.html": "f55198e7f9f28e5018c43773f7d3681347e8786ce7b8d72a27b898d9087efaa1",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L2_Editable_Pack.docx": "1c12f4ad7e2152933c37835dea88b7bb667ec94517711d9ab48298b845c74639",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L2_Knowledge_Organiser.pdf": "6828774324b31e15096930f9404a0a52332b12ae0145f51d55d60ac0ec252a2d",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L2_Pupil_Resources.pdf": "0c7803325256e2e7c21537a375b6d01247c61b1948a9b272562a36cf2b020207",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L2_TA_Brief.pdf": "3f00e2f8c8d16c407ef4f919037cf1819a12fcdf1161b3b17fc0dcf278eb835f",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L2_Word_Page.pdf": "5ff5abc72687a32b07926ebde0301cabb4cd9822a12cb2c962ef22cfb149ad5c",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L3.html": "ef3b82d30197a79812cfdad8647bea9e854c8797081306b552574b36b528abb4",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L3_Editable_Pack.docx": "e55f161c21cd21afae8a4144c96a826c11b6ead745e28670113eed616241af3e",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L3_Knowledge_Organiser.pdf": "187ba3e37c2eba48733072546e10d6efdcd9eac0f72be30c82f905c65b4dddbd",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L3_Pupil_Resources.pdf": "5bac2399679393f5675372c714ca52fb0575963d886231477b998c25699eba5c",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L3_TA_Brief.pdf": "10b256f949dcb82d1ac06674f6cc2fa36f77787914f4c55d4d3870bad3a0767f",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L3_Teacher_Notes.pdf": "5833aa39db61fdaa2c8d8e3c4292d27e5a39e277c5b0d1cec0f323a6424c7ba8",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L3_Word_Page.pdf": "7efe49136d285b4cb400056f788c671f944cc6da25c38723b0d89fd9cc1fd1ea",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P1_Slides.pptx": "8692338d658540dbe378b8a3c7c51afea10727e6deb3352a9c594761b7e7cd7b",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P1_Staff_Answers.pdf": "f306d34810421da4baea544cf6f828f3d08b34174c92f8214c37d453fa4fdd43",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P1_TA_Brief.pdf": "9b9b89be125a6dc3e0ae2687d2a51fb4312707a2963dedc59f9a59f966cb1400",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P1_Teacher_and_Cover_Plan.docx": "20e222766e99053b25c57f67a7f26fddc6ed8450fc110cb09ba07de30f59a969",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P1_Teacher_and_Cover_Plan.pdf": "167a8bbebe34110542850ac7ad7fcf122d21782bb284982c362229acfe69d8f2",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P1_Tier_Pack_Standard.pdf": "63aabedecb5a1f128858bc1b3fa8bda81ef313ded6b3bee9ee8fe809327cd80a",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P1_Tier_Pack_Stretch.pdf": "9eb29dc33de527778d6e8b22f89b5174192e4aca3860c3f2879c0076f48555da",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P1_Tier_Pack_Supported.pdf": "fa7b1271152b731b7e5f1ccaf5ce970f5e1a2ed978b34b686b5965ff72e0f9e4",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P2_Slides.pptx": "80bf3559458bbb5a398ef8970bd2abed3bb58e088ca4310bb5a9e5a05ded1edb",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P2_Staff_Answers.pdf": "ed66906bfee2eb41acb7e3ba4a05b5ed90a287854f855bdb1bc35f0762120568",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P2_TA_Brief.pdf": "d5bd612069fede8d7946f75196eef7784b89a7153bee3ac611313b994852ad41",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P2_Teacher_and_Cover_Plan.docx": "7c083cbed6e11d6d221ec0f71088a26502c07ba3df4c396d8ed9a5b767ae85cc",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P2_Teacher_and_Cover_Plan.pdf": "0fac05a0194a8e5154b4d18b34b068ca39cd23db5a6545d82cc287ea5e2fe458",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P2_Tier_Pack_Standard.pdf": "e8b4ceb66eb38178459b31069fed21651fd42065888ee1622d50acc3dd5b8cb6",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P2_Tier_Pack_Stretch.pdf": "ced4c6b1082edb09233b8d5df9601deedec104ea657a29ea6cd415908e65c00c",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W08/SCI_BUILD_A1_W08_P2_Tier_Pack_Supported.pdf": "7dc3046a6740d792644996744d0adfff410fe627564a09c7cd1e630a0ea245d3",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P1_Slides.pptx": "b3a595b98ac472d04264fd693a59786e2f22d0463d6931182de0363fbc50c6d9",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P1_Staff_Answers.pdf": "8f7814608be5c6ea127e25be37683b68b54aab5affdcf277d63710805c4e48ae",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P1_Teacher_and_Cover_Plan.docx": "f9b64f301cb61b0a2c4d4b0c611e717d24b2842e07d24724bb9add6231f57401",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P1_Teacher_and_Cover_Plan.pdf": "1d069767c7a68a77c74a97728122bc2aa97b52918850253c6acf592231ab30e6",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P1_Tier_Pack_Standard.pdf": "f8c2d15c1163b5790272daba72dbbe248390be34b742e16afecfcadc3f7bf6f5",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P1_Tier_Pack_Stretch.pdf": "2f4753a6bd4173a59c9bcfa1198cdfb01eb88df4a6a0907d1dfce19bd5c0b9e7",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P1_Tier_Pack_Supported.pdf": "dd649d8039364da735a29b8063675dc32f9929203a40162987524169a42f604b",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P2_Slides.pptx": "e52d66fa9fc148923a25cd0a9f6bac9fb5f218c3f3c4d446565f2009e810fbdf",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P2_Staff_Answers.pdf": "28ef4b10190a135667b06a38f4998f15f5796afc3b32ee8bbfb2b904e47ddbac",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P2_Teacher_and_Cover_Plan.docx": "9d77750476293f20d2273a7351c6efd16c3f12a883365847710aac6bb57f3f7b",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P2_Teacher_and_Cover_Plan.pdf": "570f00f472ce60474dffa528775d30871319e0d3edc01e78aef406408f76ee5d",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P2_Tier_Pack_Standard.pdf": "6bd73167be6599b0d489f79c215d2afadf176af5a40988cfbf656e9141826045",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P2_Tier_Pack_Stretch.pdf": "fe319e96c9e82870ef8f41e862f0996300e58ff66e354b90d8fb93c2876bcdc6",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W08/GROW_SCI_A1_W08_P2_Tier_Pack_Supported.pdf": "cdabbb459fc40f14a9b727934ec08274cc6131c1eba17c8b8cb17e40a55b5099",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L1_Slides.pptx": "e7b5a6d12b6b9b1ac3bdac81a0b9cfd2e13d0feaab89e7305eefe38979acff67",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L1_Staff_Answers.pdf": "a2d3cf2a33a2243dd90554e06824fbe9237d25b635cd8f160f0432e8de3d387f",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L1_Teacher_and_Cover_Plan.docx": "1e5f9e6be792dcbd135b7af50643eab585dd01536778f52a07f623b73a22f52d",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L1_Teacher_and_Cover_Plan.pdf": "5afc540ddb1af6d1a5ffd4091dca982c8ffa6a3163b0b3acfdee5f2208d0d1da",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L1_Tier_Pack_Standard.pdf": "6f8cacc3531014beb13283b62f232e4e0f13f8966ee5456d91dac51e6be7916e",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L1_Tier_Pack_Stretch.pdf": "cc8c2610c8d2426718ff68d0c827186051ed10290b84ce6abf88e55ed550a31b",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L1_Tier_Pack_Supported.pdf": "9c3b8c182397006de0aadaf302f576d08d86991f7ebef5b7ff96bea4a90110a2",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L2_Slides.pptx": "22b050e29515b7870e3a4ffd946ee2572144021a98222ba445e48cfd55cadea3",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L2_Staff_Answers.pdf": "d74bcec22272fd357a8e9a70fbdceaa20cf1070674510e5a3a1c94abae780cef",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L2_Teacher_and_Cover_Plan.docx": "402637e43bfc0798c83e70ade6198cb7cf9d040b7d71553a08a9cfeb2318d821",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L2_Teacher_and_Cover_Plan.pdf": "1167fa90296852a34867e15693c240e8f32f4e2ca9710984388b27063417d3e6",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L2_Tier_Pack_Standard.pdf": "a35d8376b32714dc9efe844fae9f0de7c3eb2c425f4f978c458267594febd72a",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L2_Tier_Pack_Stretch.pdf": "8f75a9c3eb811e0975b90b55ccee8419da2e46bb81d611f0915fc8bdbbbe4ac8",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L2_Tier_Pack_Supported.pdf": "ca7e159c3ebaeef3599aa51b51c4293c70926910e6fb7dc2b3858014b166bc7a",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L3_Slides.pptx": "9e5e616843da77c847f997071d64bf66c99b69410cee9114eda9e3e28c3d121d",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L3_Staff_Answers.pdf": "c49fdde938fe1c2bddbbfc72690bf7813afed79aa78876961175e68e3dae1ddc",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L3_Teacher_and_Cover_Plan.docx": "c8fcb602b71bf492e6a6b61abe5ec76518ea4220da3a83dc6699d55c98b74846",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L3_Teacher_and_Cover_Plan.pdf": "a1a89d754ea4628c791046505158b08a063fb280ec35b79a3e48c70819ea7fe4",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L3_Tier_Pack_Standard.pdf": "9b53f78108cd24692e11187272294f9bcd0d748e60c5c374c01eda88e6602b53",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L3_Tier_Pack_Stretch.pdf": "64277a00f927f640d733ea4bfb013185bc50e39767c90e8169050b5d73cadc8a",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W08/SCI_LAUNCH_A1_W08_L3_Tier_Pack_Supported.pdf": "d632f205b8366fd1642e79483b4e38861af09782ca38a32854cd5b82f55975a8",
        "Science/Build/W18-W26_2026-27/SCI_B_S2_W6_The_Evidence_Museum.html": "4b634583582af1ea962250272a7aec54f946f6c8ed29620dc440fcb8269fd3f7",
        "Science/Build/W18-W26_2026-27/SCI_B_W18_Soil_What_Is_In_The_Mix.html": "28cfd735e97e57e6855e46974e0ac974591fc8dbb061c24a39cbf2a4ef8238af",
        "Science/Build/W18-W26_2026-27/SCI_B_W19_Soil_Let_The_Water_Through.html": "40b7517cad3d845889fee26baaf349521b57d5c780d5f191f377b76f2d761fb9",
        "Science/Build/W18-W26_2026-27/SCI_B_W20_Soil_Account_For_The_Water.html": "9eec17c751f17e527743d77c77ed9f29ee1fa3819a36b310e6c8e2ada412a793",
        "Science/Build/W18-W26_2026-27/SCI_B_W21_The_Blackout_Box_Mystery.html": "ca8819e2572154ed73e7b0c04aeb1a8879b4dabb1b41b190f3a2df0bcbfb2a0e",
        "Science/Build/W18-W26_2026-27/SCI_B_W22_Light_Source_Detectives.html": "d61681feb1a1594731ae96840801b7f6f77984d262c695c9f9f09b7f98aa50f5",
        "Science/Build/W18-W26_2026-27/SCI_B_W23_Sunlight_Make_A_Safer_Plan.html": "d34883c656ccb0a0d5432003157e6c6b385866cef735a6297d599840822929de",
        "Science/Build/W18-W26_2026-27/SCI_B_W24_The_Shadow_Screen_Lab.html": "26a14b6ea8a2cd1f0eb5e6d284e95e590a8c305015f21e508c7aefff8917f009",
        "Science/Build/W18-W26_2026-27/SCI_B_W25_The_Shadow_Size_Studio.html": "b7a7b1a88de66566316dc6a46085dcd811fa670d7c78667780ed8402f619cbf9",
        "Science/Build/W18-W26_2026-27/SCI_B_W26_The_Fair_Test_Repair_Lab.html": "dbbe69efce197c480d35363a728239ea7c08bed62ef190a1577f5820a1f3dfc6",
        "Science/Grow/W18-W26_2026-27/SCI_G_S2_W6_The_Spring_Science_Evidence_Exchange.html": "a3b17f6db996f543933bdb82e3d0ffbbf6cd2c3f8c9a1b2320f28b094e65287f",
        "Science/Grow/W18-W26_2026-27/SCI_G_W18A_The_Cold_Case.html": "4dc608b890c9e83fbb2aa9c1624abff7daea6162c61b9127e9114e987f0dd4dc",
        "Science/Grow/W18-W26_2026-27/SCI_G_W18B_Circuit_Fault_Clinic.html": "09d665085a771ff88aef11e305a2a1e3a703fab7ebd7b54772501d1ce3da1b47",
        "Science/Grow/W18-W26_2026-27/SCI_G_W19_The_Spill_Mat_Design_Lab.html": "2000f388aa92c4f4f645a52f30596191fab44d2c264811d5f9b7a2689a9d62a3",
        "Science/Grow/W18-W26_2026-27/SCI_G_W20_Body_Systems_The_Dispatch_Challenge.html": "aadc325ed8dbe256758fc5314dabe03894f77c2d7e952f9699ca21f5817c63c4",
        "Science/Grow/W18-W26_2026-27/SCI_G_W21_Heart_Route_Rescue.html": "f76cbbf02230085a7c99f80abce46f0bd59fe93a3ea2148287938f979a479de2",
        "Science/Grow/W18-W26_2026-27/SCI_G_W22_The_Health_Evidence_Advisers.html": "ea1f9bdd3e1e71512c218c0437dcbe571e7695d24db626475aff58add06eac78",
        "Science/Grow/W18-W26_2026-27/SCI_G_W23_The_Nutrient_Delivery_Investigation.html": "d1ad827e86dca44315162d61b1f3c0697450a27befaa6df39427dbdcd76da4c6",
        "Science/Grow/W18-W26_2026-27/SCI_G_W24_The_Recovery_Research_Room.html": "f84602b15ae66c61d9568ffc631e01a7af83989606f9a989d2d7e3fcb57db379",
        "Science/Grow/W18-W26_2026-27/SCI_G_W25_Life_Cycle_Archive.html": "4a5d5339598e8fc6a99278908b8ad75b27ee631019deda1d0a58f9dfaadc5424",
        "Science/Grow/W18-W26_2026-27/SCI_G_W26_The_Life_Cycle_Comparison_Bureau.html": "233afa1cfc727b1fe719f24b1c3542d4d3f4e35d1e6f338addbb3df522a58d45",
        "Science/Launch/W17-W26_2026-27/SCI_L_S2_W6_Health_And_Plants_Evidence_Checkpoint.html": "9fb00f82ff92576aeb12317a530eef5ba5a03da702de768e2441120adfe0a5b5",
        "Science/Launch/W17-W26_2026-27/SCI_L_W17_Evolution_Build_The_Evidence_Case.html": "e7dbd3b30a2ae40d672d431e67ba8adba7c9feda327f9cdcaea8f82232d10791",
        "Science/Launch/W17-W26_2026-27/SCI_L_W18L1_Selective_Breeding_Design_A_Resilient_Crop.html": "5beff778cf209dab5dad176433f46e0ae22c001164b36e2b1affbc49a0f33f37",
        "Science/Launch/W17-W26_2026-27/SCI_L_W18L2_Genetic_Engineering_Change_Test_Decide.html": "60c6059d1e23a841f318f9289eb28c332b7ca4cae75018edebae85cb132476b5",
        "Science/Launch/W17-W26_2026-27/SCI_L_W21_Disease_Detectives_Follow_The_Cause.html": "38f8ffb2ef47c0eb3ff7185a00a8bf5fb7a596f28c3701dd4ae741e521ea86ee",
        "Science/Launch/W17-W26_2026-27/SCI_L_W22_Immune_Memory_Recognise_Respond_Remember.html": "8548a17e7ee5fb02c9f8d5219d057cec8473dcb7cacd40fb54bc0d30cb2f7353",
        "Science/Launch/W17-W26_2026-27/SCI_L_W23_Disease_Data_Newsroom_Make_The_Numbers_Fair.html": "0439708c713ae147bc112ec0250ed09a1392a2674e8c73712406c0d11f7f81b4",
        "Science/Launch/W17-W26_2026-27/SCI_L_W24_Photosynthesis_The_Light_Lab.html": "4757f0251a0b5306e8e887a9611c48c361f45f40262362aa901388e749a0592a",
        "Science/Launch/W17-W26_2026-27/SCI_L_W25_Plant_Transport_Follow_The_Water_And_Sugar.html": "769d31103271220bb6aedc6cf67539974de7111300a166a9407c36db54572478",
        "Science/Launch/W17-W26_2026-27/SCI_L_W26_Greenhouse_Challenge_Grow_More_With_A_Water_Budget.html": "b5c0548451e26c321cd92f2d5ba39325dc43e284841bc6242f2b6532b3085269",
        "art.html": "7fa462fc5fb71800a657c71a45c1af829624ee4299a6306cf8c6c0b0300cd0b3",
        "tools/downloads/SOURCE_PLACEMENT.json": "c0d86156957237fc5da62a970868a929f8b29ed6b4024f69b59a91cd4120c3cc",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W08/BUILD_RE_A1_W08_Captioned_Model.mp4": "3ab4e04878f4f32431990301f4efcd6d13622f00b4c8d8614a55ccd7d5da6f5f",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W08/BUILD_RE_A1_W08_Knowledge_Organiser.html": "a66d638003a6a58250154c3744099d04780e20051c7e5455e3c3a98144bb1391",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W08/BUILD_RE_A1_W08_Lesson.html": "e8807a28357d2bc0c4fc8d1a104b1ddc7ed138a4bb2ea08608218a038dfa28af",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W08/BUILD_RE_A1_W08_Model_Transcript.txt": "1f2ea6dea9ca7f89a89551ab1390dda2c46facde3fe53b2627c27810d46ab767",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W08/BUILD_RE_A1_W08_Pupil_Resources.html": "5fb4edeea2d373c6c31049a71555c86666602499d84629b804adc92fd8e64024",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W08/BUILD_RE_A1_W08_Word_Page.html": "d2310504eb3f386b2a6a725b258aa3c138f8fd433c9113ccf99f40813f18a738",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W08/Object_Picture_Choices.png": "798ebe66df7c5d23e8453827db5a728e9be0e0201baee18ddf09efe655e19b7e",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W08/Object_Picture_Choices.svg": "854b2d8ab3a62c4ad23e8d3afcf7d331acfa90ae7a82357f522f39df8fca078f",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W08/Sources_and_checks.html": "dbd5258f906ee7ad3cd5acef6683c89af3691fa855459330e66cb1492e9043bf",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W08/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W08/GROW_RE_A1_W08_Captioned_Model.mp4": "92b4151af44941422b3bbcaaf01bdaaad2b2a034e01f020982c2c0b25066382e",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W08/GROW_RE_A1_W08_Knowledge_Organiser.html": "0c6624b1a8b739e6fb37efa1dcd8c2cbe73749452db4a5e95efaf3934a18a88e",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W08/GROW_RE_A1_W08_Lesson.html": "2d89cb42037f02a57bbb4da76c8f9a52f9d0eb5be33411941889fcca4bc1cf6a",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W08/GROW_RE_A1_W08_Model_Transcript.txt": "c517db4159a9ebbf7b72cb3fa2fdc8494138576bb53b07e0038c899612d58d36",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W08/GROW_RE_A1_W08_Pupil_Resources.html": "09e6b90218f1361b1e63632c53c5b23af8708d036ab0ecfcb2074f6778800d72",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W08/GROW_RE_A1_W08_Word_Page.html": "cbe1d4e91036c44ea42606ef18a92f4075b94de83ec923d8a16775649227b5e5",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W08/Object_Picture_Choices.png": "6aade8f8f4348d7c1641b447142a1339cfcdfbfc4990e8300e0e2d625068a233",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W08/Object_Picture_Choices.svg": "53e21c24afcfaef31e60348ab838f3b5d55f86dc0b97ee64231079ad880db49f",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W08/Sources_and_checks.html": "3c777c0fb0c598a6722c8cb6c8c2e71b5e20da7b5c518667c20c15f389b076df",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W08/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W08/LAUNCH_RE_A1_W08_Captioned_Model.mp4": "8b4eb9d2ab9ec93df8a5d387ecdcdaebeaed03f7b9a8e8809933e223ca698582",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W08/LAUNCH_RE_A1_W08_Knowledge_Organiser.html": "efcb492c4fdf3f63c96eb1897df0ffe1c05e03a6746d8ae3547aded71e9f8015",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W08/LAUNCH_RE_A1_W08_Lesson.html": "1b7b0f57a94da74a642548e8ec58672c301b92ecca81fd74b7a82449c1b60c31",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W08/LAUNCH_RE_A1_W08_Model_Transcript.txt": "fd1f526487991505fd3c9b1c2c63d7cd96c4efa168c9c652f329dfbe683ffb5e",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W08/LAUNCH_RE_A1_W08_Pupil_Resources.html": "98f3f5537268f6659c24c17b1ba6cf4009373a510dcf09bc7c2e99c3c6c918d6",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W08/LAUNCH_RE_A1_W08_Word_Page.html": "0803152ce3a25213521c94e2d54a644a734e7ed419430599454538b207ad75c3",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W08/Object_Picture_Choices.png": "7b8265232d9d4a7483174e18ff587529e9206b0d325749aec547c9a9f1c336f9",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W08/Object_Picture_Choices.svg": "20eda92e86b70ff59350ea9834d16623602ddad06c90377ee36778c1020a1bd5",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W08/Sources_and_checks.html": "30f756f5939970a48368d743a52f5ddfd7b010433c740a1651e2670e5d8c6374",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W08/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/START_HERE.html": "4ea63a0c2de74e7d37f235b905229fd4e76702b6a058245b2fd8690b9f54b336",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/START_HERE.html": "9ec66e89f1b09782117ba72578ba205e37b196ee6dbcb0b0de2741f0cafd30bd",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/START_HERE.html": "d8688b954279d1d83d9b915a7b59610e6c0b32003681d7bf3ba8d6d36f7065f2",
        "Humanities/Teaching_Packs/RE_Spring_1_BUILD_Reviewed/SHA256SUMS.txt": "dfb40505261e40c0e5038d6722351ddd0450055c47b17a85a6b88d42714f584e",
        "Humanities/Teaching_Packs/RE_Spring_1_GROW_Reviewed/SHA256SUMS.txt": "80bb4cc4d430e3b110781c1870a6454f48cf2e56fe4c1759f038594d3ede2d8a",
        "Humanities/Teaching_Packs/RE_Spring_1_LAUNCH_Reviewed/SHA256SUMS.txt": "c4feb606541eff53b17a5e6d793f87d78c61d73caf6858944ffdb0db8d710d22",
        "Humanities/Teaching_Packs/HUM_00_SoW_and_Order/RE_Scheme_of_Work_Spring_1_2026.docx": "7bb5fe5fc1c72b12b472e9a3019f1b7bad7109f701698acf5a413587e99ff70c",
        "Humanities/Teaching_Packs/HUM_00_SoW_and_Order/RE_Scheme_of_Work_Spring_1_2026.html": "ee4e98a047de8ae7eadd7de1e254ef83ea811e0fb4c95dd313b683c5e9906e7d",
        "GROW_ASDAN/Community_Project/START_HERE.html": "9428657d9b1fa9d1e4ec25b4ed0b15289460bf0df72c5b3602ed658c54c60385",
        "BUILD_ASDAN/FoodWise/Teaching_Packs/BUILD/SHA256SUMS.txt": "801425aa43631264b8e5288d7eabb3bff6f972c5e88263c57572ea97545633db",
        "BUILD_ASDAN/FoodWise/Teaching_Packs/DOWNLOADS_MANIFEST.json": "a913269f3d35d03f3c67eed19500da122937655e4956ce5c3b90af87076f4b30",
        "BUILD_ASDAN/FoodWise/Teaching_Packs/index.html": "e35e895bc38db84474de094ceb402e273f9f93419d7b4fcbfb08e69ae09f6cc9",
        "Careers/Teaching_Packs/BUILD/SHA256SUMS.txt": "97efdc2b08737bd672a93549964d641a5973130eab53c5cc872d1daf110bd138",
        "Careers/Teaching_Packs/DOWNLOADS_MANIFEST.json": "5590c0d9996a17bba2bba981f68d45612dd5845b070417da4e3ea07610aac3a9",
        "Careers/Teaching_Packs/GROW/SHA256SUMS.txt": "a0f67cdc5dd04ea632369655185a71d50f370c11a035a19044c3850806502650",
        "Careers/Teaching_Packs/index.html": "38a590db2d2a8eb62941dced4603ff8dfe2064b244503f26a6f0817ba9d7ffa4",
        "DT_Textiles/Teaching_Packs/BUILD/SHA256SUMS.txt": "dceaa9606057e7dc3b8311c91266c6ce2bcd5769c3818c114cc4fddd8845b725",
        "DT_Textiles/Teaching_Packs/DOWNLOADS_MANIFEST.json": "fc17200e5551a215a79b906e9cf55b31310b03836039b777fbb3b0aad55ca3b9",
        "DT_Textiles/Teaching_Packs/GROW/SHA256SUMS.txt": "3c6feeb36867135cfd1773adc899dd06ec383021a96c8acd0a08baedbae1b970",
        "DT_Textiles/Teaching_Packs/index.html": "0ca9d944edf8cc9ca90bc076b3e368a0e0847eaeb805e3259842ccd24cff2cc7",
        "GROW_FoodWise/Teaching_Packs/DOWNLOADS_MANIFEST.json": "b4de1de95a6079bc61169c795177028d6f4a5c104a9fdc91db42ab4861488476",
        "GROW_FoodWise/Teaching_Packs/GROW/SHA256SUMS.txt": "061d2fa95fbe65bbe567b00d21d45baa563a31ffd1ac66eccb414c2bdc80ffe9",
        "GROW_FoodWise/Teaching_Packs/index.html": "264b07915612bccd2cb4e1ebbe8519cb7b560b7216ba09e37c5b42a5589d904c",
        "Humanities/Teaching_Packs/DOWNLOADS_MANIFEST.json": "52288be18459aaed5a108ea6bc4e3db6225826b92bebdf38e9c71122597ad156",
        "Humanities/Teaching_Packs/index.html": "7a440ca2a9ae29b1394b8bd20136729044db7347399b9d1f724129d155a520ad",
        "Humanities/Teaching_Packs/SHA256SUMS.txt": "a0f4c1808c5cf97f9c42f41643a930bab2ef45490a9996c8571c5941eee71b39",
        "ICT/Teaching_Packs/DOWNLOADS_MANIFEST.json": "6722f2ef668c5f16acd4b55f9bf67fee03aad6eab711224a3d239526f4bba7c2",
        "ICT/Teaching_Packs/GROW/SHA256SUMS.txt": "02524211bea8d374f7d5cc54bc73498165ead4090909147759881f2a468e50ad",
        "ICT/Teaching_Packs/index.html": "4a154278ea7ebf18985fd3d7e9d92bbdf81eb064a87d74189b37bc9e31fb0778",
        "PSHE/Teaching_Packs/DOWNLOADS_MANIFEST.json": "617f2636e9ddee6d1a498e60f7ec21fb0cfe57c58585df12edcc070487a82bca",
        "PSHE/Teaching_Packs/GROW/SHA256SUMS.txt": "98623695f0133b6c0b8ef089d5bcd982e30d7029f1477b1adac54e25bd840973",
        "PSHE/Teaching_Packs/index.html": "7b3c9eeaad68d2c3c4afccc579d6cb8df9bbf6a2e335ea21827315c1dce5548e",
        "tools/verify_fixture_names.mjs": "75417d083048ca425535807d2352163936fc22d18831997b5c2ce05c8e3dbe49",
        "GROW_ASDAN/Autumn2_W1-W6_2026-27/CHECKSUMS.sha256": "711cf723430c8520914327bb9cd8d9276fbb4285185e68792803987cdbca20bd",
        "GROW_ASDAN/Autumn2_W1-W6_2026-27/START_HERE.html": "d368e9aa75ed386490e39b84cdc9fc8cacec00ae6179717abff96a6b94ca2b7c",
        "GROW_ASDAN/Autumn2_W1-W6_2026-27/index.html": "27bdd6886e7ac0a3cf4c21baa86f3c27fe3e800866693fd8bab38f9857cb0db5",
        "Art/Build/START_HERE.html": "1e12b5e16af28c7eac95cfe0b9506d803db4f934740fc774afb5fed5ad3c528b",
        "Art/BUILD_BRONZE_W1-W7_2026-27/START_HERE.html": "b99e62d225e4976ea7a3d847f0b513132b5525bff3aa8ded38759a9be24fe32e",
        "Art/BUILD_EXPLORE_W1-W7_2026-27/START_HERE.html": "f1f134dc8af3871c7024dc48bf72992c1883cb0159b1c399b31dac8dd9681693",
        "Art/GROW_SILVER_W1-W7_2026-27/START_HERE.html": "c96c4016f5c65705c93bd9421a515f547a4a26aa0cf2d0cdc867e1b96d036504",
        "Art/Build/ART_BUILD_A2_W05_P1/Public/ART_BUILD_A2_W05_P1_Board.html": "a9f6b6b6a657f4f467edcae7266568b4ad466df52538dba7f43be1149229c8b5",
        "Art/Build/ART_BUILD_A2_W05_P1/Public/ART_BUILD_A2_W05_P1_give_out_cards.html": "4e98f21796a07d0a84f74ec6d6358faac45c2f15f509787be617c42b0e7cf9e7",
        "Art/Build/ART_BUILD_A2_W06_P2/Public/ART_BUILD_A2_W06_P2_Board.html": "eab87b8c1eaf57288438c6d7128696d0af45e21bba6145feae4b095d05056516",
        "Art/Build/ART_BUILD_A2_W06_P2/Public/ART_BUILD_A2_W06_P2_give_out_cards.html": "0c51dd307fa8fc51d8aa438a98873cc41fb2679e074ea58474a3e3c0e7cc9c69",
        "Art/Build/CREATIVE_ARTS_A2_W07/Public/ART_BUILD_A2_W07_P1_Board.html": "59792fc513fab91c295ecb5efcacffeea432b27bb1827533a49f3f536340774f",
        "Art/Build/CREATIVE_ARTS_A2_W07/Public/ART_BUILD_A2_W07_P1_give_out_cards.html": "73c9f666f78af4131d4b2d63952c4bd5841b1a51544d54b04786c60693612b76",
        "RSE/Launch/Autumn_2_2026-27/RSE_LAUNCH_A2_W06/RSE_LAUNCH_A2_W06_Board.html": "8e50ef5d66e417e62c4521bc496171e63ecae6f2e4f531fb68b4a8450b63a2c3",
        "RSE/Launch/Spring_2_2026-27/RSE_LAUNCH_S2_W04/RSE_LAUNCH_S2_W04_Board.html": "b286010e254152f015be2688da4e64758859f66feea9caf775e4acd594fc851f",
        "RSE/Launch/Spring_2_2026-27/RSE_LAUNCH_S2_W04/RSE_LAUNCH_S2_W04_give_out_cards.html": "5ab200b32aa85e6c662c0081a3161da5227062777e68015ef72681534d49d4a5",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L1_Board.html": "18bf91f5d6ad7b6a75de4cdf958b982d0862219e20458ccaa773629613bc1925",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L1_give_out_cards.html": "9227c7d318bab048457c2bf7753ddf9257b0a64cf7dd382135f71cba43866f08",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L2_Board.html": "38bec52db35e18678a2a1b399e9fed45e2e1c0775302c47fd85a9b5478732f01",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L2_give_out_cards.html": "33115c01b4f13e5cd9838b8ae7f04136aacef1978db326bb337ae8c9d9c85863",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L1_Board.html": "0a93c01f8406b3f0b707e56d232d93601ec1fd4cf617be41427cf5908fe4b501",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L1_give_out_cards.html": "81de99e7c155109b7793e61405a10a4fc6e4155ddfc60607dbbb219f49986021",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P1_Board.html": "abc5b754d8c50fa7a840c57587b15151c6890edb0a4dd35b584a4a384f45ec7a",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L2_Board.html": "b65869c61c3e05feb80ece159f156d5b0bef7d06a642fa60ca65960c0914a96e",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L2_Board.html": "60d1ab73d40e4c00053f249ee745f203381b5ff08dc87e7f869c0735294cdf67",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L2_give_out_cards.html": "99caf9a211f985a46087d083314ab72762809aaf1db2d6c223795c956f009cbd",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L3_Board.html": "afbfd06b8e2db662e73cce71afb14c53fbd4998264801ee92b622ccd500bb7d0",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L3_give_out_cards.html": "fc3cd38be6af4cca7b07612fe3f4172dc9ad57801bbc769e4eea996ba3018b02",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L1_Board.html": "3edf04668ef41a6e50914e6c60fa1e6ce37889d7a63cf526d6aea986eefb2b75",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L1_give_out_cards.html": "328d8301d9ee6a5af463326a6dcd00050f282d166e5c569a6ecb8c49a1fa9ed8",
        "LAUNCH_ASDAN/W7-W12_2026-27/SHA256SUMS.txt": "2d22a8b2b0c8a39fd5e9a034469826c58593f8064f191b150c441618d53c3582",
        "LAUNCH_ASDAN/W7-W12_2026-27/START_HERE.html": "ce52f2613e8c775b3beb29513d2da1442adcb2d51ed25f905147ef65c09c9737",
        "Art/BUILD_W1-W8_2026-27/BUILD_Art_W11_Light_on_a_dark_page_Classic.html": "775261efdb6986b3a45b453b27eaecddb915df0e1e6c1c4e7fb01d7447c7cd13",
        "Art/BUILD_W1-W8_2026-27/BUILD_Art_W1_Explore_Drawing_Colour_And_Technique_To_Show.html": "74f9e647a43f9cc06006c83dc999a0bdffd765ac75a7299b7408c134060bb19e",
        "Art/GROW_W1-W8_2026-27/GROW_Art_W11_Design_a_light_festival_panel_Classic.html": "5e756ef0f1f5a4f6218e1bad7dfd2142e326c818b56564febfa02d0b0a87a680",
        "Art/tools/assert_estate.py": "dde499e2e8e9ce8d4e3fa9df7cc7bd4184fb746f4e823e1e568c5dd96e0ab175",
        "Art/tools/assert_print.js": "f383ae89df4c894a374efe56c0358d08f4fe037eab520c0f753e9cd50337e1b6",
        "Art/visual-learning/art-visual-learning.css": "d6d0b23cae7b46467fef98fe04a191ac47f787446cf8097913ae5e637cad8a5b",
        "Art/visual-learning/art-visual-payloads.js": "451b58aba7e17c09372195cf70f484b708c9faa8893cd4c252e882f0a53e894d",
        "BUILD_Estate_v3/Art/index.html": "4a415b437a73b2918034c66318ed4d4fbd7955d6a5342663278c3f12d0d9ae3c",
        "BUILD_Estate_v3/Art/manifest-v3.json": "5be2b169246563d3186e832df20edc076c2cbfccf0ccd99f824f9543b7c1db27",
        "BUILD_Estate_v3/Humanities/index.html": "c44ecaa8f371de403454c2b4145ddb5317186743ca202577f4d535990b57684d",
        "BUILD_Estate_v3/index.html": "49c06f190b1f45565ab262620d10879a3dcbe84478ba946d2e385eee9d4f0276",
        "Humanities/BUILD_W14-W20_2026-27/BUILD_HUM_W12_A_celebration_in_order_Classic.html": "8e85ca0ef58f5e4ac79a9eabf60e7cabb279e55bce6b83d438ccd8762acce89c",
        "Humanities/BUILD_W14-W20_2026-27/BUILD_HUM_W14_A_fair_chance_to_join_in_Classic.html": "65f8c90881e0bc31d3e47e57800169513cdfcd06412c2f9a5ba9d37a1d26f866",
        "Humanities/GROW_W9-W14_2026-27/GROW_HUM_W12_Festival_lights_across_places_Classic.html": "cbf97b221c35052fc9fe060cabb49a5f46caae97d10a97a05b903fe1bcd9fe0a",
        "Humanities/GROW_W9-W14_2026-27/GROW_HUM_W13_Compare_celebrations_with_care_Classic.html": "3304b331d6b01471e91e45544d88cdaa8a818e512f2c5506a65d24461f680c65",
        "Humanities/GROW_W9-W14_2026-27/SHA256SUMS.txt": "7f75f0e7f0884660f2d65ba3b767aa30e80b02730fefb3f9d16b1acd8a95de12",
        "Humanities/GROW_W9-W14_2026-27/START_HERE_GROW_HUMANITIES_W9-W14.html": "6d9a4b5aa47812df66f04f402055b4c8fc422fc16f32c0bb94ef68d5131333ee",
        "Humanities/GROW_W9-W14_2026-27/manifest-v3.1.json": "c018845904d7dd76fb7a0946f70f086b6a6f75fe47d9a1464cc3510182fed2fa",
        "Humanities/LAUNCH_W9-W14_2026-27/LAUNCH_HUM_W11_A_growing_town_an_urbanising_region_Classic.html": "4686c49ceda598aac10a375bd370f69d4fcd6a041c36d92af32b479143ea1427",
        "Humanities/Teaching_Packs/BUILD/SHA256SUMS.txt": "6227539c2b1a60ae5b88b63dbae070918947ff8c3047deecf99180388ebeb497",
        "Humanities/Teaching_Packs/BUILD/Teacher_Notes.html": "ff550c1922322bd4b91f743a0f84e07c47ab058fe8148968ea2e2ce55d86869d",
        "Humanities/Teaching_Packs/GROW/SHA256SUMS.txt": "c6f0a788284078701f08b55a9fce7c0bec7dc135b3c81b3305be6848b7fcf970",
        "Humanities/Teaching_Packs/GROW/Teacher_Notes.html": "797d716024c880f76fcff48185a8324aa3e4ea171ac1764ebba40bb2f5467ec8",
        "Humanities/Teaching_Packs/LAUNCH/SHA256SUMS.txt": "96f4348ab6f97e1e4ee1e3fc1576962c68aa94a3e2f53d253d2089e50446385c",
        "Humanities/Teaching_Packs/LAUNCH/Teacher_Notes.html": "748c1f28e9e9c9f315cc75b1497d889fae4a406b4b4491f289641900161b58e1",
        "Humanities/Teaching_Packs/web-slides.html": "b58ebc98e92d6b9f32afee63db8b3a1d0f3006cbabcfe2df115ee2c299238d6c",
        "Launch/Slideshows/LAUNCH_ART_W8_Complete_The_Review.html": "5c3ec4c7536e583056149f1ff258f48c594babc94a50eb59259bb3029844cae6",
        "Science/Build/W8-W13_2026-27/SCI_B_W11A_Rock_Permeability_Explore.html": "b308d3ed71d4cca2c7828fd406e50d43d3b5244e56ca58478976f336baecf114",
        "Science/Build/W8-W13_2026-27/SCI_B_W13_Where_did_this_material_come_from_Classic.html": "4aa9c44adaac06f5503a3ab6ad8e301a3a9bda672a7fea5216cb22d772197cd6",
        "Science/Build/v3_40min/manifest-v3.json": "574f45f03d752bb7559494a9033947efce666cf37287c4ffb3db178b9e95a6d4",
        "Science/Grow/v3_40min/SCI_G_W3A_Friction_Explore.html": "4440d1f09e347be72633b34fcf0e6185dbb320d6af9fd047d47bba76c07851d8",
        "Science/Launch/v3_40min/manifest-v3.json": "0db2f244f5160808d7e63365aa2ce82f30b9b9ff425aab357d6089c2b12287ce",
        "Science/Teaching_Packs/BUILD/Teacher_Notes.html": "4bb4475e93fd7ee427d72b6815389edef01b6f7563c60a14b5f522e6c5e1a3c4",
        "Science/Teaching_Packs/GROW/Teacher_Notes.html": "98f61bccd60382aafd444c7eab3ba3e7e484e5323ca585f9569f952e4f037195",
        "Science/launch-engine/inject.js": "5bd8266463b277052ca7e9b8a2844c064b1213b04e424bca767e8ac336b52395",
        "Science/launch-engine/test/gate-shape.js": "b9e17c97c0f0a19efb0068595e46de4b62f6f1e2ac2bf0ba06d4ec505732b970",
        "Science/launch-engine/test/health.js": "cc599709a0e2c3c6c517331f99b9f43a4dc3a29d4dc0e3c67cd1c017159dc9d4",
        "Science/launch-engine/test/print-pack.js": "b3bc74a66cb7057dad9d5f3face9ec24028978e5b85ca0bd5d883709e529fc99",
        "Science/visual-learning/science-visual-learning.css": "94cff82726164d7b1ef7315868ff8cb51eae0bf83bcf5590c838f509ee4e1a93",
        "Science/visual-learning/science-visual-payloads.js": "3f607c6cab15c006a5ac5d74821e01f0edd60c2e081fa1bcaad531ff765a16a0",
        "BUILD_ASDAN/Autumn2_W1-W6_2026-27/SHA256SUMS.txt": "211b71462d1e9d0907f7ee6adf1d00c49622ed814fb03eb1c15713e1a3c11a06",
        "BUILD_ASDAN/Autumn2_W1-W6_2026-27/START_HERE_BUILD_ASDAN_AUT2.html": "d251800aecfe1d80b52b0722e60f386b92abdcb2fca9d16adfa0312d54af2e9b",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W03/SCI_BUILD_A2_W03_L1.html": "272345007cd8687bd093b5f961e14e675246d370cc559167a415928fac193739",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W04/SCI_BUILD_A2_W04_L1.html": "f29dbbc05ba484a72854cae6324269e138ef28df2936b4efc009187db4907800",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L1.html": "d2c04dc875bd76e66bb2c1e2d86420e685d2471d7377c8673f1cdad03af9c83d",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L1_Classroom.html": "7501315f9b63dcac6a542d7104cb2210390a2e5317849d6c7f83365a4acb2136",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L1_Word_Page.pdf": "3348bef159ba269c7e900ff3b7a4212a7d85ce158e70db4ae651ae8608cce9bd",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L1_Tier_Pack_Supported.pdf": "7de6f9a1ac8a7d6cdd29b2aa027ab6088e7dbbd0b00d49245b87c6f2c87d79f7",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L1_Tier_Pack_Stretch.pdf": "a189f46b3c5f96a5f83eb33a79b7c399ec684fff35abdba81e0cd1a3ce174e6f",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L1_Tier_Pack_Standard.pdf": "df933ac3fc8f5fa6b0a51c8cc3e8a07ae19f73bc43167a8526db99fbf5c93873",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L1_Teacher_and_Cover_Plan.pdf": "c1a92e97aa94617bc1250de761704eabb064ff9b38349ea61d28f26a75a5bc57",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L1_Teacher_and_Cover_Plan.docx": "1ddb46a8535ca895520e8a4faa8702b6cbca3664caf80e76bb71543933dc887d",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L1_TA_Brief.pdf": "0ecf5614736491f8a3256eef0109c0cc0223092914fdb486761d9e4b511b680f",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L1_Staff_Answers.pdf": "4a107844a90a8b0ad4e2e009c1c1f5b38c2c561f2ba5a98b80be9fab63588e7e",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L1_Slides.pptx": "1a7fa6dc98678a4485ba35b5da85fa6e0d16a1d738c24c0a7203d1080067c7d8",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L1_Pupil_Resources.pdf": "f64975792ac75a8d0be5aea41d116cf57b9fabc16c2aeb7a3b86859f3f815d7c",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L1_Knowledge_Organiser.pdf": "9bd19182733edef3563e02f478ad34bd1c930ff4f43c96446c5d3b94f12ece57",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L1_Editable_Pack.docx": "f62d954e66c485ad3cc01b70cea4d2e210e354b25de65a1a49f36e6a9b35196a",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L1.html": "bec6b5967d003e7964bdf326526e6593e6843e40b37e9bbb69ccf5d6b9f8831f",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L1_Classroom.html": "8ca498739a332730ae19d74b0297c50ef08290b7b854a935c6f9fa0248333686",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L1_Word_Page.pdf": "f2814703e13ae750f51c373dbcbbe40ccd0d9f13072d83d11ae03c7e11fd126f",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L1_Tier_Pack_Supported.pdf": "4ad28d7a401d50ddd72ff438c0ef0b497808e187b521229f611c7462957ee910",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L1_Tier_Pack_Stretch.pdf": "1b4da080dcb1fd9ba2dbac8855cb1bfb0cb713df25b8ce323e7fca48eed354ca",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L1_Tier_Pack_Standard.pdf": "b347a104b8fa4b50ac3ba17a677a0a9cb7a97d688bf8c67bfb8847e7af8cece1",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L1_Teacher_and_Cover_Plan.pdf": "7d8e5d9e19131aec55d8ee9fb51ab313a0ff8f958ccca30a875b151ba4d1de07",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L1_Teacher_and_Cover_Plan.docx": "b1bf1137d971e6f5f56b0b9fb743447974cb4a63172e83afc64fe7e045ce445c",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L1_TA_Brief.pdf": "6f8c61a826a241aacf27f10a54b9bd0250be6329b4369e918e27af1c7c742c77",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L1_Staff_Answers.pdf": "75bb5e50e25fbf16e8f43306ed1f53936624fcefde9234c7c0332639ff7352ca",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L1_Slides.pptx": "8cff457c187dd237b8b67265ed3eb167c55f908e763cd26765e12e9d390a91f9",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L1_Pupil_Resources.pdf": "ebb03fe0ab0035421e897a18d27e84d819bac7ee1666e9acbaa3ff0d92222288",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L1_Knowledge_Organiser.pdf": "a5d02e39a64ce4184043e1e08789895ba4274b175c8175d40ed62816b6b0ea71",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L1_Editable_Pack.docx": "a7f8da1b16594457e7ed5b61ab92169e6090558aeb6db1355f8a7b78823a2225",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L1.html": "efe1d23d3e53f9f7677e903d49da77337c60a57a77a1badc1fcb793741af8a8b",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L1_Word_Page.pdf": "6c2306f4dbe994511636346e7540fd71bf544ad6da8f47400cc3c23437b553f0",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L1_Tier_Pack_Supported.pdf": "6d52f2440211c520c4c8c277f4e3d1760cc9d4b07592897aed71465b12567c65",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L1_Tier_Pack_Stretch.pdf": "9399acd8a1ab403424be6d7deac97dd3643b4ea7899d2cf1df3fbf6fc5456609",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L1_Tier_Pack_Standard.pdf": "01ecb241b0225794f093ee7e2da367ad1f62b3841159db49a9650024f20b5b18",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L1_Teacher_and_Cover_Plan.pdf": "fce25c13e9e46b74b3e6e9c495353afe5b08f789b3d5b721cf8856010603bdf4",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L1_Teacher_and_Cover_Plan.docx": "1809ca2ed3d7b8826084f71889048a62b9ee1e67d319fb6e9e0affcb88b88373",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L1_TA_Brief.pdf": "b746a09c0ceed54a750eca4bb7f09207bf160bed1d917a4b2fb3cdb90bef0941",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L1_Staff_Answers.pdf": "b54b397daeff3de43995e4977b284fdb1c0ab40abbe68274235130a54e11470a",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L1_Slides.pptx": "f12e5df1184159893a7c6a4582cc4e899cfa46e9c84a7b0033c692b33408cfd3",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L1_Pupil_Resources.pdf": "19dcf3251327ad9fec519dee206113611a9bff8e5f8b85aa699d4b9e5dea32ee",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L1_Knowledge_Organiser.pdf": "1e84f78e5cae1a09409c54e8ec1b175d30fbffa3da5c238ff0f3e80536e8db00",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L1_Editable_Pack.docx": "2a20c314a5339512f45d678a829672236d91b23e8c02afa1db1f87827a0854b5",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W03/GROW_SCI_A2_W03_P1.html": "acff9ed39925f73d236b92fda5c99dd0f48597cf09fab5811a2da7b528c1b0a6",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W03/GROW_SCI_A2_W03_P2.html": "38d4331a73b8d6cd661dcb10bbab40bcfd339d539588b17e8bb7369853b26319",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/GROW_SCI_A2_W04_P1.html": "03ae40c5784670fd3acf79acd4abd6f835ab5dc6e65eff5fe854219e29287eb5",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/GROW_SCI_A2_W04_P2.html": "f5f72d8903169a89a9340e54ca838e8d1865eb15a62342e2726b31943203436c",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/GROW_SCI_A2_W04_P2_Classroom.html": "99c7c570934debcebc2c79489e32e4c36e161127978903642bd5126f866c1fef",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P1.html": "4f0c633c4e673bde1cfae56054c625b8af8002e831be68b9e4a88401478caaac",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P1_Classroom.html": "1f1f9c88398e40f8c4eae43c9e0000936f290cd749c377331c8171bec91d1724",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P1_Word_Page.pdf": "0a691063cce660bdf5589f29e49b5cdfc7bce1215f307f6e95df400d8b3d720d",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P1_Tier_Pack_Supported.pdf": "23dfb3eebd80500ba2d9403122f78dff53bee5bcc879d5e8a42211e3c0fafdda",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P1_Tier_Pack_Stretch.pdf": "4986e949fdfec7cb040876ef4bfd39fc3a0acc06448aaf85dda837f1ac122479",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P1_Tier_Pack_Standard.pdf": "5f320299de8f6fde5276640a84da5d74a90f29f0354d4af247dc8d0571e83717",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P1_Teacher_and_Cover_Plan.pdf": "f77447a486a6d5ac94ef3d3025314b32db946b66495b863c5011672c064ab552",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P1_Teacher_and_Cover_Plan.docx": "bb55c2307ce0768f71146776d45b56626c7b401e651ff39ff62741cda157967c",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P1_TA_Brief.pdf": "6d7aa23e53d00bca13366a6ba2236b01b9cf333380b30a3e09bd764e319f4553",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P1_Staff_Answers.pdf": "8ac8afb4447aa616ee511bec4b91fb92e5fd10170e19dffe49b7e20564f5a424",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P1_Slides.pptx": "d2613f8fc1436d3dcf99f6a12776e1f08c27f4da70d9ac0f0f989538c535e08d",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P1_Pupil_Resources.pdf": "63d7f4733f9fc2670e3fc16b31898c2a78f76fd166d0b5c30fe4216416d17935",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P1_Knowledge_Organiser.pdf": "c990f7bce1c5dcf1053815da0a69456ff5b1a3a635e2644be15a149823fa8a09",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P1_Editable_Pack.docx": "10f6b25b281229c3cae6a3bf67589c7892ca74433e1a26e2d4f1e3c40e1a87f9",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P2.html": "b9f8eeb80cb2bfb4df515381c024e08c6b69d37992a15c495d39cab35d21cafa",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P2_Classroom.html": "538f554295dfed88a88ac2bdc8fe3383f6311bc90254f887769725286dfcbd63",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P2_Word_Page.pdf": "679ea2caac1e7a08bb02012cfe6247fbc411990da3f4eebfcb7d155c61fa3477",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P2_Tier_Pack_Supported.pdf": "2734b0fec2744b60548e47fb02aa33f9def56426eb48f13312fa315985597b09",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P2_Tier_Pack_Stretch.pdf": "7216fba225be36d99256e679389ed1b6347eab85f4b685078cd7fa8511860bf5",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P2_Tier_Pack_Standard.pdf": "00a969c3a47d728c89352018836b82452c694ca6dfac27bdb410a25c37508cbd",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P2_Tier_Pack_Independent.pdf": "f77f2f3bd3223f6e78e17e10e37d40a65d2a427d22f79ec1f9218fcaaecb7a7e",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P2_Tier_Pack_Aspire.pdf": "437e95d27a8698552900edff745b8d4bd9a3a4ba0710cf6de8b8c147baaec1e7",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P2_Teacher_and_Cover_Plan.pdf": "803076fe517b24312811f4acc86295e89e05262309b98a8389a222f6561ba28a",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P2_Teacher_and_Cover_Plan.docx": "710ab39a1e91012fab42c8fa75ad98fc7fd0bb407ba200726955d2eb922d5eb5",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P2_TA_Brief.pdf": "111c63e81a28b4cc538e575f89dabfc42c8101ea3deb2ab15080e4b605740234",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P2_Staff_Answers.pdf": "ed8bfc17c686fb34ec925429f6671885e1c556eea32990cba28d51add2cbfbfa",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P2_Slides.pptx": "27fd9d9b37cc1c160e73771e9a5435a3eafca97b07f34d899ba3a22883ad0158",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P2_Pupil_Resources.pdf": "2ded9721f93575d0e3f1e52e70f32966d35fdb2e2b3992369e6a1be1c1298826",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P2_Knowledge_Organiser.pdf": "db7a487ffb91ffc0c7b10bf5cfbd04023d14654291f7644a18e0b08db8ff914e",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/GROW_SCI_A2_W05_P2_Editable_Pack.docx": "bb358a831fa5bf6a7e9774fd975f48775562ab8d4cd35d091a47bc773f1e6f1f",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P1.html": "a539fcf9c91ad9d1e437b79610207af62a6ce3937efdc7f22f946c7b77413366",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P1_Word_Page.pdf": "f76c2498b9efdd4b165da512bf4bd6307426740a88d1da778d5184836f6adf1e",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P1_Tier_Pack_Supported.pdf": "66c7e29f1d5638a1ecf010f01f28617f61b4089941bbbd406e49c7ca3b2b2405",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P1_Tier_Pack_Stretch.pdf": "81150f2b87d394e950a16dd8e5901d5aa22554a1fca46af024126bac04a73507",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P1_Tier_Pack_Standard.pdf": "007d892feaf5adeff85658c1fadb91b8210f579aa408a86e1c22903b8f13e045",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P1_Teacher_and_Cover_Plan.pdf": "18a40c77c0c71fb3ef2db097a1fc6c88d5203eb69ce381fd9cfb50012e7dec7c",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P1_Teacher_and_Cover_Plan.docx": "3b2cd7f26ebfabeca39e6aa231302de34748044bb241a0e08f9375d1b2a65a94",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P1_TA_Brief.pdf": "eef90c55b94daf511c099eddd5bbd5537903cb33ef9c60a442df8e46df99de7c",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P1_Staff_Answers.pdf": "f0b8da89492724dccb13e13ca84bf4ea558d5280afb42a5c067d4decfa2ab016",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P1_Slides.pptx": "163cfa93a490f1f6019b1b1966d70c320a05a8c63ef82501948d880346710cd7",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P1_Pupil_Resources.pdf": "3fe2715526a6b2f766097ee7177cb2dee61abe68bf2ce92ea1d870bd81ee1001",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P1_Knowledge_Organiser.pdf": "a2fcef9bb2b70e120fedaacad9ccfb9075e49573e3508d3a255bce87cd07f2c6",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P1_Editable_Pack.docx": "8273d1623258502e6b52b493edc52a30d979d2aa3a4cbb1a6bace306ed25d20e",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P2.html": "257ee74705d2821392d4af485fa8e28a4c0c488d65bc050d45080d1519f6597d",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P2_Word_Page.pdf": "762e62e28cc5876aa0d682132e8d28ee738c1d72d3c7b6aeb71b4eb4e9f5120a",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P2_Tier_Pack_Supported.pdf": "fba6448adf8888762e489d3777b3e1e932231dcd635c926d3650b648eae604f2",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P2_Tier_Pack_Stretch.pdf": "f1780d82f374f06f16a85fe4735f67e3134fa3d922e46cdb94be58536536efb0",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P2_Tier_Pack_Standard.pdf": "dc0d4a058c770837b671e3a3361b83a44384771b9743f7ec9658959f93877703",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P2_Teacher_and_Cover_Plan.pdf": "c9e6dc5ff4ee897f088a0850dea6e9df48516db11647030ecbe667329af8108e",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P2_Teacher_and_Cover_Plan.docx": "a75723ef95b59b00648a99d6811de01df155e47ba39002f9d903a47993e11b81",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P2_TA_Brief.pdf": "3ddffc428417445db7a7b44b743357a119fddec3286adfb7a0e5a32b6f151982",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P2_Staff_Answers.pdf": "d66272e4f620bee1c94b80ddadd1d589f55c06b3fc4f50a83649ad5a62867689",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P2_Slides.pptx": "d4eff49f8ca516db263f0951a8ceb5eee7dfd243f4b78795ccafe9dd6cd14b08",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P2_Pupil_Resources.pdf": "60824c45945843e186808af48a63103ad8f5a548b738b77a751f2df3fd665053",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P2_Knowledge_Organiser.pdf": "a4d50be1f9637c55d1fea97e42e45168348527fd7ba4a720ca4b2e1b82d89ceb",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/GROW_SCI_A2_W06_P2_Editable_Pack.docx": "9341d4b1db58dd3553fa46b855728c6f965679b380298e30016374113fa8e1c5",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P1.html": "439cb0a987c1bdd1c8ed2aae59396ff61d7de2aec819f0d0eac6868012eafabd",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P1_Word_Page.pdf": "f7f4b6c2626f9dca5e47bdfb5ffe3cf3ecec46d541e8641f409c02efd0b34476",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P1_Tier_Pack_Supported.pdf": "949c0ebaf5336850bd75aabe7dcc2ea210a11b03afcf61f96db760de71c712be",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P1_Tier_Pack_Stretch.pdf": "2551ba336dd5d65d63d047cc06189baf31d0c938d611f7da0f0d84adbaf9ddd8",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P1_Tier_Pack_Standard.pdf": "5c6565a486f778fbbb9ffc9d5ee6aeed375dd7c138eea5b2f4a7355d5eae1cd4",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P1_Teacher_and_Cover_Plan.pdf": "558711563a7ade7262cb956507740356c0b40dd1d1517314c796508cd0af92ae",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P1_Teacher_and_Cover_Plan.docx": "1c70e3727653242b04f43653388de2295646cf04640cf8d55acd6ab4b3efb369",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P1_TA_Brief.pdf": "63b9bdf34c71a9e82a67e3cc82662d0ff81bae1b9d6c805c53b7408443d3e75b",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P1_Staff_Answers.pdf": "7c2dae2865b64f116d0446ec3507efec9d1bad9c6b0d9568d2846553f0e3e679",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P1_Slides.pptx": "acc86ed92920a2f8512c1fdbd0d50cee3728ebed748e01637025e10de6f759b1",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P1_Pupil_Resources.pdf": "721d54ad52c01443ed73473995824045bf045b95771731b222c97ffb51157826",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P1_Knowledge_Organiser.pdf": "55856ddad0b0082fb6abbdf58f0bae772112c0f28ba74c4c61eb6502fe30a84c",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P1_Editable_Pack.docx": "2ff434e9ef763d4ae165200b69e2a6420184c620a784ce53e34cab32bca67f64",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P2.html": "8e3490906d7c5d0c979b52fa4183e8e3da7517c034a8f7cc1fd1a8e05c14a065",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P2_Word_Page.pdf": "86d0ebea0ce0a62f4049e369fc61efaf75f51de2f5dede7faa512b71ad6adf10",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P2_Tier_Pack_Supported.pdf": "8606f75d67052b08cb00cc61bbe8c1f9e784fc28deb19b0789307f71a4f4352b",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P2_Tier_Pack_Stretch.pdf": "fa6749d1eb4d16870403908d998a3abf7acc3f7c87b239f9f33d12a49db46f9e",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P2_Tier_Pack_Standard.pdf": "b0d3be03d75dfd8e2e97b83734cd50e3c682acda06f1dad8286a8921414714e1",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P2_Teacher_and_Cover_Plan.pdf": "0b759d9702e2ae1459d530533a38692c3f9297ff3ac9ef287ff2ac44e3e8c6e4",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P2_Teacher_and_Cover_Plan.docx": "b263b01b950f440ffd114745e4ac6ae0adc1cf8d493be0e152d1a6c9efd51618",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P2_TA_Brief.pdf": "c18c9fa76cad515b56bdef7a9f390ba4eddf69bfb5c42200051433b44ea09fbb",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P2_Staff_Answers.pdf": "a77c2c2e487af0772623742b57aa9ffe95a142af83b72783e3a61bebdb1828e3",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P2_Slides.pptx": "05ef9a7a3bac9fa1c9a3660627698a71b0134253c4d3ddfa9a6e00d9c96abfa9",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P2_Pupil_Resources.pdf": "b1c34dd2a1fc9d41d6e28562c13ad5d952b968cf4623502c17bccead8143de21",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P2_Knowledge_Organiser.pdf": "028800b0174d5f94d1d9b9f71dcb3e1dc9efbcc5de0ca7c775895d83d2543dec",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/GROW_SCI_A2_W07_P2_Editable_Pack.docx": "09ebdc7eccb5ac732135075480206016212d3473758e4fece37eb617e466bd1b",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W02/SCI_LAUNCH_A2_W02_L1.html": "ded1674cf38c653d0bcba85472679f867cec8b1d785103a227ac23c04c5b656a",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W03/SCI_LAUNCH_A2_W03_L1.html": "1437b8cae0ff95f04e8ccc90d10e5bf80590c03d494994b46798f79288a42893",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SCI_LAUNCH_A2_W04_L1.html": "6a5626424c8eeac9dd70c20c5192667d36eb80cf004eae5c546d7390295eadfd",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SCI_LAUNCH_A2_W04_L1_Classroom.html": "185f1434a0a34ed37224500c83ace6d93ab38a167f751a1f3dbaec7f21760179",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SCI_LAUNCH_A2_W04_L3.html": "c00452c1f11094cdabb4f2adbc672493c7fe1c696a5965ea1642c682d64142b1",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L1.html": "567bd2db9b186370dfa21c2356102852fb8ceb9526b9f3ec4aaea5c169aac0c7",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L1_Classroom.html": "041d03bca2fcbb7c9328a062d93557b852d5e50f4ec27d2ee2d58d55b4a3f362",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L1_Word_Page.pdf": "2ae2445233a2609a91343ebbf1865261386478b425fd4202f27a2e72e5c7d054",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L1_Tier_Pack_Supported.pdf": "f62fbf8d3757267d6ef30fdd99f78a8b7ba6a21b1bda49e609badeb3dd92955b",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L1_Tier_Pack_Stretch.pdf": "455c362e74ce2ac4c7770c4d0a5d5a96033dff8962c16f23de643d95fdda081e",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L1_Tier_Pack_Standard.pdf": "4abb76091b16afdbcd27bee7b9a1f73d722f99d3299966f46577c939538f9e4d",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L1_Teacher_and_Cover_Plan.pdf": "72d4e55f9387ec2a804b9fd627bf33c467a3a198e3b2ef63cdd3f2f200953f80",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L1_Teacher_and_Cover_Plan.docx": "a9037d7af0eebf6cb7bcfa4fef753f2cc69b66caacfdf428b4e1d717dc25210c",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L1_TA_Brief.pdf": "c6a0c8a8f2bca0e444bd05fdad84bdbb1ca05d67b43cd0022447f4effbeaf9f7",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L1_Staff_Answers.pdf": "b5f4a6dc9466ce80da9c2d4590f64166138eb216e7debf25b63702a9e2b63f6d",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L1_Slides.pptx": "3818454919c49149548a3f6fd5fa33e508260771ce9ff24a9674a349bccfda5e",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L1_Pupil_Resources.pdf": "a8174c99a079043f0c62fa9439355f9f99c05d2ef0b353094a374aa1ad634d6e",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L1_Knowledge_Organiser.pdf": "05afcf3761728fae259920dc34952580511c179c85f3d7aa18be0ec69205bb25",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L1_Editable_Pack.docx": "7bb3dfc70b82faeedcf16bd331331c59dd1882b47fb09ae060b8ffcb9de62572",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L2.html": "20aaa0f12107297e197bce0920ca3981c3ebd43c6472a93dd7f872ee31b2cbd3",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L2_give_out_cards.html": "49a02124a6132eebf90d3f01f3a504469f7ec6b82216df5137a6e37ab173a816",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L2_Classroom.html": "428371db940c997528d0eca78e3cfb5bf5e38684f001558da61b0a25ab8f95d4",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L2_Word_Page.pdf": "f0004e5510e68caf890a7bea6482deeb69b20eabe8fbbaa25196a1fa3a3a2861",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L2_Tier_Pack_Supported.pdf": "7144d7a1734084a41445f42ba933e2d014c11dc8248f594beaf4efb036c2908f",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L2_Tier_Pack_Stretch.pdf": "a26bd0eb693c3158aa2ca5103ebb2e1e83100009f5615bf195ce4a354b4f3c28",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L2_Tier_Pack_Standard.pdf": "40f1847ab46a49a05f1302caec6b00e6f302b2e7bbe49651e61af38745d9a513",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L2_Teacher_and_Cover_Plan.pdf": "c4138497bf6f329d5ed0425d105a3c51a3e8e9d2ebad04f98dbc9768c5251141",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L2_Teacher_and_Cover_Plan.docx": "987d02454b217ce7d05501be02e9de9fbf9b6cbbe6e661fe1ddb8d5838bbb6c7",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L2_TA_Brief.pdf": "654e6684966282f4c71a76565202d759b2ac171e3d338e81934f13b5af57cbcc",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L2_Staff_Answers.pdf": "fdaf2eb9df4d2b81a9cc77d20f2477437ee908c9808acc792e23153fa946641e",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L2_Slides.pptx": "bd02b0698481446b23e23a25ba0ea44b0a1d5023c16f38cfdb512fabb1172a5e",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L2_Pupil_Resources.pdf": "dcf0ba50ad0cd116d1920465f5cd084901d693396789491e1f77e72bc0065bfa",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L2_Knowledge_Organiser.pdf": "6f42b65b16504743b0f7950fc090e2fadb8e834e4e320e611744403f792bbaa4",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L2_Editable_Pack.docx": "18a9a310c583c8b6e33d060b2836a4eb1fed556650236049607bef2b509295c4",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L3.html": "58f9b4f678743032ebaf7237c32c30384fa396b8d50039b1006626b7ed299e38",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L3_Classroom.html": "b918a3348deaae206e08d9477dc004d24ed4bb345eb3202811dda61b4a61b02a",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L3_Word_Page.pdf": "14542c77eb65ae5a84429dd459eefe4853ef9319996242d98b4ed6b4c3bbc221",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L3_Tier_Pack_Supported.pdf": "ef5c4df7504ca81518222149467f53768e1a3c545e7a99d48a1ecb6047b7118b",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L3_Tier_Pack_Stretch.pdf": "197b13bd4bdeb404e46692beb23ac31761c840328f2ffb8399e12385b77647a6",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L3_Tier_Pack_Standard.pdf": "981a372bba082524eeec233ac3aab81c7dc47b92c224d5d611bbbd6fb698ee3b",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L3_Teacher_and_Cover_Plan.pdf": "703e86582c14b705ce8c38f81f0a0cf3befa0efe8466fc645a7fa473e3c1e7e4",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L3_Teacher_and_Cover_Plan.docx": "bb952a088739f647d3de03962735326d35884ce506fb2e85f3ab3cc5a8c7390f",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L3_TA_Brief.pdf": "1ed23ba366073e0061579375a3e711a24fef32d2bd76eeba511b2326aa9539a8",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L3_Staff_Answers.pdf": "83ddbec65a5c8f4760e99f3077382d8270f3812f927a9303c0e6dc65e9ef7b1e",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L3_Slides.pptx": "94d98e95db4f25aac03500c7b657d11a9848d3f5f1c474ba31f5123f45ca3e9d",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L3_Pupil_Resources.pdf": "de0dc84d8d5232bedeedc99dfe7d64d7247c13805386c4bdf59db284925fd833",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L3_Knowledge_Organiser.pdf": "cc98a9350ac0744c3655610fac4d832ec197d6fee0f5aed27b578e35fffc6078",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SCI_LAUNCH_A2_W05_L3_Editable_Pack.docx": "8641ad46f3766daf3fd814a090064ef9d035fe9fb8673cef5bfe29012f8b8ec6",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L1.html": "a7c5f82b3d1a62d9bfff3871256c573caaebca2163139df8560e736797c311b9",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L1_Classroom.html": "432c89a3c69a623f415686c72da8a58ad890cc15a91507d993d857a286a5e0e2",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L1_Word_Page.pdf": "f0742431009cfb5edb9056ac66bfd6e7605a320db1ab0840539928984a6672bc",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L1_Tier_Pack_Supported.pdf": "88fe388e5f8374d6ec39f2b7d2b7f92059848940c0b6893893cbd4993c9b118d",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L1_Tier_Pack_Stretch.pdf": "bd3dc3e19e79db456c1c516d8965b7dda50edbe58185cb5971969897bf4b06d8",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L1_Tier_Pack_Standard.pdf": "cd39e1f06d44e05907278daf7c3f07d54fe5131e326acecba91259b860c96e59",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L1_Teacher_and_Cover_Plan.pdf": "eb678b508d6f8ebeaf6ebe1c2104aeff8c909fc5bd22098475a204ef5765b780",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L1_Teacher_and_Cover_Plan.docx": "1947ab9b1a55df43038137c9e21294aa964a2520e0c13a263933048dd243a56f",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L1_TA_Brief.pdf": "5c5f138a9cb6ef3a6f483e2d49328594b3905df66d8928c3275376741a166819",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L1_Staff_Answers.pdf": "044cf00ad346fe00f3a7ab2fd771532e8e3a068821547f0af140524bc8850c94",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L1_Slides.pptx": "eab4e7b81ad422e947c70faae9d7326fda0996399e20bae299d086742e9fd649",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L1_Pupil_Resources.pdf": "068d0435fd27133e1adaac40adc46c3e91812315dc03c12985ff891a69bab103",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L1_Knowledge_Organiser.pdf": "cb69edbf31b035802025bc8610a1b292e743074bd95955af85685905b93177ea",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L1_Editable_Pack.docx": "186b029941b9fe710b43f900304e50672a423e6cb4c99598e89e70a4757c0ba5",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L2.html": "7c6052eb17e8a51c3bf4339bddaad6213ce6decd8c5bda27c890e8249effc638",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L2_Word_Page.pdf": "871f589c6c8c97b4b34ed7e74efc0b6a78c2a0ef13748af42580854c39c8759a",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L2_Tier_Pack_Supported.pdf": "488cc4b0fbb1862e87005a9991a7a66392ab48275640ce3dd1498a0c6d3b68f7",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L2_Tier_Pack_Stretch.pdf": "f3ea863fac6f8bccdc8f3e133557a53831796b77302fe841bb519a32bbbe3da1",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L2_Tier_Pack_Standard.pdf": "991d80640ec3369453c213fb38cd1eba900d47594fd74fee964e5015b4ba719a",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L2_Teacher_and_Cover_Plan.pdf": "e58bf68b39838e2d0c135b2bbfdcc0500b7c7a2ea39385d110c0012852e66675",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L2_Teacher_and_Cover_Plan.docx": "72baa3857bc1e4190622a8d6e06d521711532ade1588f0edc737aec568b0b7c0",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L2_TA_Brief.pdf": "e53d20a055312dc7cdfbd65963f53728dfe16234bc547de4a56899a2570c83a3",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L2_Staff_Answers.pdf": "95a91fc6a2466d94435c58472ae0ae5cfec87473d79d978b2e20953509247969",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L2_Slides.pptx": "f2d071320d464ac4a5f97a4ff2b3c8a62e14d89a48497df3906df1b58938b893",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L2_Pupil_Resources.pdf": "9c9f4c1bf652a0402d56ce406384232f12a4ecc686fd0503d346fadbcec95e5b",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L2_Knowledge_Organiser.pdf": "75ca4eb249a90abe3c0d0cb3351cbccdfb6f5f17b45ef85e6f706a542666e5ce",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L2_Editable_Pack.docx": "c5baafd4a81a95f02a91b95949fdbb28a13e9e1c01b530eadce1888745ca3ba7",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L3.html": "fa54c29c5b83cc50587030b1b7ca10d67ac957950a9debbe719c9c2c9de92a19",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L3_Word_Page.pdf": "eb074a3abd3caa13c15468e36b171041377dba7773b7523768d3a06e6ffb99f8",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L3_Tier_Pack_Supported.pdf": "204ff081d4a40dcc13a4d3b9f55fe4aee8fa0150773bb7b30113e45952f563c3",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L3_Tier_Pack_Stretch.pdf": "7cdbca7c72faa0330e0255eb409c0f74ff773b9b6dca21d5fb328028f4447824",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L3_Tier_Pack_Standard.pdf": "2072ea27ee90472230c3c09600647b7def69cfb01b72da4597f3fd290f0cabf1",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L3_Teacher_and_Cover_Plan.pdf": "fa4fb1579c306fb5e2e0247a2624f433a13ccfff3805aa53e8cc451f98e7790a",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L3_Teacher_and_Cover_Plan.docx": "b9d82a7a1890a212654e32ce95a1b9e10dcf58777b55a4e8f7f0df872f0aed63",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L3_TA_Brief.pdf": "5116679980821700439e35f4c7957d84f0d3fa8a05e26d003f0280f818d33175",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L3_Staff_Answers.pdf": "63865eec8aa6172a3d4bacb2d0c7b1f3103f4e2b25d5d68694b6a6d8c57a8861",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L3_Slides.pptx": "e5639f5477bcbca9a48cc6c6663c7b0b4371b9c41627c883ecfaf35864597712",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L3_Pupil_Resources.pdf": "7c39e96ef8bc88be946d30de5c67bd410de5374be54078997d50d6592c490db9",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L3_Knowledge_Organiser.pdf": "8808a5ec50c15de2fd8c293037c87118b832386639a803dd27c9264b664c8f87",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SCI_LAUNCH_A2_W06_L3_Editable_Pack.docx": "66dbfd14e4554990b9550f909a536f842839f4b72fd143803075a69456c4c6f3",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L1.html": "9fa8087878205a8abf85f2d8d4faef0d26427f95dc53434edbafa8bacc42e4e9",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L1_Word_Page.pdf": "cc823f67dac87bafd1b6f008eace31917f241b2d950c4fe47f3f522aba954d39",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L1_Tier_Pack_Supported.pdf": "047831c3da969195b38e71ab3ae2e20010bdf26b9d01d6e0af6fea4585bdd417",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L1_Tier_Pack_Stretch.pdf": "dc5310a889f9fe0ee9565c89da35cf40d401c86107f2b54bb99a2448c8f7d250",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L1_Tier_Pack_Standard.pdf": "bad60a0748fcaad623a7d45be6e851cf2b98b0b5fa17027c6c549294638c27c7",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L1_Teacher_and_Cover_Plan.pdf": "8a24d5f592170fcf916c8521cba5522908428aaaa0fcefa9164e54cc60336a9f",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L1_Teacher_and_Cover_Plan.docx": "9b1bfeeb248ee35159d08c701b1fd45bf217b9ee902df9307f2d7381cd742690",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L1_TA_Brief.pdf": "357ab8dc9546998f45bb7a69c400e6517bf0e2a1b963c4306c1f9f2379ee7ed1",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L1_Staff_Answers.pdf": "858594446a2e7c1a7170464d3720e1a85d86926774128f2d4249a9012fc86560",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L1_Slides.pptx": "08c543789be3732691959ba021f661e50efd0650104539274abe18f8a9bd7bbe",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L1_Pupil_Resources.pdf": "e1781fc946542e8123137a3c377998ee3b7ce4e88bca8181b06c2f298ffd4c89",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L1_Knowledge_Organiser.pdf": "9512d4b3d873416716c360ef76307272da6e3d520089a947f1392e3b4504908a",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L1_Editable_Pack.docx": "f9659271687923baf61478a1676d90ab3f10e341912cdd7cec0dfd6c7e0d44db",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L2.html": "bbc28923da89ef5184a39634c56086a7cff28a944da8b5430284909af9da2970",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L2_Word_Page.pdf": "bc2d03c9eed93666730013ae1439e367d71db2469b36ca5f7a488fbe10c8faa6",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L2_Tier_Pack_Supported.pdf": "4a5c725a7fb0fecc231656ac9ddebe0423d2ab04544dce5887b4efa0845e0305",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L2_Tier_Pack_Stretch.pdf": "c6ec6a199e13a8e34634828e66b88da84fa4433a1d65c47474512c9def3d8565",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L2_Tier_Pack_Standard.pdf": "c7c1e6f5309fa1dea98fd97cb4ddaea3460a53d590bc1356e52d04e9f210a9e8",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L2_Teacher_and_Cover_Plan.pdf": "9832eb08eb8cff1baed344728a3143bb021fcd9541fd6d64a07b84b21ede4866",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L2_Teacher_and_Cover_Plan.docx": "57dd6b2728907982fd8ee4c849f4f0157f7679daecc1a29eabc0cfdfa4100165",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L2_TA_Brief.pdf": "8f3870cdd7eb940b463aa1339ea33dd953b14d6aa9c17c57d96f0f0ac91ae5b8",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L2_Staff_Answers.pdf": "8bd79dd74b66204222d4901d4051a682679c997bc1d0c4e98fca2bf4561ab4b0",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L2_Slides.pptx": "b18110b8c3d75808bc2bb8b6db0d51b3359f8a863aa9b0d7e8cdae6c3b814e07",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L2_Pupil_Resources.pdf": "f8aafdd26444a6863a9eeec81f8560e92c45c4fac7b1fe45900fb915959509e7",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L2_Knowledge_Organiser.pdf": "061784251c3de618685a554e2f522b40d0797a41e54b0fde04a516a0fa3a042a",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L2_Editable_Pack.docx": "0a2e682237313a7bc90ce7cc4852fc9c9846507ef1efff1fe6172929d9fce9f7",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L3.html": "7d672de485aae3fbcdac702767e418118ed79748837e07a9c7d13c317b3b91a3",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L3_Knowledge_Organiser.pdf": "e7ebcf6c2e32d434abf73e65a7d376b4a41938afb6f80e21f8324e3b1137b133",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L3_Editable_Pack.docx": "11121a0ec7777fa3ae1feec18ae9e903f0136b3d4bcb735393b64f844143bad5",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L3_Pupil_Checkpoint.html": "1b808f8225ddd5b872227223fe044964dbc5ce05dbc21a41576bf5c33d09a87e",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L3_Word_Page.pdf": "ce3480c94e63a7313f8d95b22d18c61a4c02e82f5756ab85ee950d18a15e67e9",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L3_Tier_Pack_Supported.pdf": "941e4931e7f0fd82c79a1970f8a31737bd19a28415cc7f95f6b1b1dbcebb50de",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L3_Tier_Pack_Stretch.pdf": "97529b5688bcc2587e24912d5a507c1943c2ebfde8c2a648112eed5cdaf6502b",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L3_Tier_Pack_Standard.pdf": "8e26ee474c5f0d13c55cc9f8c9cf459cdc818d28085c77f919648a236c2a9b97",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L3_Teacher_and_Cover_Plan.pdf": "874a20c5982b56900553a51fd84dc61f5cd4bab142f61f160f76f0d2f27e2302",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L3_Teacher_and_Cover_Plan.docx": "8ea0e6c9c924918b4db15635647057eeedbd9c652cf9e73861963d0b34a3b496",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L3_TA_Brief.pdf": "87181593e8f9dc4440742791fff3ec8f2afb81e37a6644acd79fb0fc4197baca",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L3_Staff_Answers.pdf": "416e4f9129367ed958ec4ba79c75b121af08521e9da26c73e60fb277bda3b8c6",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L3_Slides.pptx": "9d524227c0f8a9517c58692654c0a760b5fece4e76d8da5be57e21ce449184a8",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SCI_LAUNCH_A2_W07_L3_Pupil_Resources.pdf": "da97de85f957b3ad2217780faf25d86e1bec29316a24f4afc6e802109de28415",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W01/SCI_BUILD_A2_W01_L1.html": "11fff666cdffa2dd7513535d67a9d35938aadc94a34305b5dc27ef7ac5743d66",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W02/SCI_BUILD_A2_W02_L1.html": "d6f185df7bb651f93b05a3f909c04d17ce9c3936074af523a124e8c961345383",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W02/SCI_BUILD_A2_W02_L2.html": "9386aee5b93fe7914bc22708602f007e355c03011199c834b0527c56f181f96b",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W03/SCI_BUILD_A2_W03_L2.html": "fdcfc42dd774dcfb713f297e152dca87c113cc74e75df8c7332331d5d6b6602b",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W04/SCI_BUILD_A2_W04_L2.html": "003eca90c0d8bbde62c3086e07cda8435e54d0abfc51d1728824db645d7e1d26",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W04/SCI_BUILD_A2_W04_L2_Classroom.html": "ce44d13b3b1146f1a85ee63bcc8cc09b8c79c6bb9fb49791f036baad0641b8ed",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L2.html": "1380c427faed2d10c3560de412547e30f192a2663205b663251a873e3c7ccb20",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L2_Classroom.html": "ee1287a8cc59aa7306e1ceeae7fc7d0d9053d07bf432209e1da16b99eb1127fc",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L2_Word_Page.pdf": "0149bc56801d8b3414d59c06a4b9925d9008578df5dd0461c7571ce4ab41398d",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L2_Tier_Pack_Supported.pdf": "f15aa59038faa80e4747792c7209f4b242ac8f4d9452953540b58a88b04ab728",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L2_Tier_Pack_Independent.pdf": "c7f59ada95305b28963ce8f660ebc868d8d31a1d193127edea5c3478d076b908",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L2_Tier_Pack_Aspire.pdf": "5aac9cecffa55ae721a21c851b85d4f6413f2af21920e0a1563e198795d67868",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L2_Teacher_and_Cover_Plan.pdf": "3570cc7ba9354d575d49840eddef20b97a104fd1559e70025c39deacca641892",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L2_Teacher_and_Cover_Plan.docx": "c06c43d835e09ae3c9050848e247cbd6878f4b02226f296df4ec0e1e73bb2c38",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L2_TA_Brief.pdf": "b61cce130ba5cbd6f7db0e3fd6b4d9c8eb826debc5db6934c3a1cc2cc0171641",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L2_Staff_Answers.pdf": "c982d07896e82f286fb6ce1c9e4317c9667e5a39fcde9e813f79b957b0318f71",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L2_Slides.pptx": "c954f8ea94d5c5e9c2968f0d2aa0db45f8b553f58cf4fb8ac1aed9ed1fa879af",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L2_Pupil_Resources.pdf": "51efa237229eddd841186ea43ec6aa2d545854867ca4fe215e6be3c16b53c4e3",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L2_Knowledge_Organiser.pdf": "ba4b5a7270c7a7e467eaceee2d1e61ed528378337d7cbaea0be449cca823d603",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SCI_BUILD_A2_W05_L2_Editable_Pack.docx": "2ef04038fa163e37ca4f72d51224dd8cbe556c627faed8de2205740a3d9511a8",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L2.html": "ca95dbd3793d92e8936c67abeae699cb6e93498280202173ef86efa34966ff13",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L2_Word_Page.pdf": "bb5e4fd62cba98d2b184ee52e2ac5e94f32a420f2521addd861663c74553bc3c",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L2_Tier_Pack_Supported.pdf": "fdf67e3f82930d487b5f934d69414afc73ad2c78d51309ed8801b1ecc9c632e8",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L2_Tier_Pack_Independent.pdf": "bc22b9c342d457e9cac21d352ee17ca55fce68473868cc62370a02559808f8d3",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L2_Tier_Pack_Aspire.pdf": "dbe901a38660489ed4beabc78bf63a6b155fb39c1702d850419323680e8ee20f",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L2_Teacher_and_Cover_Plan.pdf": "29e6ffc481a7607f53290e0025d0d7c088132070017d4a9049a3b6b3e3dd4f76",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L2_Teacher_and_Cover_Plan.docx": "4a070a7f3132bb7d1fff0a88453740d6a2a1578ee5af6f12b8c3ae627679ffd7",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L2_TA_Brief.pdf": "27be1f4817cdaa767cd5c4826f1a7260df6bf55b030d47ce676e59cd59c39435",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L2_Staff_Answers.pdf": "41a71c6091089b140bc3c7ddc67431d259e330eb600c50cc26f7d3174212e545",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L2_Slides.pptx": "a079a2ff1e62a37557c28ef4234c246e7ad52a19a826cc46cc0abc3407abc0b1",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L2_Pupil_Resources.pdf": "e97dd7f2fbf469956b9aef252673c06d52abe021e05a5116dcf4804be3b396d6",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L2_Knowledge_Organiser.pdf": "8c5d8f022e8f44ffc14e9c43eb903be04de49834409812a1d3613e61a1f46cbe",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SCI_BUILD_A2_W06_L2_Editable_Pack.docx": "f3413b0b0c3de2b60501385a2a31d1d263b83e83123d2cc932566a7cbe73dcdd",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L2.html": "10d44377162f38a20c5258a352ad97319f0856a0b5eb8379fa9eb8ae633680c8",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L2_Word_Page.pdf": "155c0cb7a369a76c8a6d1571994bfa7419f98e8350ad8c73a008a772a5cd0804",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L2_Tier_Pack_Supported.pdf": "3bf433a872e68f20fb556ace328b8b7f4c1d229a675b5e6da5339180021322f0",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L2_Tier_Pack_Independent.pdf": "b94548bad258c0c35087928a3a28a87c3d2af1cc342fdc839fc08891219bc807",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L2_Tier_Pack_Aspire.pdf": "fc3e07c2a229a2b588d04bd5f6fb82e6fac4fd0f03e5f3e34d0f7cb189e575ed",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L2_Teacher_and_Cover_Plan.pdf": "57a6430718c8534120574264e0f6c4b6ed8b4b4bb0809973cfb2e056233f04e7",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L2_Teacher_and_Cover_Plan.docx": "1a2109f5fd277672d7dfdfc25b472f9f82938a1789a36ef2e8c80c0812034a4a",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L2_TA_Brief.pdf": "7e5b9becaf5df7001a72bfb2c5b00bc4a46e46ee7960af9c94385f1858779169",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L2_Staff_Answers.pdf": "66f6194e9142944131fc379df48269d25b5be62c620c50e5ee3d3653a6b32d97",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L2_Slides.pptx": "db30ac75d6d3af473f8745f7d672a20295fdad17e7b671ca043e7f5d4c767491",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L2_Pupil_Resources.pdf": "aa842902dacba8c4328b1223a675747d32cf25a3d015fe6c607fd448a775d437",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L2_Knowledge_Organiser.pdf": "0c39e0a4eed91e7bec5a4e773cd71b86bd56fb973531d313be956131334ab05e",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SCI_BUILD_A2_W07_L2_Editable_Pack.docx": "3009ec91b3889e335f86a705594bb5f1e0806dfffd85d5da4dc14821fcd411eb",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W01/GROW_SCI_A2_W01_P1.html": "12df9a05167c700c6180d996521416d6381f97d2a617093baf3a26476d4baaf7",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W01/GROW_SCI_A2_W01_P2.html": "0391e3bd3d682d74f87d9e0e479f0cbc0e154efe99c1124275f11e656ebdf8da",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W02/GROW_SCI_A2_W02_P1.html": "f4af3ad9f986041a03d2d41e4becd0055ad2ae5a2a437d4ca9a0bb8a51026344",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W02/GROW_SCI_A2_W02_P2.html": "dd8689397798cc901ef059f976acca8c3c53499357ad2a4516ba1986213cbad5",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W01/SCI_LAUNCH_A2_W01_L1.html": "f1c9a9adec4c2f1bb67f29ec70325cc5641bd3b5a2952020cd220c2344b1187e",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W01/SCI_LAUNCH_A2_W01_L2.html": "f52833c1d32f33c5a5fe1a8af32756b920fde694d3aab4fa5f9476c15d610f98",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W01/SCI_LAUNCH_A2_W01_L3.html": "6bc6e57b7f44a4a9496485e05c9fac1d0f8dc664354b2459813f6b6a283fe29b",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W02/SCI_LAUNCH_A2_W02_L2.html": "0d0705b7b40f7d1fdf41f0448eb6528e7240fd52476d1b8b534483ae2934ab46",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W02/SCI_LAUNCH_A2_W02_L3.html": "8c5d191c88141a34399ea96203ef6ae962c4de28d4199875c2f105b48d247d20",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W03/SCI_LAUNCH_A2_W03_L2.html": "88afae155af6fb0237b9fe0bb686e47a1aad924ceb3e14584e4913e056486128",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W03/SCI_LAUNCH_A2_W03_L3.html": "c9b1ac3792b67a68c6b5b38744b5781364dc7d5a6791b1e039da8598266ec630",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SCI_LAUNCH_A2_W04_L2.html": "05d10036d3e9d6db4470d75a5d5836c97c43888e1e2f735a0bfb8eea4c287316",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SCI_LAUNCH_A2_W04_L2_Classroom.html": "729f61c5776458ae378a931f3d364e1fc40cb53276512bf52ef071816800f69a",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W01/HUM_BUILD_A2_W01.html": "5d7be4d7f47b6341e38b3958b98e6dbf9ca4fa45fe7f422292812c2d85c96162",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W01/HUM_GROW_A2_W01.html": "36aa7175c93b02c174e4e232c4d3ee918f6a01eac787b95ca43164d566898542",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W01/HUM_LAUNCH_A2_W01.html": "ab65873ef8cf990be1d3ce81e239d6bbb228782259375a9c0071e2eb57d83862",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W02/HUM_BUILD_A2_W02.html": "1cd1c797101e0f1fb482a64779bc13e2713f3e2a891235d4ee515ea47be0f72a",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W02/HUM_BUILD_A2_W02_Editable_Pack.docx": "25275fbabaee49be06c5ce561df476afd5da33ebdea6a58deb2f0d4b1e081f26",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W02/HUM_BUILD_A2_W02_Knowledge_Organiser.pdf": "1a588d1687c83c2b90bf3540602c15d5ec815056c6f845275e122956e60e37c1",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W02/HUM_BUILD_A2_W02_Pupil_Resources.pdf": "ac1d0913ee0a0420c119579c1e52127dbead1e00f69b6d5a1841fd59a13c5fc7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W02/HUM_BUILD_A2_W02_Slides.pptx": "c44367790ec4f45e599ba4018b993b42fd075ef1b94fdfbff6ea4d467fbdc684",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W02/HUM_BUILD_A2_W02_Staff_Answers.pdf": "994f4ca889b023b93443f91b6489534af97a1df42af2b6ec68fe4b8ff603bfa5",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W02/HUM_BUILD_A2_W02_Teacher_and_Cover_Plan.pdf": "c1e21da7379f652d1540444a504a7c21ddea57b9a1fe987caff710e0fa5ca254",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W02/HUM_BUILD_A2_W02_Tier_Pack_Standard.pdf": "f4ab6f1f9332b7b23a6c0a51fd9bf18aaed1ae71efe98185322154c7352e6105",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W02/HUM_BUILD_A2_W02_Tier_Pack_Stretch.pdf": "be2f29ce6bc471461f7ded62e43ab49a9f6e53f059ddfa0a1d6afe8f0b782eb0",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W02/HUM_BUILD_A2_W02_Tier_Pack_Supported.pdf": "5442f7549e0bc347c0b554d5d69f5ad3513f68816153061d1c3217a47faf0371",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W03/HUM_BUILD_A2_W03.html": "6ce56597cc51b970b4dbc771d35ab0affa8b30b15f2a2a1de2a03395d17007b4",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W03/HUM_BUILD_A2_W03_Classroom.html": "32839fc4896439c5e0bb0a093a2d405ef13f2734b3512c5ba1d0bac8e3ee6536",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W03/HUM_BUILD_A2_W03_Editable_Pack.docx": "417e5bb5c93a98cba9b43656707a721515b1157593ab5cf728164d17c682fb49",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W03/HUM_BUILD_A2_W03_Knowledge_Organiser.pdf": "2757623c185e0cbb467542238acd8424bb7b96a65f5e7e1694fc140a36785bac",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W03/HUM_BUILD_A2_W03_Pupil_Resources.pdf": "007ba940ed1d2690b2b47ec1fc73b8240cf5493336d41a46b2dc56574ba0644a",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W03/HUM_BUILD_A2_W03_Slides.pptx": "b88d0f0a6dfadfb4143ebdaf1e2aca6fe05d1edce78ab8e8bd3cfaed5cf3b767",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W03/HUM_BUILD_A2_W03_Staff_Answers.pdf": "d02089563d2a13778378c0b03110d3af47b3fe3918c84bfb9ec3f1c6d0b03fbc",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W03/HUM_BUILD_A2_W03_Teacher_and_Cover_Plan.pdf": "a2f86cab5262d7f60f1604e2834271a81c44e3573fb93c4c0aca06393dcb05e7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W03/HUM_BUILD_A2_W03_Tier_Pack_Standard.pdf": "ab1bab710e6d1f31d99ca4e794c86a31c1aff7ad38de3410f76481ecd97595b5",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W03/HUM_BUILD_A2_W03_Tier_Pack_Stretch.pdf": "a2272c9d7f59235f09eaf6340e5874f2c9035c0821ba7ed1dc68fce10156eb46",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W03/HUM_BUILD_A2_W03_Tier_Pack_Supported.pdf": "574943d5ca7f92bc86c66a7d2f39b28d0323b6b7c213ef68b3bfc3efac95104d",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W04/HUM_BUILD_A2_W04.html": "bfebe9eb134e8a40f670756cbf89bda76d29fd2621072025f0391b6e03002332",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W04/HUM_BUILD_A2_W04_Classroom.html": "dfd474c08c2a721d34ee1b1198ccf04a0bf09e662974f00bdd9d1de5aacd4aad",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W04/HUM_BUILD_A2_W04_Editable_Pack.docx": "fbeedf1282226bb4cc7ede7a23ab45fe3a4e769f9dfce23a314adeb1834c8194",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W04/HUM_BUILD_A2_W04_Knowledge_Organiser.pdf": "af6ae45290ff01bd3e2fb9817759c67a9d66866eb3de5adf5f6a5b42c6d060d7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W04/HUM_BUILD_A2_W04_Pupil_Resources.pdf": "91ea967ee7e1fd20a486c32ab7cacc93f29d3b273bec5dd98fa2fc0d5f00df5b",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W04/HUM_BUILD_A2_W04_Slides.pptx": "128d6ce4b3032f5adc46992746e99be79d0b3895c98a88b3b65ebf60ec5899e6",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W04/HUM_BUILD_A2_W04_Staff_Answers.pdf": "81bd7f636811d3a26ad4059c543b76a738d23b781b9607ea7e54769f35a232c5",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W04/HUM_BUILD_A2_W04_Teacher_and_Cover_Plan.pdf": "3803ef562160904595e8347e51607b8b39ea01103b4b4d132a117203db8ef189",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W04/HUM_BUILD_A2_W04_Tier_Pack_Standard.pdf": "cba3873a1319e80adeb59c0994cf6e5380976ca8dae94d796429a9b01f388137",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W04/HUM_BUILD_A2_W04_Tier_Pack_Stretch.pdf": "60da169e79b56f869f1d1ed8f9d52f563995ab65610a6adc408eba40621321c8",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W04/HUM_BUILD_A2_W04_Tier_Pack_Supported.pdf": "dba7a7742007230772305b2875c0518f0cdb8912b157cfdf7de025788cd2b706",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W05/HUM_BUILD_A2_W05.html": "2eec29c946664dbb282e76ec551b24e032dfd055d13d1d7932812fa0b76d51cc",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W05/HUM_BUILD_A2_W05_Classroom.html": "f3d7a75de2f8934355bed5c10ff2cad9f5cb302dd8e55c2423861c3a2128dfff",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W05/HUM_BUILD_A2_W05_Editable_Pack.docx": "6e22489c0ddaac69cc6d55b1b44d78d7f92beee35b15721834c5c587053fbb0b",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W05/HUM_BUILD_A2_W05_Knowledge_Organiser.pdf": "e28d87b0980a214bfb1dbceae79a1eb8a20a9e85033ffb9ffd1e6f932400c035",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W05/HUM_BUILD_A2_W05_Pupil_Resources.pdf": "b54f6c964be74ad6c9120369b79be6e5c1da7d9429e8fb6764d6527c20f0b17b",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W05/HUM_BUILD_A2_W05_Slides.pptx": "b1afb7c993d93e5175af0fb7177c5e105e17412b1641881404fca377caefce46",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W05/HUM_BUILD_A2_W05_Staff_Answers.pdf": "307f7576797f7c96707792844e633f8601b57f7af50a36d593bcbf07d096c4f4",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W05/HUM_BUILD_A2_W05_Teacher_and_Cover_Plan.pdf": "af5d4495bca5bc9ee18dc2e92b78ee1a53443673e75fb5a446a5b9c4377c7bd3",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W05/HUM_BUILD_A2_W05_Tier_Pack_Standard.pdf": "ffebabe65cfd7e5ad23f3e5dc25f5181793411734675bc754ae61a6a55a41b32",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W05/HUM_BUILD_A2_W05_Tier_Pack_Stretch.pdf": "b2b4abe5a9a8e84df0aab1b25ae05029891a04b429164c8212ff934f45d9a5ad",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W05/HUM_BUILD_A2_W05_Tier_Pack_Supported.pdf": "e50d6f1d0ca116293df770c5e33691d188c7303fbd301c18aa435a4bba4c4241",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W06/HUM_BUILD_A2_W06.html": "9af5bb7287730c16b69e7eb16eabf7189cc2c03e4ee9c2d86bee29a23a17334d",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W06/HUM_BUILD_A2_W06_Editable_Pack.docx": "7fedf1c408ae36bb55b1c384f1c72486465a39a060857ca01ad6ec2d4f6aa100",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W06/HUM_BUILD_A2_W06_Knowledge_Organiser.pdf": "c534072e46e0797550ebe8577cc4033cd195ce2e767754e870025edb38a01399",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W06/HUM_BUILD_A2_W06_Pupil_Resources.pdf": "7d6f6340a982ec4561eda7b96c6c8e3a16e661b27d941d2f5cc51ca0fca5cda5",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W06/HUM_BUILD_A2_W06_Slides.pptx": "54d33d2ed1c55d93a0611be9fa8f4a901825309de42645e22ad7ca0f43eadf5e",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W06/HUM_BUILD_A2_W06_Staff_Answers.pdf": "988bc157512dcfba38f9b0982ea8114658cc46409d57fd98a91048970ce3686a",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W06/HUM_BUILD_A2_W06_Teacher_and_Cover_Plan.pdf": "b0b5460da5ad1a5ad131ff71ad302448e33ed0be2efb8643d0645be225b7f3d1",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W06/HUM_BUILD_A2_W06_Tier_Pack_Standard.pdf": "c22571df7bac2acfb94b0ca49b35f02b86fa1a140774d465f2373ca190a659cf",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W06/HUM_BUILD_A2_W06_Tier_Pack_Stretch.pdf": "2a7502d6e786a3d7c7701abc5431316e17aa823374aa076145f02895255cfdfa",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W06/HUM_BUILD_A2_W06_Tier_Pack_Supported.pdf": "73f2844535c40d96c010c4e3538acd573f727364184c90861d06180ccd27e7ba",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W07/HUM_BUILD_A2_W07.html": "04c5c1e326ef7bc7fa5b6b5c91c99a6342d2e114e6f4c947718795c7765748b8",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W07/HUM_BUILD_A2_W07_Editable_Pack.docx": "c1259bd8285aa61af8be63ff341c0dba699d86d66e2500d4fad0dd9e0732dffe",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W07/HUM_BUILD_A2_W07_Knowledge_Organiser.pdf": "e474bfa2a8d4aa2d5943ebaed1f68d622af4eed6fab6f5adc20b72bed20d0e5a",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W07/HUM_BUILD_A2_W07_Pupil_Resources.pdf": "cf142284275cc0405673533fe81acf7674d64af91b9dd647e3f945503f716508",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W07/HUM_BUILD_A2_W07_Slides.pptx": "adbface8e4e6b08cf4e756ae0cfbc03e90e7ba90cab1c8a335ef0f32fad9f89e",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W07/HUM_BUILD_A2_W07_Staff_Answers.pdf": "7bbea8cae583eb34b386dd84b8e7ab3efdd71453f650f386403c828156a96b10",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W07/HUM_BUILD_A2_W07_Teacher_and_Cover_Plan.pdf": "990d04e24b32389d4850fb161b05389f2cd528a1d4fc83907d5531b80ebe9385",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W07/HUM_BUILD_A2_W07_Tier_Pack_Standard.pdf": "b0c206fc688aff6406a4505130901c256bd13ebaea390a12af585ddb2d8dd5da",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W07/HUM_BUILD_A2_W07_Tier_Pack_Stretch.pdf": "fb8cb7caa6201e5f724b1747255904260d33a425225a41737ccc3faa8de5389b",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W07/HUM_BUILD_A2_W07_Tier_Pack_Supported.pdf": "22e1e02ac6132927a4de30fd45096c356e4e626ccc6cf5f709f2981a7d7fcff1",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W02/HUM_GROW_A2_W02.html": "bf29a703920df88f743bc7d0878dd3a55a26c114845d2632189343a69834364e",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W02/HUM_GROW_A2_W02_Editable_Pack.docx": "9c8616028d396dd381dd40cb5f2ed5caa31d5cdff60cb5ac571ca54d840ac2a8",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W02/HUM_GROW_A2_W02_Knowledge_Organiser.pdf": "e11d894fb0710de8200f397c1e3bba139438e0b4142380d89010390efad8ef78",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W02/HUM_GROW_A2_W02_Pupil_Resources.pdf": "04e65335ee2aff5b053a2e5a5c53baa392e8e214b6e23ef5448103d6ad60854b",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W02/HUM_GROW_A2_W02_Slides.pptx": "10b1dee0ad7765961bc9bd9659343dbbcd4f739472ae9e5dd36368bd54a8a821",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W02/HUM_GROW_A2_W02_Staff_Answers.pdf": "5d17f62d1bb6287fd0045bfd342ffa89f209fb640af476f2b5d8ec028599b2c0",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W02/HUM_GROW_A2_W02_Teacher_and_Cover_Plan.pdf": "a49a255260cc3a1d13a5d6ad395486e3e63d03a77fdc1a80a5a5787217b0df0f",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W02/HUM_GROW_A2_W02_Tier_Pack_Standard.pdf": "0854a64b2a71d9053b1d1276d0fdbb2d135f3502326731a3c1ffe5ca0dc5e53a",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W02/HUM_GROW_A2_W02_Tier_Pack_Stretch.pdf": "8f971905d3fe51819b18001107b5768f5a31d459986c7484a8a80de9fa60e2d8",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W02/HUM_GROW_A2_W02_Tier_Pack_Supported.pdf": "1a25730fce8c40d4644d600b2fc1f6b644ba86d04b60905649fc66b2266c9f0e",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W03/HUM_GROW_A2_W03.html": "52dc7b490e7e64d2cfe9d44d82c36ae7ed7dba8db23f85036dd942e4226f3bb2",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W03/HUM_GROW_A2_W03_Classroom.html": "3de17c3ada5e759941a10df38e02d81ceea106d8838f5bb122880aafa763ebcd",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W03/HUM_GROW_A2_W03_Editable_Pack.docx": "a38abc17f142199a06150600624acc47c692d12be5a53399bcb82e23037f7cd3",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W03/HUM_GROW_A2_W03_Knowledge_Organiser.pdf": "4290aedee7861c580abd7cd7c8341360b4eda4cf721356f29f911d88735f4fb2",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W03/HUM_GROW_A2_W03_Pupil_Resources.pdf": "de040b572b0312015ff4e958eb55ee9b895c922536450cc749e7fe7c18e324dd",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W03/HUM_GROW_A2_W03_Slides.pptx": "aed0952e1dc2817c500e622b20c88be74a63dc198273ea0d4303f586004a6416",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W03/HUM_GROW_A2_W03_Staff_Answers.pdf": "805a8260643d2ce71733ad2379fc3c534021d1d1bb8d581d3385fe6858e20f6b",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W03/HUM_GROW_A2_W03_Teacher_and_Cover_Plan.pdf": "7134461a840ad3f204c5b17909a8435d62af0181f7f505f44438514b611e8792",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W03/HUM_GROW_A2_W03_Tier_Pack_Standard.pdf": "07f7d96fd1e626e82448302ad2c25d3f664c07534dec0180d336bfb02366ca51",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W03/HUM_GROW_A2_W03_Tier_Pack_Stretch.pdf": "4f67abe0bb98b7ce08104bb2583d6035be95dc6c6d34d2dbb61d7670f3f7b241",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W03/HUM_GROW_A2_W03_Tier_Pack_Supported.pdf": "dd941855a94279a977295fc076edef5e6c0c3d3e44745cff9da192bf8623b4bd",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W04/HUM_GROW_A2_W04.html": "818b8e42c68f89b0eb9911a776b92ebf85b46907852f2c8a9cb75e8508c0c009",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W04/HUM_GROW_A2_W04_Classroom.html": "b85a816d0029fa20aeedbcb95929731d7aee88254cfb735d2c4abbad75dcbdc8",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W04/HUM_GROW_A2_W04_Editable_Pack.docx": "1ad762e1b0fe73152a74fa4fb9097872fe934ce4619954b9f6c9df52fe96b490",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W04/HUM_GROW_A2_W04_Knowledge_Organiser.pdf": "9d4fac3e4f5c1dd1099168aa5f96c1742facbb20a68c3a257b979f69a3b1c5fa",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W04/HUM_GROW_A2_W04_Pupil_Resources.pdf": "0c066d3134ea93bbf40edb020d8b7cda76e7f5b3f546eebd5062865b15ebf510",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W04/HUM_GROW_A2_W04_Slides.pptx": "0648d91009b519a1afcbe4a2d774ce1274f7e071fb2333438949c8fbd37374d4",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W04/HUM_GROW_A2_W04_Staff_Answers.pdf": "51efeaa1bf7bc07b1b383bddf850f0b84a44231376dc3585a56a1b3812aed788",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W04/HUM_GROW_A2_W04_Teacher_and_Cover_Plan.pdf": "98dcbc099a3cf76b797157220bf3b604170c138094c0d746807dac3efffce78b",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W04/HUM_GROW_A2_W04_Tier_Pack_Standard.pdf": "bf1065fa9faaaeeede647f18aa5e78d60336f33c5419ba96f4e53ea656ff9686",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W04/HUM_GROW_A2_W04_Tier_Pack_Stretch.pdf": "79395dbf5f04aa4b8899c32df39497a7e14f0895c24c107d6531fe6be69931a5",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W04/HUM_GROW_A2_W04_Tier_Pack_Supported.pdf": "84467ec1a5db90ece90164bad3a40bc9f43c1ad2d2ff1680725e1b15895c219e",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W05/HUM_GROW_A2_W05.html": "6fff274d84a8241ac242a60dccfb1a6dc3459b68e10b1973cb8701d519395140",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W05/HUM_GROW_A2_W05_Classroom.html": "0d49a12a77cf3080efafb7a712214fb52a3fa8a78b256c40440604a01ab82e06",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W05/HUM_GROW_A2_W05_Editable_Pack.docx": "615b3bc588278fe048633b824fc6e2ecce796df4878becc21badd85d20be3132",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W05/HUM_GROW_A2_W05_Knowledge_Organiser.pdf": "5a504a94098248e635f38420ec580ea9f50d3c5c96aa8f54deff73972a006c08",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W05/HUM_GROW_A2_W05_Pupil_Resources.pdf": "adc33a9f1c0b52694fbf14773658de95e50389596a8ea5da2e5a628e7d582fff",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W05/HUM_GROW_A2_W05_Slides.pptx": "a1dbc75045d9a7ceee47b02ba6f1d9d2de84e20dfe95a4f705a30ab76a9d7085",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W05/HUM_GROW_A2_W05_Staff_Answers.pdf": "ebb63fe75522ba1cf9ab87ceeee5b5dc6be638b6083f8b4e2299b12b6d8c810c",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W05/HUM_GROW_A2_W05_Teacher_and_Cover_Plan.pdf": "e908162a4bcbabda3b5fe0311f286ae8f67e485b67d1372f5c103e90ff73d79a",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W05/HUM_GROW_A2_W05_Tier_Pack_Standard.pdf": "059d5fe27bf0e5b50a880a5e58988eef7df3b7b604db1c9b8cbab8096b93426d",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W05/HUM_GROW_A2_W05_Tier_Pack_Stretch.pdf": "45f8bf19bc42495ce9b5900e9a4424c28463bc1cd5692631c00fd0c1fe37d10d",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W05/HUM_GROW_A2_W05_Tier_Pack_Supported.pdf": "a968ed41d120ca7b8880ad1cba1eb3be040dd27d9458b7f3aacf597d2a7aaeef",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W06/HUM_GROW_A2_W06.html": "78b2da16bd0b09faf4b158c3d28119c47a777f1119f20acbebe50724f537720f",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W06/HUM_GROW_A2_W06_Editable_Pack.docx": "7d92c8545391b9515421a9ed387bed22f24b04f66ba220159099bbc185a5d945",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W06/HUM_GROW_A2_W06_Knowledge_Organiser.pdf": "1580dad06aa84b3d83fc10e3b9acac3c1d2a20a4f1aff42a2aca61468bdef426",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W06/HUM_GROW_A2_W06_Pupil_Resources.pdf": "7c791a345e990d53007aae6934a3adf2ae1ff1b721b7bba16ca8f4fbfc8ea5c0",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W06/HUM_GROW_A2_W06_Slides.pptx": "d8683f0c3fcce1bd0a6a9396a0871ed84cdb8fd4d078bd82c68c4b980b61a7b2",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W06/HUM_GROW_A2_W06_Staff_Answers.pdf": "0b6f22e5a6ab60b5513623f62c16ccc21fc8ea399f72a9ae6049e3210a8081aa",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W06/HUM_GROW_A2_W06_Teacher_and_Cover_Plan.pdf": "9b682036718789d26eefab3c502dd2488924bbbe044dc92cdfd79dd0c2164acd",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W06/HUM_GROW_A2_W06_Tier_Pack_Standard.pdf": "854b10b92ddddd6f43033244d014f5e114e59326693bd17488ed52feffccf6a3",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W06/HUM_GROW_A2_W06_Tier_Pack_Stretch.pdf": "160b3c5a0b60e4876bb8ddeb2fa0c13df4790de860c67f9e2e2930d528952adb",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W06/HUM_GROW_A2_W06_Tier_Pack_Supported.pdf": "2399e8ae9cd9573ec9273acd876d6d086cb59e13a90e1a04de8ee6f87b662823",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W07/HUM_GROW_A2_W07.html": "11fe6cdf0690ae37b54157fe3de6c044a90adea45d6d28500d2507cecabcac4a",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W07/HUM_GROW_A2_W07_Editable_Pack.docx": "413b2ef7d1f76ce64911ea49156d069adeff913136a137b5abba7850cc80fd2b",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W07/HUM_GROW_A2_W07_Knowledge_Organiser.pdf": "5fe435fed4b5c8b6070647f661589157b353192477b2aed18799bf17e0995bf9",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W07/HUM_GROW_A2_W07_Pupil_Resources.pdf": "27bed92589c1ae013cef16ddba3832a504b3bb4eed23c1afe0385bc99ffe332f",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W07/HUM_GROW_A2_W07_Slides.pptx": "47d5a53077eececb99994c478cdf28835daa4fd589744d5960639edb60538bab",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W07/HUM_GROW_A2_W07_Staff_Answers.pdf": "7b6620d6566d60c89aa9da3d37c79bbd4504b25083bf945c5e04d1fe236f2fdf",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W07/HUM_GROW_A2_W07_Teacher_and_Cover_Plan.pdf": "4ed7450d59a8d3577b63effffa1fef7330edce775d6f7cc0e00b097465655619",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W07/HUM_GROW_A2_W07_Tier_Pack_Standard.pdf": "f79955dfe35d660a6e23ea91744d59057f27f8cd6c1e3cc79d8436a5bf79f34f",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W07/HUM_GROW_A2_W07_Tier_Pack_Stretch.pdf": "253b98da642d3ce644ba2331922f1ae79d531afe602ca53666ea5dca79915ec9",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W07/HUM_GROW_A2_W07_Tier_Pack_Supported.pdf": "5860bdccee1045b0bd97b2607f6eb4e8eb8a14d250fff1302db3578ae303d8ee",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/HUM_LAUNCH_A2_W02.html": "e4e0ad8d28d468a33dd23cc99a4157a7b8f05be17668918e697fb23e681bf553",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/HUM_LAUNCH_A2_W02_Editable_Pack.docx": "fc85f9d4bc6f2c88904eecfe699175086fb4beeca53b65e2f9bb26b1855d9386",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/HUM_LAUNCH_A2_W02_Knowledge_Organiser.pdf": "a5b5812ccc5c5f8cc8eb7da3f676d60dd67180126be06e2bf8d07f09a472afb0",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/HUM_LAUNCH_A2_W02_Pupil_Resources.pdf": "7e64b26407a6c27e8fc85639b50e636d8ad4ff5b830341256f4fa23e65bb8ad2",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/HUM_LAUNCH_A2_W02_Slides.pptx": "63fe9f28c57104aa8ea64b1597ab133a23e12f081ec694fe0947ccfd54d2b90c",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/HUM_LAUNCH_A2_W02_Staff_Answers.pdf": "396ad321d3b5dcea3a4dd4e595536a3b9629afc423fd033f5029b467bb626b65",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/HUM_LAUNCH_A2_W02_Teacher_and_Cover_Plan.pdf": "c1133979a723100b1be59f41b9748bb539393090dd524d71ec8616dcb6967369",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/HUM_LAUNCH_A2_W02_Tier_Pack_Standard.pdf": "a3b1b3493d3b0e7c9ab8db91026ce80476c042c4cef1bdce10043f8c12b059c0",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/HUM_LAUNCH_A2_W02_Tier_Pack_Stretch.pdf": "ead459515eec27b7f739886db5db232899638c8649783ee55e3ebd28d7f4bcee",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/HUM_LAUNCH_A2_W02_Tier_Pack_Supported.pdf": "59380e958dccf13a601b4c5e454b36b3a7be4a0454d4c9ca0db742e20a314cc2",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W03/HUM_LAUNCH_A2_W03.html": "2304c49f16d6093d0fe7c6ac180b7e00b37487c834c8376b12d2180e32a43142",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W03/HUM_LAUNCH_A2_W03_Editable_Pack.docx": "fe5b41d283a1efcc1a1847275522271dd95479d3a3e2bce7ea44b756bd607879",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W03/HUM_LAUNCH_A2_W03_Knowledge_Organiser.pdf": "c602f08e228d8eff8eb313d3bb84858e0d524aae6788564f9f7343c1130a7670",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W03/HUM_LAUNCH_A2_W03_Pupil_Resources.pdf": "545ef471dcf04a8cede458c6188d809f8eb713965e2642ddccf1b4c6da329c91",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W03/HUM_LAUNCH_A2_W03_Slides.pptx": "3e27a98dcc95de12d74fc8073b77e0b3e02ac696fe2709b25d500340f9f534fe",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W03/HUM_LAUNCH_A2_W03_Staff_Answers.pdf": "7da978d532e67ad36b8c255a293fe62b12a13f2adb4cd1ae575dfd78c74a1eff",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W03/HUM_LAUNCH_A2_W03_Teacher_and_Cover_Plan.pdf": "a890515cc21b3fcf58b88b6579a0735e5c8a85cbc4c5263dc42b9ad31dbeeedc",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W03/HUM_LAUNCH_A2_W03_Tier_Pack_Standard.pdf": "7e1e70b49493183c877c53d5e72c27af9f451d02b795a5619718670ea4eb9ca5",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W03/HUM_LAUNCH_A2_W03_Tier_Pack_Stretch.pdf": "347d427004dec75ac8cc3ede0b5ed3c2183e88436b9057d288f9a99e3ced26f8",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W03/HUM_LAUNCH_A2_W03_Tier_Pack_Supported.pdf": "1c15fb3c294a9c65fa6761218e49f2d55cd39294631deee3e73a43e3418be0a5",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W04/HUM_LAUNCH_A2_W04.html": "be8f0d6ee1037fc5bfed23083108db2fe8ea872fea988e3041c5d5aa609f45fd",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W04/HUM_LAUNCH_A2_W04_Editable_Pack.docx": "f2b65d3605f8b0663073f6765dfa495667e4d663b96f83bf5b6979f0ddeb1a42",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W04/HUM_LAUNCH_A2_W04_Knowledge_Organiser.pdf": "82540f13491de2d1b4110bb4ac2ccab00aa689d71bfd7d9dccad600584ee69ac",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W04/HUM_LAUNCH_A2_W04_Pupil_Resources.pdf": "4b331a9afb0e2f7919629a82f5aa09e6bada40a0b538dd9f7c7debac72351113",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W04/HUM_LAUNCH_A2_W04_Slides.pptx": "7b05eb35250627f6e510ff8c54d1adbcc2b5a53b0c4825e6074eccab7b8e19b5",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W04/HUM_LAUNCH_A2_W04_Staff_Answers.pdf": "ff00a672eaf9a29dd3edea152d17affd7f406c82b54701d8107b26cf279c92a8",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W04/HUM_LAUNCH_A2_W04_Teacher_and_Cover_Plan.pdf": "d6923b203be0d3d665dd470e4995d3e09dc5578bc7b7102fc319d2833c17d0b7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W04/HUM_LAUNCH_A2_W04_Tier_Pack_Standard.pdf": "efbdabc4517d8d3a6f86cdcd9c04d9d77ac18b40c0db6ff13c6491a16c879793",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W04/HUM_LAUNCH_A2_W04_Tier_Pack_Stretch.pdf": "da13c399711ca7087ed55fe3a75309f46b43b4a7c01ddafa2a51c96625ddb0ab",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W04/HUM_LAUNCH_A2_W04_Tier_Pack_Supported.pdf": "eaa71eb43d0eab1e49210365782bfd99f76628f9d551e67a8581b6200207e485",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W05/HUM_LAUNCH_A2_W05.html": "a6969e64424783c609b38fdd2ff301ff29308d572a5146024d1cb14f47ead32f",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W05/HUM_LAUNCH_A2_W05_Classroom.html": "b32e3e1cfdd82a7e980b1da505b2b55c76be42a29db8bc36c1f34a65da26f16b",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W05/HUM_LAUNCH_A2_W05_Editable_Pack.docx": "4f684a856eea8433054e132f908ad9ea92ff0654f0820378087106d54b43ede3",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W05/HUM_LAUNCH_A2_W05_Knowledge_Organiser.pdf": "6c3cb861d54caedf96f43ef7703aec2776d427e48eb28b9a316a2547fe748dad",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W05/HUM_LAUNCH_A2_W05_Pupil_Resources.pdf": "bf37b4023df8060306c5b5516d2ae26aa36357f3fe3b8635f4df56b3331cf51f",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W05/HUM_LAUNCH_A2_W05_Slides.pptx": "a6acc289661d2e67edc827669bdbed3f452e45843a9b497944e4c558f27f053f",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W05/HUM_LAUNCH_A2_W05_Staff_Answers.pdf": "c85b94a967f64a52f7802d6100ee42b749dbd935da6b2a34f009684b2b945751",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W05/HUM_LAUNCH_A2_W05_Teacher_and_Cover_Plan.pdf": "8de8c472ea091db8f54136650a218fb5c4af72d0aab272e08b3a8689a1a265ef",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W05/HUM_LAUNCH_A2_W05_Tier_Pack_Standard.pdf": "212c01dcf75b893493dcb3638592217f2a1a142e00c9e40489f6b72dc2cd8479",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W05/HUM_LAUNCH_A2_W05_Tier_Pack_Stretch.pdf": "a9941eed1d6c3f22de8ea5a35e850ef50819b21792fe00a1af490d77cb9d007c",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W05/HUM_LAUNCH_A2_W05_Tier_Pack_Supported.pdf": "ab4d98ce72910afdb09a6ed035e5f962c96fb725661ac62a44094182fcf43071",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W06/HUM_LAUNCH_A2_W06.html": "8a81473c018d3197908cb29c8f555b2f058ff262e791e57daae1b9eb08605b1c",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W06/HUM_LAUNCH_A2_W06_Classroom.html": "5293a620259013287ea9e999ae01c511984da11bf61a6f836a4ef12dc41995f6",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W06/HUM_LAUNCH_A2_W06_Editable_Pack.docx": "29e24eb8d0ed5962fb5c1ba9bca04de501d83dafa47f48ee773534ced2242700",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W06/HUM_LAUNCH_A2_W06_Knowledge_Organiser.pdf": "bb21d222f5c853ee950ee3d1d0a0e9aba651ebcdc3dd01eb8a36018268f1a4cd",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W06/HUM_LAUNCH_A2_W06_Pupil_Resources.pdf": "c2db57709f5f9b478650aea00b50e394f2e93de5831098c9fe7f550a796d763a",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W06/HUM_LAUNCH_A2_W06_Slides.pptx": "f90534532f30797d47f9b6f4764b8f9676962850c959807b89a8aacc13ba7a9c",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W06/HUM_LAUNCH_A2_W06_Staff_Answers.pdf": "307e2ca388f129461607332e69a2db00d5e66651b2eacec2567d8907a7009d06",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W06/HUM_LAUNCH_A2_W06_Teacher_and_Cover_Plan.pdf": "e2c2405c94ae01f893f2a42517f8ef964d32b96ce785f1012063d85bb2e10cf7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W06/HUM_LAUNCH_A2_W06_Tier_Pack_Standard.pdf": "9eed60f28e9434cfa7c2152771277ebffba79ed203c34843a41957e686b087cd",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W06/HUM_LAUNCH_A2_W06_Tier_Pack_Stretch.pdf": "7ab2c4cbbf2f1958f5a07288e0657a230b225a9ddebacf0dea9a475a4a0c8ee5",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W06/HUM_LAUNCH_A2_W06_Tier_Pack_Supported.pdf": "53b4c0dc600a2c4ddb15830d44b2b47a049dc891f3b67b72c3a15e14569f0b29",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W07/HUM_LAUNCH_A2_W07.html": "616e0790a18d869b88b6e56336db19f9027a19201a597facef44aa8d08b0e9ad",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W07/HUM_LAUNCH_A2_W07_Editable_Pack.docx": "ef57e0f91cfac31474f0ed7433e8c1161da466efe1a53ecece37c490eeac7edb",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W07/HUM_LAUNCH_A2_W07_Knowledge_Organiser.pdf": "abebeed33b5a9fb963f1e90512801963aef892ced75d2e87b317e894b747ce14",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W07/HUM_LAUNCH_A2_W07_Pupil_Resources.pdf": "9a0934bc29b0ba2838b4fda3f0d8fbc73563dcf5ac3622bff5eecfc22a31c350",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W07/HUM_LAUNCH_A2_W07_Slides.pptx": "220ebfc6dc5507fb8da51899202a55cbad257455b7eed5cc17e6968e7e57694c",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W07/HUM_LAUNCH_A2_W07_Staff_Answers.pdf": "8e924b83c1a69f733d04c30b8f37aa74c1b62b1542c771ba44c98a5787972310",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W07/HUM_LAUNCH_A2_W07_Teacher_and_Cover_Plan.pdf": "21eb8fd2023851896b613933dd97fbe1fbca8a10a9826944ba605b5454cf9d2a",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W07/HUM_LAUNCH_A2_W07_Tier_Pack_Standard.pdf": "af898e408e963ae9c740c75bd280c676c7a304615eca43b8886cbeff21332ad5",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W07/HUM_LAUNCH_A2_W07_Tier_Pack_Stretch.pdf": "c0fa18971ddd5ca36c21365579f2ab6d44852be54deda0c3184a28fc80b12e6c",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W07/HUM_LAUNCH_A2_W07_Tier_Pack_Supported.pdf": "8afa4ed13f94c6588c5f681284274c3ef1fc28f279a1d2583728d461b0d826e7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W01/BUILD_RE_A1_W01.html": "5f7f25ba73f66577890f76a071a169b7b7cdab4327a57b5892960779518dfc97",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W02/BUILD_RE_A1_W02.html": "29c262469c9946457da823fc36086c55f3852c552d13baf71b2dcce89cfe531e",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W03/BUILD_RE_A1_W03.html": "1de1e3603ae17c28003bc0185251f577431541c41b2b0fb1c5f4943c613d403f",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W04/BUILD_RE_A1_W04.html": "9753cffe6bcd8e5a5249eb1c3fc44b363475c9a08059c8f3581a2652380520cb",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W05/BUILD_RE_A1_W05.html": "341f9033cbd896d4620ea5d7f2e806e50bc1cb790b380fe6a00372a8490107a6",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W06/BUILD_RE_A1_W06.html": "6fe32cf4f4202e3645b7e928c0577f0226bdfe6c0784b06d8f910d1b518d1441",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_1/W07/BUILD_RE_A1_W07.html": "b85915da598d2d1f7668eae553061ee62fef8e76398802a0a014dd59b737a6cb",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W01/GROW_RE_A1_W01.html": "1cddb40e7e8528db2c6b9645fefa68ee2fcc79767e3d6e73ee9d38396bc87d27",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W02/GROW_RE_A1_W02.html": "9ac743c9d3316e5fc3c33ee45335b9b6e2c6b6555a1be93ffd5b1f8ef73b2a43",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W03/GROW_RE_A1_W03.html": "c56d0dbf160d3859e1bdfa178a24b0ef2cc96e7b216b1804d8d9b9e1ab0ca7dd",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W04/GROW_RE_A1_W04.html": "812c4aecb915d489861718479269fa846344b1b6bb82350ad62b0eca847b69e1",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W05/GROW_RE_A1_W05.html": "58603c97701e60a32dccab368b773ac8a08a737807236ce0438b9de4423f4d12",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W06/GROW_RE_A1_W06.html": "54eb0878c2236f4a0bb1b06cf824558305e99fcc84b5851138fe52f7be68dc5a",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_1/W07/GROW_RE_A1_W07.html": "93a9dfb5d36f5309ad2f7aff80cdc1ab72e2bb272f1cf20292ab92aaf5c1d138",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W01/LAUNCH_RE_A1_W01.html": "0278cacd812c067b51410f657ce8e741337b79451b5895992be3ffc165776555",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W02/LAUNCH_RE_A1_W02.html": "a17f4080cdf1b76c211a175b6dc6217290fa65edba693347bc7c4f20b795215f",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W03/LAUNCH_RE_A1_W03.html": "c6aca37979b8b0116bedb3f91e74c4de35a4f1ed5671c1934429337253a4119c",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W04/LAUNCH_RE_A1_W04.html": "df5117c1b918738d4f4b4b328f9d2948d5728b531addd7171b01fc42e08cc173",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W05/LAUNCH_RE_A1_W05.html": "d3cf7d61fe51d67d6e33dcc737b60eab06b9e554ee213731600fe4803dfdf2a9",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W06/LAUNCH_RE_A1_W06.html": "74d881dcb376f6cded58d9860fb9953661b0fef4e4ac1429b2b991ab0a43dfe1",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_1/W07/LAUNCH_RE_A1_W07.html": "d4fadc3e18da3b7d009c682dbe9e9180959fb2c7b608f2111234b57dd4227fde",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W01/HUM_GROW_A1_W01.html": "c02ec265c2f72caf998b1cf4f23aea3f72260d595892ad626dd2dcfa3196abb0",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W02/HUM_GROW_A1_W02.html": "534665e727fd8c3fa6a2c490027c0e2c78ace6531fb2c9d2608a6698db4b71ef",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W03/HUM_GROW_A1_W03.html": "42d1df62c229d99877995fee702d110b9e453969fa77edc1b7a15863ae36043b",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W04/HUM_GROW_A1_W04.html": "18698fbc636e7e8b3091d7d76ac173542b3ea32a669c5fcd773eefb516e9491b",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W05/HUM_GROW_A1_W05.html": "18541c6e51f939c6a9592a376bdee9151b19d8cbad1f7674533bd67dac74922e",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W06/HUM_GROW_A1_W06.html": "cdc5380e56bb1b355e213be2f727b9e9f2a4dca668fdfe0f8e12b07cf8ab8027",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/GROW/Autumn_1/W07/HUM_GROW_A1_W07.html": "b3f6913f9d1c12831b96bbabab9ee35c60030bcb3f22a6b83ebc6c955c493db2",
        "Humanities/Teaching_Packs/HUM_Autumn_1_LAUNCH_Reviewed/LAUNCH/Autumn_1/W01/HUM_LAUNCH_A1_W01.html": "ebe839eeef988693530a6c2a97a465e984810a60513ed64c734658ac1962568c",
        "Humanities/Teaching_Packs/HUM_Autumn_1_LAUNCH_Reviewed/LAUNCH/Autumn_1/W02/HUM_LAUNCH_A1_W02.html": "74daeb29d127a7f6933eb242a1e217e4300b6a9e0f2b09a123e75a5ba1a2e630",
        "Humanities/Teaching_Packs/HUM_Autumn_1_LAUNCH_Reviewed/LAUNCH/Autumn_1/W03/HUM_LAUNCH_A1_W03.html": "eadfd7eb09985f12c2d8eb2ace0e7cb5259968a1d287f9f352039740c7e349dd",
        "Humanities/Teaching_Packs/HUM_Autumn_1_LAUNCH_Reviewed/LAUNCH/Autumn_1/W04/HUM_LAUNCH_A1_W04.html": "6a7e196a8dc3f37be866596ffad15e08287423314572e1c0a5fa621e4f9f0df5",
        "Humanities/Teaching_Packs/HUM_Autumn_1_LAUNCH_Reviewed/LAUNCH/Autumn_1/W05/HUM_LAUNCH_A1_W05.html": "2bbb156cd9630ba2c709f60f8053341b9b735a870da6564c8516ef51224b9970",
        "Humanities/Teaching_Packs/HUM_Autumn_1_LAUNCH_Reviewed/LAUNCH/Autumn_1/W06/HUM_LAUNCH_A1_W06.html": "8804647753f4946add1b7b18c98319bf6a445afc19b9431895a8051eb6621805",
        "Humanities/Teaching_Packs/HUM_Autumn_1_LAUNCH_Reviewed/LAUNCH/Autumn_1/W07/HUM_LAUNCH_A1_W07.html": "a4771b7f17c438373b2f25c8cbd4d7ab2f090a229c11bfea7a6fb668accbc953",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W01/HUM_BUILD_A1_W01.html": "e06bb31b558b346475a31551a535a8227dff46e3e798293af7e6a2c71d6ea810",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W02/HUM_BUILD_A1_W02.html": "22578cf6520b0fe4c8feb4c5db169b662e4e1d580cbf583cb8d68aecd2050a51",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W03/HUM_BUILD_A1_W03.html": "dc8e4fad521ec2828d022bb2e738256328c258812ef05f7e6be2fff98a7c30f6",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W04/HUM_BUILD_A1_W04.html": "568a0c07c0c5dd7723ce8a651466ea07043a3122e5b4733b02424c9c7fccdb6b",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W05/HUM_BUILD_A1_W05.html": "fbbd0333e1a8225eec171d9b78850216a57c0e0570f89192094c535bddf8a598",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W06/HUM_BUILD_A1_W06.html": "cf537028325498c08e3e547f8c369362183a462a51fad91b00a2f74244321747",
        "Humanities/Teaching_Packs/HUM_Autumn_1_BUILD_GROW_Fallback/BUILD/Autumn_1/W07/HUM_BUILD_A1_W07.html": "bf8f2dce691ef6b0c73f1b289bc54dacc75a8f0f4220d5d5ae460064ef2dfbbe",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W01/BUILD_RE_A2_W01.html": "38d5d6e6edd2c7b5a9847e5d0a11af822467ca2d5816119b816f8133303e3ab1",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W02/BUILD_RE_A2_W02.html": "0f1ef1639bd4b76004917a89aea8e02da76eb52d4ebb4ab3f6238b070e42395a",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W02/BUILD_RE_A2_W02_Slides.pptx": "f43ece1d91dd5380aaa9d33b22462ee39a13998267720bfdd5fa343e4676415b",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W02/BUILD_RE_A2_W02_Staff_Answers.pdf": "ef0b5a4feb3d5f81019dba330340575b949c42cf89cf7e600905a41ad041d31d",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W02/BUILD_RE_A2_W02_Teacher_and_Cover_Plan.pdf": "95e0ffc185a94fe9b4cf8e681af4bd3c32548e6d77d8f2493bfda0411814fe72",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W02/BUILD_RE_A2_W02_Tier_Pack_Standard.pdf": "206328fac1148d2098e4d92ee8d4e4b26987e915abb8ba03bc2b4851c9078e34",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W02/BUILD_RE_A2_W02_Tier_Pack_Stretch.pdf": "b00389368988e33fa5c88fa1884e1b1761a4d57079395ecbadffcec4b96b6d68",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W02/BUILD_RE_A2_W02_Tier_Pack_Supported.pdf": "0fdf35ea66b1a0bd9ef4ec495dac97ee270faab82f08adb3e988980895c2d60f",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W03/BUILD_RE_A2_W03.html": "73e2521a248ab0bb48909727bf1f460bfd7a9369c5c77ecadf5c3f3051c380b0",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W03/BUILD_RE_A2_W03_Classroom.html": "88efac405f2ffdfafb18af0963e5d6025487078f584baec3899ed326083e62a6",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W03/BUILD_RE_A2_W03_Slides.pptx": "7e4bd489a21a6ee5b9249f30df0dc3866543cbc899014d9bb8687725d0af1863",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W03/BUILD_RE_A2_W03_Staff_Answers.pdf": "bcbd92a5b3287a54685218da9eeaced69ba7536925f5d405b7d3a8aabf5382cf",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W03/BUILD_RE_A2_W03_Teacher_and_Cover_Plan.pdf": "18955038156c8357734c2d8ab98a54ce0f9c8b08bd1ab706d3531bd539e0aba9",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W03/BUILD_RE_A2_W03_Tier_Pack_Standard.pdf": "b852ad9009ebb7dad92261ca5a97e8e63583ba82377e64ce17fa31013869af77",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W03/BUILD_RE_A2_W03_Tier_Pack_Stretch.pdf": "dd903f29ce3af4b31cd4331ff01697704a65d97a209d141283823411d03c3e1f",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W03/BUILD_RE_A2_W03_Tier_Pack_Supported.pdf": "c07b407bccf9272182e9de68ec255b191bcca974c118ada47e5da67529c917d2",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W04/BUILD_RE_A2_W04.html": "f8d40490508ee073db2b40a937bc7bac0fa4236095818733b9ce81675cb1d825",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W04/BUILD_RE_A2_W04_Classroom.html": "50ebdd316a66a3e3cdbb8be8a8c9e7c18733d2bc01357b05abd1deaa77d01861",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W04/BUILD_RE_A2_W04_Slides.pptx": "a26eeb76ef3a2c56462b525b4191e64dc719772e8ce34e8e4b7ce8b668cd0466",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W04/BUILD_RE_A2_W04_Staff_Answers.pdf": "e0f062c148c43ec8bf94dab23dcfdfaad44dfb0a213532577840d18be310d374",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W04/BUILD_RE_A2_W04_Teacher_and_Cover_Plan.pdf": "4d859ff6c077816e59b13ceb44ee81b88e831b689dd4c98ba010ba6b461b350c",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W04/BUILD_RE_A2_W04_Tier_Pack_Standard.pdf": "7a4eb92fa639c6f923e00b59ed57f9012d7fa91c3c05fbc81ec4811ac7a39eee",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W04/BUILD_RE_A2_W04_Tier_Pack_Stretch.pdf": "6a45a2d81f8263855c450dfc60448925d2f3a70204d14b29064c7ab141d46e7b",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W04/BUILD_RE_A2_W04_Tier_Pack_Supported.pdf": "138606d658ff10507868aa31438023ba2aff0f474b2d10c15935d4c80a9169b8",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W05/BUILD_RE_A2_W05.html": "028e6f63aec1c4b26dca37c7b98d8cbc3a9c91896f76de809d174fdccc6258a3",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W05/BUILD_RE_A2_W05_Classroom.html": "6787c4de2863baa3ab5b7c8d46cef88ca437b3bdb32a81e87f19ce24eb569b0a",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W05/BUILD_RE_A2_W05_Slides.pptx": "3aa5983ff9fc80054c43cb582cc115a3adc694aafc79b5aeceba89b20e38003b",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W05/BUILD_RE_A2_W05_Staff_Answers.pdf": "f43aae9c350b295ca4334d447f9a01613e8eee57bff88433cf64e16487eb906d",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W05/BUILD_RE_A2_W05_Teacher_and_Cover_Plan.pdf": "0a5d541945a0c2fddf7fb1cb142cdd824dca1fa92a050ae9b6f4126f95ac10f7",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W05/BUILD_RE_A2_W05_Tier_Pack_Standard.pdf": "a8dbbe58a92039031ba4a940646e01da953a7194107b19a1928bc328bb7205ab",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W05/BUILD_RE_A2_W05_Tier_Pack_Stretch.pdf": "1ab1436d012ae559f74e581e1da01f75f82bdbedd3cbb8a50d896ed210a255f0",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W05/BUILD_RE_A2_W05_Tier_Pack_Supported.pdf": "ee26bcfa8fce5e8727c3fa1ebb674b1fb736e08b5849a81514074496fa3fe597",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W06/BUILD_RE_A2_W06.html": "c280fe55ad268b09a9d23c0ec9a5ff3c0c12557d092c98f44afde7213c60d39d",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W06/BUILD_RE_A2_W06_Slides.pptx": "b2c88d217a75c399ab3b126694705348045cb1f9a7b856324e5b01a6e8366485",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W06/BUILD_RE_A2_W06_Staff_Answers.pdf": "1daf5ffbc56b1641e7cd08f86bcc74f4358bb0b61170a4c3a364f7a0d4feb1be",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W06/BUILD_RE_A2_W06_Teacher_and_Cover_Plan.pdf": "07984b4f744ae8e778e01007625cddfe0141d076e80056f351428ddcfe5579c4",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W06/BUILD_RE_A2_W06_Tier_Pack_Standard.pdf": "9c998ed3f70e330b45efd53bd1b31d624ae995996c3af9fa2042af7f15f44cc2",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W06/BUILD_RE_A2_W06_Tier_Pack_Stretch.pdf": "b71e1d436ce96137a50ce0c8167eb0d823dc1d3f12c0cbbfde0949c7b26ea863",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W06/BUILD_RE_A2_W06_Tier_Pack_Supported.pdf": "4d1106d2ebedec624fb0a25b966c310dfe3350febe0a8b25cc330c5c44e1454b",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W07/BUILD_RE_A2_W07.html": "c1e42fe2b9c943f55f4996a6993134a9b691defc0f2d4bcf1c3c702ac959ffe8",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W07/BUILD_RE_A2_W07_Slides.pptx": "c2af1114362f4d4bcf4877a97fa6c42d67c3f024a468a0631c56aa6e5774f738",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W07/BUILD_RE_A2_W07_Staff_Answers.pdf": "cc20e02272dbf71761785a3fc89c4e7f3a937304b488f05e808a85b5514c3693",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W07/BUILD_RE_A2_W07_Teacher_and_Cover_Plan.pdf": "478b9f2e71573510c71ab2d7529172bf6dbb30ea79f5829148853425d74d47ae",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W07/BUILD_RE_A2_W07_Tier_Pack_Standard.pdf": "9d59071a93168645e4ef9e65acd88b6f215146095136a61778050b1aa6f887cc",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W07/BUILD_RE_A2_W07_Tier_Pack_Stretch.pdf": "d69920b9d85c9c4fdfd2f546b34b7a96d8e528f29173778dc3d800e053b5236d",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W07/BUILD_RE_A2_W07_Tier_Pack_Supported.pdf": "2484293692ea840e2052768a77fdf64e52b9a7c6444fbe82d7f7c7d84b26a1de",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W01/GROW_RE_A2_W01.html": "48f731f1254bdedf34f2975be791f186bea3cc7b55ab0a6a55cef0fe45b3a3a0",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W01/GROW_RE_A2_W01_Slides.pptx": "fd1dbe13c669f9ca832154c66ec8d677825a8cb3b8e7699b122c2e18cf09617b",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W01/GROW_RE_A2_W01_Staff_Answers.pdf": "ee391231d12c907215ddbaec7b5861ade2ce3eeb90ebfa70b4fe6a14207fa6dc",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W01/GROW_RE_A2_W01_Teacher_and_Cover_Plan.pdf": "75fe6d73a6c6ec22ef3cd7e828dff28521e2c6180ba83826570f474b1c966ba1",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W01/GROW_RE_A2_W01_Tier_Pack_Standard.pdf": "93b9273b5c72db1da81a40660a8ec8b7ea3b8cdb05d92c52b1a311a512834d33",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W01/GROW_RE_A2_W01_Tier_Pack_Stretch.pdf": "64a55051d9c177c70e45193c0bf68581966dbd87504d341b07179522c5b14727",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W01/GROW_RE_A2_W01_Tier_Pack_Supported.pdf": "ce29335af0bd80dc2b4e382ae11c191694d9f4a2d023fc6ef1acaa6da6a0b365",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W02/GROW_RE_A2_W02.html": "38aa56c6c60fb4fdefcc22abfaea8fe6bdaa2e09832204070205e6acdddd1568",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W02/GROW_RE_A2_W02_Slides.pptx": "7ba446bc23d0b663e1cbd64aa7f4d341c17d5955b601279183c1b176ef41230e",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W02/GROW_RE_A2_W02_Staff_Answers.pdf": "e58315da7dd88d2c67deb5244538c27e9cb3923a6508ee8ca0dfbc0a9075d13e",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W02/GROW_RE_A2_W02_Teacher_and_Cover_Plan.pdf": "88a98bb7a1c20a293ca30d5eda747a15ca7453cf736fe747cb564b6b4b3e485e",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W02/GROW_RE_A2_W02_Tier_Pack_Standard.pdf": "8f5736a1e0b38e1537d744b9ce64b3267476c53b2b20e64690c70962ba557ea3",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W02/GROW_RE_A2_W02_Tier_Pack_Stretch.pdf": "434447f22f137acd1d23db12c3dfa3604821c93a88974e451a125e881fea942b",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W02/GROW_RE_A2_W02_Tier_Pack_Supported.pdf": "4f93aa529401f46fc0ea447b226c45ce51cd236f3281996faa696f7467628411",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W03/GROW_RE_A2_W03.html": "d07d4a421d73d28f0771a119a034a443d16900f623fd6a9e2d6cf8a6e7c6988c",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W03/GROW_RE_A2_W03_Classroom.html": "5dbcaaa76ee0800a9a0d38f1f5b6f15b5fc99a514f4324e1cc6c59590eecb04e",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W03/GROW_RE_A2_W03_Slides.pptx": "cf7b644eaaf7400f7eaae46b7010d6aeaac1b03569c8af40ee7965ef603fb4ec",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W03/GROW_RE_A2_W03_Staff_Answers.pdf": "a1b6aea987050b40469c66d3fe52501bbb2b864158d44237e0b32673b753c5cb",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W03/GROW_RE_A2_W03_Teacher_and_Cover_Plan.pdf": "9a6f3cd3082da88b9ffcfc5134f551ee6e497afa0d042106987c4ba525187ea6",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W03/GROW_RE_A2_W03_Tier_Pack_Standard.pdf": "d6dc0908fe3d20a8574681aa0320d90b6d85b1ee8922d22f4eadeb9003926f82",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W03/GROW_RE_A2_W03_Tier_Pack_Stretch.pdf": "4eb6b438d8850c42ec6e06f85df1429cdabc401862cab8ce4172687d30e67c6b",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W03/GROW_RE_A2_W03_Tier_Pack_Supported.pdf": "c3815089a4074d0228ad6d151e7bacab666134a8cd46ae9d889f726448c19d73",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W04/GROW_RE_A2_W04.html": "43d6b0968cf8a9f28ca81baaf6886da190011118984ad99f350026f05c29eb37",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W04/GROW_RE_A2_W04_Classroom.html": "2a63b5d62d9f3e073aed0e54128004c9d4c76701390fb0ce746e2e3ed1ab136e",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W04/GROW_RE_A2_W04_Slides.pptx": "a08aef8c204bee796576c2c8e3bb711234e315ee69e1a1428a86c21f932f631f",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W04/GROW_RE_A2_W04_Staff_Answers.pdf": "eca49f6ef48f7e228fcbd44f50534a5a756ef784e82a1f6f7595d4246bc06f67",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W04/GROW_RE_A2_W04_Teacher_and_Cover_Plan.pdf": "9a2278d5db4cbf4543d0ac9c8763ed3c499d66c6e1567c729c8eeafa7ee14f67",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W04/GROW_RE_A2_W04_Tier_Pack_Standard.pdf": "eda8fd4971aec58584cb5ca3e984dfc47e23dade328e49f0312f50fe15e84992",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W04/GROW_RE_A2_W04_Tier_Pack_Stretch.pdf": "b1c63be8914ac0da98bbb11c9e6bc661e0eaca3667793c872f8f8e0e1d7d971b",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W04/GROW_RE_A2_W04_Tier_Pack_Supported.pdf": "38a078cd037ecda723c511032212fe881a852b248cce377f93dcd3089b48ca76",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W05/GROW_RE_A2_W05.html": "8f136523701e7fdd7238f915984701fa0345dedd8f1cdb24346fe1fb32bd3991",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W05/GROW_RE_A2_W05_Classroom.html": "a84ceaf13ba2f9025ecc11e13f18d3aaf988db38985ce1ab7c0d6b6120bdeefa",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W05/GROW_RE_A2_W05_Slides.pptx": "8f4925a8e4619d4f085daa4f017143424d722f87d5d4607720d752608f8cafbd",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W05/GROW_RE_A2_W05_Staff_Answers.pdf": "99a253f94923c58934f036e673a3fc31924f9cc2a24e81c830885e8aa1eb7f53",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W05/GROW_RE_A2_W05_Teacher_and_Cover_Plan.pdf": "2729a39dad31827417162d0b9cf5e2f3f872f4a4893021e32ced196a4da70a64",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W05/GROW_RE_A2_W05_Tier_Pack_Standard.pdf": "9684f7f6e527618efcca16ed0d845c1959c20caca83af9e94e96701ed7a4a0e6",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W05/GROW_RE_A2_W05_Tier_Pack_Stretch.pdf": "4d53983c72c4c0632b82524f125104faa5391f187ac689c019ea108222ab18e5",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W05/GROW_RE_A2_W05_Tier_Pack_Supported.pdf": "8c7ce30cab0a1206d14e57cf850760ed799a131185ba482ca9ba5c35bd710629",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W06/GROW_RE_A2_W06.html": "11302d9f34895d59b2cd477979e5be3d4d5ec0a65a21e1c8078ec072c23f56c0",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W06/GROW_RE_A2_W06_Slides.pptx": "6da9d01275c37c91cb18eb347d1a097c43b34947cd0fc382e584d16022a62342",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W06/GROW_RE_A2_W06_Staff_Answers.pdf": "c4a0588bec1a9555f19b963a2b70213f901318812ca03a5cd8142ac856870b33",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W06/GROW_RE_A2_W06_Teacher_and_Cover_Plan.pdf": "56558f540dac43aeb87b7a9f5181d6b98e5afbce2fb74143697235e8708f507e",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W06/GROW_RE_A2_W06_Tier_Pack_Standard.pdf": "97044e944c76b0069b23c7b1c2b5e9dc6ad8d157b242cad0416b36edd98b3961",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W06/GROW_RE_A2_W06_Tier_Pack_Stretch.pdf": "945048b8abc25804637c39e2a529816d988796a8f9bf19d5aec3bf39c60ee12b",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W06/GROW_RE_A2_W06_Tier_Pack_Supported.pdf": "6fa0f54319eb8cdd066a1322a5ad9708fb1b344fb38afdc16e12f959fcada26f",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W07/GROW_RE_A2_W07.html": "c5fb7739ad978f8f453f27a1f7e1dff4863bb8c1f99281cf3b6246d94d202121",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W07/GROW_RE_A2_W07_Slides.pptx": "267976ade5cd07f321ada0ce291f5db45f19f1a0ec1662081155d2d1a16d4a1c",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W07/GROW_RE_A2_W07_Staff_Answers.pdf": "e1989b45b571347ee594e5c31f7b31d4f5558911f99ecd30bd424cbaf33656f0",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W07/GROW_RE_A2_W07_Teacher_and_Cover_Plan.pdf": "fd0284b14676f0b95ed901aa03381e350077ae296bd989ccfa96668d74be50e3",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W07/GROW_RE_A2_W07_Tier_Pack_Standard.pdf": "4cbf0b3e339d076edb9357e6be9893b80bf76ccc3b8f594f28be1407715a2359",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W07/GROW_RE_A2_W07_Tier_Pack_Stretch.pdf": "ce400eb66b0dafa9ac9c4dd651b1018f4d3057b920ac40c31e2eb7791a4198f3",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W07/GROW_RE_A2_W07_Tier_Pack_Supported.pdf": "0514570715c3aea733108a2f5bf3c2d96325c6946e1569c70277a7be61b2729b",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W01/LAUNCH_RE_A2_W01.html": "54424156d912cd707b31b36bbe25bccc85723d41d057566b4b28b0a14cc16bfa",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/LAUNCH_RE_A2_W02.html": "cbff1a4fb1ad2c496fa3f5802c997ada7cb2c962f1a7f9b0237f90fb4e536274",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W03/LAUNCH_RE_A2_W03.html": "64e17479d870102b8e69667c9b412c48388c62f0db4828c84aefeb72df9c0b39",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W04/LAUNCH_RE_A2_W04.html": "e33fbbee987350f5a589e1f2e245af62ada5498a6786031688b3567a8ad6047f",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W05/LAUNCH_RE_A2_W05.html": "ce854679d7290730dde1d91ccb620c9e7402f28454ed7369615dcb03a9061b51",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W06/LAUNCH_RE_A2_W06.html": "377b7432afa09f6a6f1e32d3bac799cfb111d0258b65e8f5dc8dc2e53809ac63",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W07/LAUNCH_RE_A2_W07.html": "27b34ab25d99f60d5f93b627f9c11571b3491e2db2bed51b6120cbdaab8e4bbc",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Careers/Build/Autumn_2_2026-27/CAREERS_BUILD_A2_W03/CAREERS_BUILD_A2_W03.html": "19c02edb4ed58ba9b512ae22a04326eb57e4f7d79524c908933771dae8e07e0d",
        "Careers/Build/Autumn_2_2026-27/CAREERS_BUILD_A2_W03/CAREERS_BUILD_A2_W03_Classroom.html": "7fe40edb59887860185a075d8967c6fa835ec5c1809a7e498678612f4ffc7d16",
        "Careers/Build/Autumn_2_2026-27/CAREERS_BUILD_A2_W04/CAREERS_BUILD_A2_W04.html": "29ea84d9d8d2e944e7f56493e3f357766209cc0fb5a74a1ce87f9c0caf81f7be",
        "Careers/Build/Autumn_2_2026-27/CAREERS_BUILD_A2_W04/CAREERS_BUILD_A2_W04_Classroom.html": "4db4e27e7e67edbcc68a8ee08facf9902371cd31c58b327211a9affcf0bdfbc0",
        "Careers/Build/Autumn_2_2026-27/CAREERS_BUILD_A2_W05/CAREERS_BUILD_A2_W05.html": "b3e081f4d4528329b2fa4f50b25b9424073c875b16d1429876a086d249a74900",
        "Careers/Build/Autumn_2_2026-27/CAREERS_BUILD_A2_W05/CAREERS_BUILD_A2_W05_Classroom.html": "2f3863ba0f1d959949d9b9c59fcdcd2b720486f38ff85625e300d159fe9a1014",
        "Careers/Build/Autumn_2_2026-27/CAREERS_BUILD_A2_W06/CAREERS_BUILD_A2_W06.html": "49e862c7bcb0c1a69bfb2e7dc7fe185835357b182cf4e3aeaa84c8ff78ce6b54",
        "Careers/Build/Autumn_2_2026-27/CAREERS_BUILD_A2_W07/CAREERS_BUILD_A2_W07.html": "142fce3d218bb25406f28be5f6d368db844b148f97749516c814f5e4b83bc001",
        "Careers/Launch/Autumn_2_2026-27/CAREERS_LAUNCH_A2_W01/CAREERS_LAUNCH_A2_W01.html": "e3463c17670c59cd38ded8168cb8e4bb95c81669f5178b81d2d2b7712dd43db7",
        "Careers/Launch/Autumn_2_2026-27/CAREERS_LAUNCH_A2_W03/CAREERS_LAUNCH_A2_W03.html": "7fd040fb52e833c650368ff47a0998d500f84e3558c166592c39b57af7f61855",
        "Careers/Launch/Autumn_2_2026-27/CAREERS_LAUNCH_A2_W04/CAREERS_LAUNCH_A2_W04.html": "1bf820da67c08cef6988a4e5ca66ef0c7369c2d6cf98da9cecd30a705523c761",
        "Careers/Launch/Autumn_2_2026-27/CAREERS_LAUNCH_A2_W04/CAREERS_LAUNCH_A2_W04_Classroom.html": "a8b9f032af9934f612c980c636753ad5d89b8af3a6f024720a0e764a3e0422cb",
        "Careers/Launch/Autumn_2_2026-27/CAREERS_LAUNCH_A2_W05/CAREERS_LAUNCH_A2_W05.html": "52de724bc1f17828d7cb2318c2c60e7d7c14deb892c1d94f5bbca2b99ecbe145",
        "Careers/Launch/Autumn_2_2026-27/CAREERS_LAUNCH_A2_W05/CAREERS_LAUNCH_A2_W05_Classroom.html": "b8c293319a9453d12866c66653315c86769ea3485d9439b8c9b5ddb77cd65512",
        "Careers/Launch/Autumn_2_2026-27/CAREERS_LAUNCH_A2_W06/CAREERS_LAUNCH_A2_W06.html": "3568e6db8201420e9f54e19dc7e926ac3a76f764fb1bddbf0041e27227ecf524",
        "Careers/Launch/Autumn_2_2026-27/CAREERS_LAUNCH_A2_W07/CAREERS_LAUNCH_A2_W07.html": "a0cfe16d95c243b673bb9377ba267009a039f393684d059f98efabd660e97c18",
        "DT/Launch/Autumn_2_2026-27/DT_LAUNCH_A2_W03/DT_LAUNCH_A2_W03.html": "17745e5291aebfeaaee5ae6f9cf41b31430680dd602b0ca9dedd4dadafdeab80",
        "DT/Launch/Autumn_2_2026-27/DT_LAUNCH_A2_W04/DT_LAUNCH_A2_W04.html": "1f498118b132b522e9e156a353b7532f2ccad2f5db7a9237845a5f5204f39a4c",
        "DT/Launch/Autumn_2_2026-27/DT_LAUNCH_A2_W05/DT_LAUNCH_A2_W05.html": "b97ecc10543b344d8d43a5808436d8067566e14fde8d37adc7814b11f1ede34a",
        "DT/Launch/Autumn_2_2026-27/DT_LAUNCH_A2_W05/DT_LAUNCH_A2_W05_Classroom.html": "7095a4c7a64abc8864462a97ef5f64bcd664c9f8943f9597745d26e39722bb06",
        "DT/Launch/Autumn_2_2026-27/DT_LAUNCH_A2_W06/DT_LAUNCH_A2_W06.html": "5b5291904ec04c49c7fd1e16aa54d45d83ff5913978e470d1ae185fcdb26bb2f",
        "DT/Launch/Autumn_2_2026-27/DT_LAUNCH_A2_W06/DT_LAUNCH_A2_W06_Classroom.html": "cd7975912abe89c10710bd49a4ae2f992b4cee7b180f90ae4d0e8c7f5c0d8f1d",
        "DT/Launch/Autumn_2_2026-27/DT_LAUNCH_A2_W07/DT_LAUNCH_A2_W07.html": "20fa303438df0e8229e5c219664f856cb061fc2e6e649143e430deee4ae6994d",
        "PSHE/Grow/Autumn_2_2026-27/PSHE_GROW_A2_W03/PSHE_GROW_A2_W03.html": "44ed3c07171d0818166bc19fa4a9464657d79e7f01e7a434ada8992b19aaa08a",
        "PSHE/Grow/Autumn_2_2026-27/PSHE_GROW_A2_W04/PSHE_GROW_A2_W04.html": "b97750db1d2ba0a44d4d7ab9a8cf8b3cf971583623c90ea4bf2b43bffbcf1897",
        "PSHE/Grow/Autumn_2_2026-27/PSHE_GROW_A2_W04/PSHE_GROW_A2_W04_Classroom.html": "59513afe36f0993f675215605f9e9b08f48afe6d85f7d58f35bf5bc682dae9ba",
        "PSHE/Grow/Autumn_2_2026-27/PSHE_GROW_A2_W05/PSHE_GROW_A2_W05.html": "b7e9eca83c2eaa00c787bbd4dc63a320a283fcce05d10d4092f6a11eb2ae9851",
        "PSHE/Grow/Autumn_2_2026-27/PSHE_GROW_A2_W05/PSHE_GROW_A2_W05_Classroom.html": "ccd5be529d0a608028675969ba8f76a77796fa1d705a67ce6d3b7a87938788d4",
        "PSHE/Grow/Autumn_2_2026-27/PSHE_GROW_A2_W06/PSHE_GROW_A2_W06.html": "8cb980fe91af21bd847dc60281a7c7f989ebdc7b0ef6271c727bf4933fa95fb0",
        "PSHE/Grow/Autumn_2_2026-27/PSHE_GROW_A2_W07/PSHE_GROW_A2_W07.html": "4379f79dead161fd338a614dad73bb43b90be477ae1d5c8c8c197f4c84708d4b",
        "RSE/Launch/Autumn_2_2026-27/RSE_LAUNCH_A2_W03/RSE_LAUNCH_A2_W03.html": "778088dcbd01dc04b0b36272ecfe3503dfdec92cf8e1ffd5d7c913e1c4bd1fdd",
        "RSE/Launch/Autumn_2_2026-27/RSE_LAUNCH_A2_W04/RSE_LAUNCH_A2_W04.html": "8972fd6ef9a695ce37528fd382ab9c81249999ba8289bd2d44b8f5ac4e11aba3",
        "RSE/Launch/Autumn_2_2026-27/RSE_LAUNCH_A2_W05/RSE_LAUNCH_A2_W05.html": "9b8d1619c9edd0533bac944f99338d3892b222ae299981e3a1d241a2c85af869",
        "RSE/Launch/Autumn_2_2026-27/RSE_LAUNCH_A2_W05/RSE_LAUNCH_A2_W05_Classroom.html": "b4ef1a70e0ff502fd40a01b170c16483bc348b0abb23ec08e21b6cdbb9c685ea",
        "RSE/Launch/Autumn_2_2026-27/RSE_LAUNCH_A2_W06/RSE_LAUNCH_A2_W06.html": "66b9daa91b29e0ad633ec99c29b6301c7812b9eb1ad3efdd68f5fe7fcbcd5628",
        "RSE/Launch/Autumn_2_2026-27/RSE_LAUNCH_A2_W06/RSE_LAUNCH_A2_W06_Classroom.html": "ccbba64ac979461cc684610b69109a05fc92f014dfa880bcc8653999e20d4c40",
        "RSE/Launch/Autumn_2_2026-27/RSE_LAUNCH_A2_W07/RSE_LAUNCH_A2_W07.html": "0d372a10c6dda13357c7778e44f675c5cfef1af3dc8d025789f2c6135da784fb",
        "RSHE/Build/Autumn_2_2026-27/RSHE_BUILD_A2_W03/RSHE_BUILD_A2_W03.html": "37f10198e052abb6093ef18921f97cbd4d6d6bae80f8ad9e7bcd785c68bfdb18",
        "RSHE/Build/Autumn_2_2026-27/RSHE_BUILD_A2_W04/RSHE_BUILD_A2_W04.html": "69598dbeed81943751a7026dea849e44d5816fe28d1c5f55a5c23849924b4464",
        "RSHE/Build/Autumn_2_2026-27/RSHE_BUILD_A2_W04/RSHE_BUILD_A2_W04_Classroom.html": "aafb98538d727175b3080f9e11811aed9ca476766b449c822dd4672c35ccf770",
        "RSHE/Build/Autumn_2_2026-27/RSHE_BUILD_A2_W05/RSHE_BUILD_A2_W05.html": "3ad9627fe0a586536ede17f513f2c5e2f27a05a1b375353229782fb5af0c6ef0",
        "RSHE/Build/Autumn_2_2026-27/RSHE_BUILD_A2_W05/RSHE_BUILD_A2_W05_Classroom.html": "96611b74cca659b090aca74279c7089330dc1df32a8c3b17fca79dbb56a30b4a",
        "RSHE/Build/Autumn_2_2026-27/RSHE_BUILD_A2_W06/RSHE_BUILD_A2_W06.html": "f74523ad05f55d334d8f13f5d45277674892b9f8af0fb0ace6870f15e0ce451b",
        "RSHE/Build/Autumn_2_2026-27/RSHE_BUILD_A2_W07/RSHE_BUILD_A2_W07.html": "1010f273e1485a400c6638896ece6abecd1f617e2bf2dfb1a20ecdd37d8d5058",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_A2_W01/VOC_LAUNCH_A2_W01.html": "ce17f2c3a121d26e2bd959ca4de3a027c012752d106300de34818da25eb31cfa",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_A2_W03/VOC_LAUNCH_A2_W03.html": "bc997f8b792844a24892a4c5db7172de0fe64b187b24780a8b150e26b1df59bc",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_A2_W04/VOC_LAUNCH_A2_W04.html": "e75d4c67ba0f12ed1c414baea8eb21cd4a1916ceef2f5f70ab26a83a69ce92c1",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_A2_W05/VOC_LAUNCH_A2_W05.html": "693741028adf8b09d987924f4747d435f355235fdf30cb1fd1009a8440d5e156",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_A2_W06/VOC_LAUNCH_A2_W06.html": "d2fcc8127def8911518d669091e7fbd7667d63cda39534f66574ac79d5a345bd",
        "Art/Build/CREATIVE_ARTS_A2_W07/Public/ART_BUILD_A2_W07_P1.html": "377d79818fad149c885ec8c0e90cda1294b1b36b36c298eace0d0f9b4c6b5a96",
        "Art/Build/CREATIVE_ARTS_A2_W07/Public/ART_BUILD_A2_W07_P1_Slides.pptx": "3a083d13099905e570b0ba7ea72199b6c30c0753d2f560890ef212fded961f7b",
        "Art/Build/CREATIVE_ARTS_A2_W07/Public/ART_BUILD_A2_W07_P1_Teacher_and_Cover_Plan.pdf": "b0825f3ae985d31a4bfd0ec304ed06ae281bd56a02e15561041580ba5adfa01c",
        "Art/Build/CREATIVE_ARTS_A2_W07/Public/ART_BUILD_A2_W07_P1_Teacher_and_Cover_Plan.docx": "76aedebecbb50f1c832a9c1290b018aa72e684063884fe0eed4faaf1283a4cbc",
        "Art/Build/CREATIVE_ARTS_A2_W07/Public/ART_BUILD_A2_W07_P2.html": "96716e4595e6ea3985b6b9d886f4f4ff2e84919c8ff70e1afe13232a04037ce9",
        "Art/Build/CREATIVE_ARTS_A2_W07/Public/ART_BUILD_A2_W07_P2_Slides.pptx": "c00cf9ee4a416035445cca799852a5090cf82def74e83864043ac7eebe489ada",
        "Art/Build/CREATIVE_ARTS_A2_W07/Public/Sequence_and_Evidence_Guide.pdf": "8b69a1d5a42c34e2b9c37e9a59f91ba17c579026c9468e3c516bd17581bac350",
        "Art/Build/CREATIVE_ARTS_A2_W07/Public/Sequence_and_Evidence_Guide.docx": "79d0230a47403adc2bf5c2256628ddf4d5de15d1a525052a69fe2130fdebf5f1",
        "Art/Build/CREATIVE_ARTS_A2_W07/Public/ART_BUILD_A2_W07_P2_Teacher_and_Cover_Plan.pdf": "3b16579ecf13c9595ca5037ebee6e8c61f9adffbba6c3dea407565afb0d355fe",
        "Art/Build/CREATIVE_ARTS_A2_W07/Public/ART_BUILD_A2_W07_P2_Teacher_and_Cover_Plan.docx": "5c4096e2bbb641891b40f6f0910381ebec791059055fa1b4bdf70ec413733ae4",
        "Humanities/Teaching_Packs/RE_Autumn_BUILD_Reviewed/BUILD/Autumn_2/W01/BUILD_RE_A2_W01_Slides.pptx": "e73ca74c88bd617904048bb31d71a5a6ffeaa3d354722a4ab0a98af7dc1d0795",
        "Careers/Build/Autumn_1_2026-27/CAREERS_BUILD_A1_W01_P1/CAREERS_BUILD_A1_W01_P1.html": "c8a1d4070fb6cbbdb7ae822d09ec70bf47087760c6bfd5487cbd2db83108579e",
        "Careers/Build/Autumn_1_2026-27/CAREERS_BUILD_A1_W01_P2/CAREERS_BUILD_A1_W01_P2.html": "36d3a2bb564bd0839ea1b351921955ab806fafaf2c32895032c261166999a5b2",
        "Careers/Build/Autumn_1_2026-27/CAREERS_BUILD_A1_W02_P1/CAREERS_BUILD_A1_W02_P1.html": "09d4c2a7ce6cc5a9bf8e39483010a0ac3bab888e65db241cc3d278aeab429364",
        "Careers/Build/Autumn_1_2026-27/CAREERS_BUILD_A1_W02_P2/CAREERS_BUILD_A1_W02_P2.html": "1c2556c89477b4bbd17a71ea3b7769a8ed590554f063f16d9562bffd73ce9343",
        "Careers/Build/Autumn_1_2026-27/CAREERS_BUILD_A1_W03_P1/CAREERS_BUILD_A1_W03_P1.html": "466e929b30c3728288b3884e7c77c91f87f2074b03fbd39d5078692ced2acd68",
        "Careers/Build/Autumn_1_2026-27/CAREERS_BUILD_A1_W03_P2/CAREERS_BUILD_A1_W03_P2.html": "ab16e2a72afa14f35cdcf6530365fe9d61b7e274348d3a79997740a7d9a18d41",
        "Careers/Build/Autumn_1_2026-27/CAREERS_BUILD_A1_W04_P1/CAREERS_BUILD_A1_W04_P1.html": "068fbb137d3c317b1ce89f9d46f11d97d10d9719d524ca71b1b687a311f6c4db",
        "Careers/Build/Autumn_1_2026-27/CAREERS_BUILD_A1_W04_P2/CAREERS_BUILD_A1_W04_P2.html": "2978a75e9231173c8e4dc14403a09eeed5005d01c81116e70874ab02f29286bf",
        "Careers/Build/Autumn_1_2026-27/CAREERS_BUILD_A1_W05_P1/CAREERS_BUILD_A1_W05_P1.html": "3aa268cb3a767689fad80478895e17f563fb0d62564664bd880b94b76e86e946",
        "Careers/Build/Autumn_1_2026-27/CAREERS_BUILD_A1_W05_P2/CAREERS_BUILD_A1_W05_P2.html": "d02a6b340c665ca5c011535597809decb4b0ae0299fcf9cba9145a91efa6ac71",
        "Careers/Build/Autumn_1_2026-27/CAREERS_BUILD_A1_W06_P1/CAREERS_BUILD_A1_W06_P1.html": "fed0b387c7f413262cfef2e9c7401f6f0d12422077058f0b61cd3502f94084f0",
        "Careers/Build/Autumn_1_2026-27/CAREERS_BUILD_A1_W06_P2/CAREERS_BUILD_A1_W06_P2.html": "09f4148a9a69c33a7f53cfb8ab133c4183e3f321a4d1cc3df3bbb214343b27c9",
        "Careers/Build/Autumn_1_2026-27/CAREERS_BUILD_A1_W07_P1/CAREERS_BUILD_A1_W07_P1.html": "38d6622aeb740ead8e34cf5b300b1b41cb914de56664842a816f9234db6f0d64",
        "Careers/Build/Autumn_1_2026-27/CAREERS_BUILD_A1_W07_P2/CAREERS_BUILD_A1_W07_P2.html": "7a5aad9630006d0e9057125da0d7a088740fcb1a6ea45aa7de3308f5cdcb4540",
        "Careers/Launch/Autumn_1_2026-27/CAREERS_LAUNCH_A1_W01_P1/CAREERS_LAUNCH_A1_W01_P1.html": "e3d67ea86e645fef97af5d107e4e8d41d9d187fd79e4dddeeacb172b92066517",
        "Careers/Launch/Autumn_1_2026-27/CAREERS_LAUNCH_A1_W02_P1/CAREERS_LAUNCH_A1_W02_P1.html": "f6064592e75668ce0767c08ba36d8749b97f3519d29be3bd3f908a76d26139e8",
        "Careers/Launch/Autumn_1_2026-27/CAREERS_LAUNCH_A1_W03_P1/CAREERS_LAUNCH_A1_W03_P1.html": "8fbd23bbe9b80e0a1350de5f3940be93606a6a92250274fbe20261d4eececdc0",
        "Careers/Launch/Autumn_1_2026-27/CAREERS_LAUNCH_A1_W04_P1/CAREERS_LAUNCH_A1_W04_P1.html": "71635b9ad0ef8b0464b926357a9d01b38d9933d1924d92bc4edf227d459af852",
        "Careers/Launch/Autumn_1_2026-27/CAREERS_LAUNCH_A1_W05_P1/CAREERS_LAUNCH_A1_W05_P1.html": "9cf40577ae13d21bb8eb1a60eb554671ca6c848ad2d941d6279055ad1b9a1c09",
        "Careers/Launch/Autumn_1_2026-27/CAREERS_LAUNCH_A1_W06_P1/CAREERS_LAUNCH_A1_W06_P1.html": "310dba5f2d7b55f6edd054ec961dbd219517b89b9629f706828115c65d879ed2",
        "Careers/Build/Autumn_2_2026-27/CAREERS_BUILD_A2_W02/CAREERS_BUILD_A2_W02.html": "cb5f4bba4973c94bb879ecc7a7cf2d790012109cc56954bb29c09aed25d9ee85",
        "Careers/Launch/Autumn_2_2026-27/CAREERS_LAUNCH_A2_W02/CAREERS_LAUNCH_A2_W02.html": "367115ee24e53d3919ab9e37896fe7c0c455ae42423cc63bb54a3b946c31f3ed",
        "DT/Launch/Autumn_2_2026-27/DT_LAUNCH_A2_W02/DT_LAUNCH_A2_W02.html": "55da8f034dc8851da071ad0902bb8bf9dae91cdaeefb075079f68ff73be37779",
        "Humanities/Teaching_Packs/HUM_Autumn_2_BUILD_Reviewed/BUILD/Autumn_2/W01/HUM_BUILD_A2_W01_Slides.pptx": "32cfac21858bda55f8510a4910c4b63a41c2587df395849fe46ced47f79da1ec",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W01/HUM_GROW_A2_W01_Slides.pptx": "5529590dbef12dc21b9a366f833ebe470154c8392b327746a459a93089f77f5e",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W01/HUM_LAUNCH_A2_W01_Slides.pptx": "7b0a83fd26bee1583892861a9ec011fdc13ef797543d2b6e881f8c669f6bbe34",
        "ICT/Teaching_Packs/GROW_Computing_Autumn2/GROW_ICT_A2_W01/Public/ICT_GROW_A2_W01.html": "a8fcb66f4a005950fd91e9a34cb85929b932cbebe8cd9454965991c7e92fd40e",
        "ICT/Teaching_Packs/GROW_Computing_Autumn2/GROW_ICT_A2_W02/Public/ICT_GROW_A2_W02.html": "a8612448de30599b8f42ea327da7152ab5e4d6335ee3b74f41c2a0e761b025cd",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W02/Public/ICT_LAUNCH_A2_W02.html": "d4fee014e77af818a8c798b6ac1a7e595f0f2cfdf0c6a730bbbefc6aa7db0edf",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W02/Public/ICT_LAUNCH_A2_W02_Slides.pptx": "d8a67c0c47d3048fbf7940d402a1abb2855f2c3149bbb95d20810f1deceee705",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W03/Public/ICT_LAUNCH_A2_W03.html": "93cfa59e463afd30141e09f823ab180bd345be6ef25108a87d756f6b70772ac0",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W03/Public/ICT_LAUNCH_A2_W03_Slides.pptx": "3997dcd5d34b2c40a95860d86bd13765c9809a2e5fc7aec1fb4cb991f5ff1ac7",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W04/Public/ICT_LAUNCH_A2_W04.html": "f4c37e552c9547b1dc5c1801930b9b8b7bd5ad85da94e466a9a1547945906e3e",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W04/Public/ICT_LAUNCH_A2_W04_Slides.pptx": "267644a0c019c8a45b651b42731ae0cc92e5e5e4739f11eeacdd2ee2273d4301",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W05/Public/ICT_LAUNCH_A2_W05.html": "f412ac4f9317a29584c0e1db665816b909c78bacc84ceea2b0cef82ef8dd3867",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W05/Public/ICT_LAUNCH_A2_W05_Slides.pptx": "7cee4843f44725d5f295bbfd6c1015e739f51ce03d37c9d141080de088dcd690",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W06/Public/ICT_LAUNCH_A2_W06.html": "f1ecdc626709612e940cf9ebbb53e03f5ee491968643e107fbb6b1f8b535b445",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W06/Public/ICT_LAUNCH_A2_W06_Slides.pptx": "4da2dc19b567adde99b767eaaa29f6d3ae3ef361cc119c0c305e3c68276f802a",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W07/Public/ICT_LAUNCH_A2_W07.html": "f7395293e55287db6f631a0bb54c59b93776bd9dd416ed5723667957850da8b6",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W07/Public/ICT_LAUNCH_A2_W07_Slides.pptx": "0cbe4f2ad9ad221bd66821f886202b3adb9cbfae213ee64a74c6c88150e45355",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W01/LAUNCH_RE_A2_W01_Slides.pptx": "883d873acfaff940a4a471e89823793e872966eb6dbe3c0de76771c9d0db0681",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/LAUNCH_RE_A2_W02_Slides.pptx": "fb6428630709141ec9d59293c2b9ac810f762cefd776bcb7d0f7fc76fa5bdbce",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W03/LAUNCH_RE_A2_W03_Slides.pptx": "1f9c0f12321547029af91e3cd046a2a9a63f8f8da791b5d8a173702c4e8f1624",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W04/LAUNCH_RE_A2_W04_Slides.pptx": "bece4342df6955915da38f305272a02c71bffdb75cbb20f1c9e0e14cb8f0b54b",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W05/LAUNCH_RE_A2_W05_Slides.pptx": "7068503eba0d29c83b433e5e6cc5ac9a45b8f0d6cee15d7a2ca8520b77d4bdd2",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W06/LAUNCH_RE_A2_W06_Slides.pptx": "3888c271392353afad7818f32947a583ebac5729856cec36a649287105aba6b5",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W07/LAUNCH_RE_A2_W07_Slides.pptx": "8654afc9d680703587ab22f2f24674479a8bd8d599dc5f8c738bfd0954f9fffe",
        "PSHE/Grow/Autumn_2_2026-27/PSHE_GROW_A2_W02/PSHE_GROW_A2_W02.html": "298141f2570b864f6349bf0c306b9538643a740941f6b47d66df91efe6511e06",
        "RSE/Launch/Autumn_2_2026-27/RSE_LAUNCH_A2_W02/RSE_LAUNCH_A2_W02.html": "57f59c1d5d88807df0e5705eca1bb4b0501ba3e40b490320fd069036ef2c1ab7",
        "RSHE/Build/Autumn_2_2026-27/RSHE_BUILD_A2_W02/RSHE_BUILD_A2_W02.html": "5e80884d7882b3c1e7920d15f9cfd81c7772040cbb4e5422772f94753469cd02",
        "Vocational/Build/Autumn_2_2026-27/VOC_BUILD_A2_W02/VOC_BUILD_A2_W02.html": "adcdc4b13254ed15c44a162eef2ed040cc72fbc4d40174b5b029a7a836cdb0d3",
        "Vocational/Build/Autumn_2_2026-27/VOC_BUILD_A2_W02/VOC_BUILD_A2_W02_Classroom.html": "3f75e516889ad8a62aa70c6cc1d203431c73d706b822b921a5c3025e44d22b73",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_A2_W02/VOC_LAUNCH_A2_W02.html": "9b7280c53c9802f6b036abf8b80b5e9801bcc7d26eccd291797e0e64389425fa",
        "Art/Build/ART_BUILD_A2_W05_P1/Public/ART_BUILD_A2_W05_P1.html": "02c8a3d82b1e868636f3091d8c3f4087f6df0f9d0fa68051f79557b6b47061aa",
        "Art/Build/ART_BUILD_A2_W05_P1/Public/ART_BUILD_A2_W05_P1_Classroom.html": "dc3249c732f2c3a92381c97e3b93a0d2b59e3a5435bab659f48e930b9a62a805",
        "Art/Build/ART_BUILD_A2_W05_P2/Public/ART_BUILD_A2_W05_P2.html": "6dd47233aff671f1d05de6ccfec4f72e6b2013927d4054c9b5f0dc5cdc44bae1",
        "Art/Build/ART_BUILD_A2_W05_P2/Public/ART_BUILD_A2_W05_P2_Classroom.html": "b517b5465e4c933c0d0dcfc9cd24552791e3190153455d28476ad0d49f33af43",
        "Art/Build/ART_BUILD_A2_W06_P1/Public/ART_BUILD_A2_W06_P1.html": "90004dbec13dd87f7143db0ed9a4c9f4bacb9dbeb33045c0cacdb11f527db6cc",
        "Art/Build/ART_BUILD_A2_W06_P1/Public/ART_BUILD_A2_W06_P1_Classroom.html": "ced97bec0ee2be4cfbe3c87b1bfce21fbff7c6bacb1ff994cfd7552ef4f19d50",
        "Art/Build/ART_BUILD_A2_W06_P2/Public/ART_BUILD_A2_W06_P2.html": "aae3f51b1b060ef1f8ed3c8545715c5c12d9de29a7355af707b36f3761de5cce",
        "Art/Grow/ART_GROW_A2_W05_P1/Public/ART_GROW_A2_W05_P1.html": "ef8f1aae49cd2f4e0f2d83399d2fcb4bcb3c31a837038e61d5bab84af0a623c1",
        "Art/Grow/ART_GROW_A2_W05_P1/Public/ART_GROW_A2_W05_P1_Classroom.html": "f207c0b19398dc10a8b99da72f4c0bc0f37f7c3e5ff87c6edf3b148270c0e65a",
        "Art/Grow/ART_GROW_A2_W05_P2/Public/ART_GROW_A2_W05_P2.html": "05424c71b0b4fb1d6098a4f69aa3370228b26e382a3d5891fbcd9e71d9e74c6a",
        "Art/Grow/ART_GROW_A2_W05_P2/Public/ART_GROW_A2_W05_P2_Classroom.html": "aac452b35ad002ee24e62d56d2633ad5a8d1623f3cfa336eb113d7c920754955",
        "Art/Grow/ART_GROW_A2_W06_P1/Public/ART_GROW_A2_W06_P1.html": "2f190faba680ccaed0b389a25459ba62324fe6e5fd291f21e69ddde4d4e7b1f9",
        "Art/Grow/ART_GROW_A2_W06_P1/Public/ART_GROW_A2_W06_P1_Classroom.html": "219f56626a30d569fe2cb16a93575dad3abf372e9c65e3d2033ec6184acb108e",
        "Art/Grow/ART_GROW_A2_W06_P2/Public/ART_GROW_A2_W06_P2.html": "19b4c732eb813abf7cb7a07cb61c7715343e9d2a7c9cc5b06dee793121b8e4c9",
        "Art/Grow/ART_GROW_A2_W07_P1/Public/ART_GROW_A2_W07_P1.html": "5a2fb000aba1758ed43e1d1509ca7fc13ec7a9bbb76644ab3ea7544a54a0c02e",
        "Art/Grow/ART_GROW_A2_W07_P2/Public/ART_GROW_A2_W07_P2.html": "c63e6b3ee49cdc4f1c28a5d2b7a89945abbcc8deb4743f7b6a04cacb8df2b422",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W02/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W03/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W04/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W05/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W06/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W07/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W03/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W04/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W05/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W06/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W07/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W01/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W02/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W03/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W04/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W05/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W06/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_GROW_Reviewed/GROW/Autumn_2/W07/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W01/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W03/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W04/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W05/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W06/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Humanities/Teaching_Packs/RE_Autumn_LAUNCH_Reviewed/LAUNCH/Autumn_2/W07/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Build/ART_BUILD_A2_W05_P1/Public/SHA256SUMS.txt": "8c949902c0506e5e7c11f9c04cffa3aa231e40959a827faa0c8b25840f4f78c5",
        "Art/Build/ART_BUILD_A2_W05_P2/Public/SHA256SUMS.txt": "84f51a822d9f7c59fe7af387b2f17a3e05df79a3724112922cb8188f76a7af26",
        "Art/Build/ART_BUILD_A2_W06_P1/Public/SHA256SUMS.txt": "c82cb8a79e1a691229a6467ae56c8649b63746c8ab29f3ba2b9e08631879eb58",
        "Art/Build/ART_BUILD_A2_W06_P2/Public/SHA256SUMS.txt": "3f5969a885a06f21bf0df1ba21afc7a2e83c188262877ad077382536896f6d84",
        "Art/Grow/ART_GROW_A2_W05_P1/Public/SHA256SUMS.txt": "d7ffc18f5d606754ebb6d35d331342398b6b124db6f17a146c426ed1d9a34e76",
        "Art/Grow/ART_GROW_A2_W05_P2/Public/SHA256SUMS.txt": "016b0b28c80ce775f1dbd9c71c7e3e2a59fd25cbab7500b870ae054bddafb3ef",
        "Art/Grow/ART_GROW_A2_W06_P1/Public/SHA256SUMS.txt": "7559b5062cc8ff589acf787290894579f46e939d81ebaa7333286dadb0fe9c32",
        "Art/Grow/ART_GROW_A2_W06_P2/Public/SHA256SUMS.txt": "d4f05d30efb745ed4bef459249a1939b434fe582a9a31b741ee71e0f02e20af7",
        "Art/Grow/ART_GROW_A2_W07_P1/Public/SHA256SUMS.txt": "f3190791d6f5a73e8ef8b73c753066edff6aa53aad2e7e2e0ab48482698b5a4b",
        "Art/Grow/ART_GROW_A2_W07_P2/Public/SHA256SUMS.txt": "373757250fde2ef9a6f420ab074753fac342ef9086805ec991a296780656a588",
        "Careers/Build/Autumn_2_2026-27/SHA256SUMS.txt": "618e979dacd4560c082a165c2384077cf95aa9e63f6505cebe0349df1cf43cda",
        "Careers/Launch/Autumn_2_2026-27/SHA256SUMS.txt": "469d9c5f14af0cd239fba3715136413ebdeb33b04bf43157805f9a3b9e9ac2ff",
        "DT/Launch/Autumn_2_2026-27/SHA256SUMS.txt": "00672ec0d95f49fc67f72ccc7f7f1a81c510d1cf15d8b68a06e069979dc5fcd3",
        "ICT/Teaching_Packs/GROW_Computing_Autumn2/GROW_ICT_A2_W01/SHA256SUMS.txt": "d89469302bb204a0418b3293a93aff87d3b1b792f7bf95b90ff6436fdaa5df67",
        "ICT/Teaching_Packs/GROW_Computing_Autumn2/GROW_ICT_A2_W02/SHA256SUMS.txt": "9cbed4ee3757f43cce689ff77073204868819e72a494de3c21521445203044d1",
        "PSHE/Grow/Autumn_2_2026-27/SHA256SUMS.txt": "c6399ebd777032625b1da67f30d4cc022db4bfe1d525eb54ebb083727c1319ea",
        "RSE/Launch/Autumn_2_2026-27/SHA256SUMS.txt": "1184ee9703e741a6afedbd009bc3939f0bd411c27af13d80014eb0c36fae9fe7",
        "RSHE/Build/Autumn_2_2026-27/SHA256SUMS.txt": "2452ba679bb0acdcc3252b497ee9463ab47b6e70ede3693acc2d4fdd085e0a6b",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W01/SHA256SUMS.txt": "e56ed9b0ef3f2bdc8e228ad211f3a431eab2cc104f39df4a2e18602da04d8ff1",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W02/SHA256SUMS.txt": "5634dfcbf572168b5be66dc25aa1df9ccac13a1bad60982fde1c3befe2f53b79",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W03/SHA256SUMS.txt": "657ecc0d47c79fb4f8cf2ff31a94333b30c03d280893d4cb988f5fb085973121",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W04/SHA256SUMS.txt": "fb8be666303947efdd8dd51130bf6fafaefb62030a3a8adf5f0f6246a3ca0767",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W05/SHA256SUMS.txt": "ca9ee52887fb0efaa9857e07f7434666a8354f4acc481e67b3773d3e97ffe96f",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W06/SHA256SUMS.txt": "4445693f2aa879aacf18234ba8b016db14b0ef4b528b540c01defc74dfe5d192",
        "Science/Build/Autumn_2_2026-27/SCI_BUILD_A2_W07/SHA256SUMS.txt": "d69d3a4f614382d18d882ceed38f00b5894669bc67319fdbff653f7562ce949b",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W01/SHA256SUMS.txt": "6c9de26b51a2cef18f30e3a68dd8cbde245e635450e0638ff1af7d9445598790",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W02/SHA256SUMS.txt": "725042b9b08c3934d9c572a42b64660c39a935a85e1dbd75fb7b7d4492b626c2",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W03/SHA256SUMS.txt": "77219bf8980f68a6a636f67b7da4bf8a67abafed05f41bbc8cb57a91822c781a",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/SHA256SUMS.txt": "1e212763edfdd34f8d347098357e1db1f6115835988c23079abf6787533d11fa",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W05/SHA256SUMS.txt": "668eb826e568339c6498235d4b49d6e8f22678c526852d45603db0710e49bbe7",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W06/SHA256SUMS.txt": "2a3a1939ed985adc9ecd5cf8edef14ce0a7c6bf6a59c5d3df52099c012478dbe",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W07/SHA256SUMS.txt": "0a0ed8fb14de6e81f5309fe88d6afefb404cd20bdac54c8bfa477f1da54895a8",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W01/SHA256SUMS.txt": "0d8f8fb664eb8698e76eaed47520569fe351a8e15027803932229aa2ccada2b6",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W02/SHA256SUMS.txt": "bbcff138a312e20cddb1e8e17eae52ca9c1bcc5f29f112451b2f42527f36e14d",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W03/SHA256SUMS.txt": "a8174c6877817a4adc78538e91010cd3649d298da2ee16a609ca12e39d9fcb73",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W04/SHA256SUMS.txt": "2d3451ce96f66f064e62cdc892688e301c7f587027000db5218aa17303f64d82",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W05/SHA256SUMS.txt": "acfff6c3428010efc1f9166f7ff3ad325019d6b0483df5063d398aa3d5d0f6be",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W06/SHA256SUMS.txt": "bf74aef10495f43a03737cb955e7bb5234cfc0af13acf4cad006bab6c8ad3fd2",
        "Science/Launch/Autumn_2_2026-27/SCI_LAUNCH_A2_W07/SHA256SUMS.txt": "aa8bb7a55255c36159a3783cc46df7d141f3782a2807ac926dfe82d46e844a3b",
        "Vocational/Build/Autumn_2_2026-27/SHA256SUMS.txt": "2643ae91aa146e131a03d38eb89b4f452b0fbd169440b9ee501f75428e2647b2",
        "Vocational/Launch/Autumn_2_2026-27/SHA256SUMS.txt": "ed3a712eb6d8e82e342421a4504da23359a1e0a9479591493d80c4ce9d8e0fc4",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W01/SCI_BUILD_A1_W01_P1.html": "3e5dcdcf156926fc33082f0f050fc0aa4a223ed0c75dad3f41eb34dde647466a",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W01/SCI_BUILD_A1_W01_P2.html": "0e953237e65f0854f5c5498396456951019dadd3ebbae38c1bce0bd3098d65ab",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W02/SCI_BUILD_A1_W02_P1.html": "6cdf18b92730470245c39b1b1658f0e9e61496aff52a97f320eca9634f6690cb",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W02/SCI_BUILD_A1_W02_P2.html": "38596a5f915ba02164fa6bca75ed6841cf2f8d4551f4437b57ca68ac0f3a240c",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W01/GROW_SCI_A1_W01_P1.html": "1acf933d214b928ef285f043befea5164093e4004afcc2673a4c5d9389e96434",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W01/GROW_SCI_A1_W01_P2.html": "5c786887fb142c298011f3ffa187adef648ed8b7d7ab33d2fa7262c93f580da7",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W02/GROW_SCI_A1_W02_P1.html": "d1f1fcb9a959fd0a8e63d4610fafc6910f7da8be856505526ed3c5130f9b6905",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W02/GROW_SCI_A1_W02_P2.html": "d102e2f25476c037f15df02c2941fcc75eee701c5bcbfa2f59cb4fadac2e5739",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W01/SCI_LAUNCH_A1_W01_L1.html": "d5f38d013021428d3772811a804166207aa34f8319d0a4fa3dc4d47249357423",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W01/SCI_LAUNCH_A1_W01_L2.html": "765286b4a1a0d4de2eb34284d64c0927fdb75201d783bb5ae4e17e81f3d1b04b",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W01/SCI_LAUNCH_A1_W01_L3.html": "432f3cbcab97db6602c5354ca36c6d627a2da041b56e254d1f2a7eba65dfc591",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W02/SCI_LAUNCH_A1_W02_L1.html": "44f9e0ef89d2687a758171b892c15d6128a69544f74f71bdc3021188774cc29e",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W02/SCI_LAUNCH_A1_W02_L2.html": "3371a608131a0ce4edfff69f1277e0481e5070db5b5be4c718211cd9d191e9db",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W02/SCI_LAUNCH_A1_W02_L3.html": "a5b3fd5ba3fcd9c21038e5e777c4033d5b347ed7abdc290d2e0d8fe9f556b9af",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P1.html": "a1ea735c137394ac47659266f7fef2e7cf8ab5104451cd5fecdbeac49b927ea5",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P2.html": "1c2ba5c8beeccf78706306f31e1e83f5d49e644c86c08882cd5d9a1f7d2cb7e8",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P1.html": "6f778ecaab90f3fce4f6f4bb79ddff51f90ab8b0d9f0fbe7ba9dddd01285d2ae",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P2.html": "d1f0d81bbb82b4cae71a8bcd561ec7860687ebf542cfb16823febe2e29b9cb07",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P1.html": "e34516aeb587fde21768ff65a0bfab23157d28f92dd63a5bf4faede8ad1d4081",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P2.html": "03b8891c8996b08e563f5b4bf23350ccd60bf0f2a9e9f01f8d7e6c84a0b1874f",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P1.html": "8a73396bf3593668f871ea6f71792ed252a24802635012d243b4b41a199dd322",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P2.html": "042622dfeced6e766897843feab210c085d15cd643eefc7b9db6d73ad56c5467",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P1.html": "3e84ff880786b049b8ec1f5642aba96f4cbd9892989a0e1ace5f90f162b55812",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P2.html": "1558988035b11d254479e0405d1fdd5fc425894e393b1a6cc5ed100415d5678f",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P1.html": "fa53f10e879d2fa73882af1bfb951c5a91d600e77172fa24b0969f6870be7fe9",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P2.html": "24032d1e06f9101b37175ab9e7863e4d808c0ccbe15db1791006665aab4f74dd",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P1.html": "cc9d6ae49d4609560622ae55bad6da8aba6089b9b7d77916317365e339ea09a5",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P2.html": "0efc85fdf24c287c95d10ec4521f65a196e3773634af808790df8bb7e2ad4d43",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P1.html": "7a07dc79f8cb568891dfbe9aac58b6b2bbdbe6f2020e42c698d6eb4c4acdfb5e",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P2.html": "e12db39d1243e526ca619ff78c3b765b9a8bce88798b0f8ab475a8b994cd72aa",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P1.html": "5d89d74b3e4becb7c51ba0d86946363b4f3801a3061d6e394496c6b19b1ce14c",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P2.html": "d1a5a31598029cce24d4175e662334b8f7a4d68a2e6c0b7e87076bdcca99f476",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P1.html": "f8ca2b08e2a9722c2c0134f65c973973936354e1ce17c414e29c32f4fb7a1c80",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P2.html": "9ab2b55523d5f81529fe9584461e25ca45cee6e11098ea3b8a9da08af7ab519d",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W03/SCI_LAUNCH_A1_W03_L1.html": "c85514d08432f906629e311f7ed0a425a489aaf9e428b413538dbe9e5526dd79",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W03/SCI_LAUNCH_A1_W03_L2.html": "f93828d5a0afc7608d79fb2c4ac31e00a3642686d12dac16a8c7581edc6be11c",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W03/SCI_LAUNCH_A1_W03_L3.html": "ff8e03c443998264dfe2f1b974e2f1568248526af57c15ba32c948712324903d",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W04/SCI_LAUNCH_A1_W04_L1.html": "a0a67b8c6066df4febcc63bd9da06556f475e2e25349927cbe0bfe9113ed9810",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W04/SCI_LAUNCH_A1_W04_L2.html": "1cf907d5cae7e42acb218e79231d14cc7590d9b97cf2fd4f852821cd5484f949",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W04/SCI_LAUNCH_A1_W04_L3.html": "82e87b0163bf421ed1092b4b78225547126abcd5cd156de8e0398a937ab269db",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W05/SCI_LAUNCH_A1_W05_L1.html": "7cdc108e3a973edc6fcd1bab707220c1a87748959fee120af10c42b10c916887",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W05/SCI_LAUNCH_A1_W05_L2.html": "f03772b641a6d3ee02755f66278f9044a6c320e81c77bd410bb6b4ee88aa3fc6",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W05/SCI_LAUNCH_A1_W05_L3.html": "9c536650d6a337720a8f160b68061534757e1e679b4266d3a973d3fb3c16fce3",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W06/SCI_LAUNCH_A1_W06_L1.html": "9a9e27501bcf3e6f7de3df9ada703a76ad466ecaf6acc4b2f304cc209291bda9",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W06/SCI_LAUNCH_A1_W06_L2.html": "134e2defeeabc454cdcfd0162587d928d6edfb0b5777c8763317a8fe46a133cc",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W06/SCI_LAUNCH_A1_W06_L3.html": "7c05fadf5d6de0f18445fec82f26cc98d0baa8b10d459bfbb7e8b599253d3bf8",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W07/SCI_LAUNCH_A1_W07_L1.html": "64830b0f2c060410705616fa62146495d219b14962dfda5787f7c4d9ad176ef5",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W07/SCI_LAUNCH_A1_W07_L2.html": "acd8b67db86054e24e1242756a7e9992323ca3e25ef6aa4c00b8b18895729f9d",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W07/SCI_LAUNCH_A1_W07_L3.html": "256f7170e54778afdcd4066c42971ed4bc47c516f8fce3a7ed95da7f33a55d65",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W03/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W04/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W05/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W06/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Launch/Autumn_1_2026-27/SCI_LAUNCH_A1_W07/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Science/Build/Autumn_1_2026-27/manifest_a1_aaa.json": "e3ad81b46033d79b6b34dc9e8e0c67722cf49b5f7612757445c9a4299d317e8c",
        "Science/Grow/Autumn_1_2026-27/manifest_a1_aaa.json": "797cfd06e0de9914fc12b0e30acbcb00d144af38116f0d6f02a99e2cea87b6b1",
        "Science/Launch/Autumn_1_2026-27/manifest_a1_aaa.json": "5174186fc3bf0f8a3e3b09e1b01e93d526dec53700fa6761b76cb1a9a133dbb7",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P1.html": "5a2b4ea6c861192abf63312ee7433b47faab2332bc823ec0c732d19cd22ca111",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P2.html": "7c5793c3c54d830913a767a1707aa823c778c0a51908c57554a31ac5a6cf0e72",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P1.html": "78208f61c8ed98a36499638f8ed6b03b8a2ffa1db7b003e32308ed340fa7da28",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P2.html": "dcd366a2209318116c09a4aa81319343e6157e54df54942413e7e54f34f2c50b",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P1.html": "52daed519f394087ccb618233b600756c770dfb59a7d019db72ddfe4b4ca2645",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P2.html": "d731d94a5c270e84f726dd2925ebe5a1371703340350451708f1ae38df96a6b3",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P1.html": "6ba0adb60cb0bb2d37c28ed5960ac2c72b29b3ce6f9379ce2095fa587711cd89",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P2.html": "037dace1f65248a614618a1920ab18908c53f6baac0703ae5967a7420c50601c",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P1.html": "5a1b1fb1261caa538fc4c351338b67641e2c805c41f52697ec0b51af79d27bd0",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P2.html": "fa63cd90b04bc7a7a63b20b5f121498631a39b2f7d0d0e5c01a273b986b70daa",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P1.html": "0053457a28e5c3b91d02644c6fe842ca239de7eadf58a44dcec197f42afb3790",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P2.html": "b221f269927b89f3578fc401267c235f9685d4da0f402b4737cb614381800d23",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P1.html": "00db05fa41f532e943c2cab0f6090f22d24f897d4c0354620c792e5d38a12332",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P2.html": "a5b6d1b3022bd0f1a6250022b4e7b4fecb5b54b1b2fbae1bcb52af7c9b0b9c8b",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P1.html": "57ef2e40fe39681064b41fd57aa74bd8a32e24fa92a56c5c2f2fbad27f38f6c2",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P2.html": "0194d69b21da1733ca3b6f15665ed7b03ef8a7ca9c585ec68974327244fc2dd2",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P1.html": "f44b1a6cbb3a2eb182be0072dae55249ff72d01df0253e3633ff6ee5a9005575",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P2.html": "b7b50253eb8ebf7a00b5db516fad0d19435e7f234e390292346f7abfb4bba81b",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P1.html": "df8e0a0581ae7bfdc53a0dcd9d5d2b07f4b5034a1984c560986abd4f8bf99c40",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P2.html": "a69266d1b1649030eb7129a93731e3f1fb5d722dc422065e0db41968a4c36da9",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P1.html": "81660b3a1cacd30508887af5b49860752612cab871ca33de3674cb0ebc07f965",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P2.html": "788311830a3216a81291225bb5731537936eaa6bc04f9a2a0f4df7c6b921cbeb",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P1.html": "03e326459ba7b3c506828b007395ece990c5e352f7280c3d80c0818136968d4e",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P2.html": "386577a999af0b4556b6478ec4112c69718f3f3806fa114ea70f1f949bfb9df3",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P1.html": "92d3c0cda5687961a90d7386b793b7167415aafcf53e333eece8b711cff968e5",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P2.html": "b6888d84d365c8f298e7e0db5595b206e8cfb27f8e53a43d7317d3dede485fa2",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P1.html": "febd2a1a5c77cbcd8c40d244221b663b37cc087a699aca831263de41f0282a87",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P2.html": "79363f49a4ffc0b9727d57e0a8486fbee3df8a3ab1d19c6e198508c63ff4666b",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P1.html": "dfed97d748ede50d24eed3c511427e318c01f99168b92cfcec75a4fa86ac4944",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P2.html": "aa52906a65e36eff7a11aa35f7db6db206b9ef346c547d25bfcf5624d041025a",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P1.html": "a225c27a154d50f389771b8f6779a388f26ac989ebc07bb5b722545a12d10cc1",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P2.html": "9220674e584d26100123e968cc36e40cc800c7ec2a3f6e8d2634f3d6a3690c9d",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P1.html": "46a506ad6d965939a1b11f504da1d07db8fc67792a1e5cc0177049f9fbd95d2e",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P2.html": "f9be28b7d3b83876289d6ab71cd5b2ed7082b81b87aec7adbbb0139f17355a4f",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P1.html": "e9d7506586b809621e6363fc1107c63d10d36196d3d47a32847f86443dd19e20",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P2.html": "be94b1e5e6748ce57e0f7f4b2f38800362aba8c330cfc1d579b49fcedbe3a391",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P1.html": "d3787f177078ca794687c1437d0b98a272bc34b259c83e345562f65ea1459c1a",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P2.html": "17872dac4f3efc79583b15d7536e612e19321859d9deb757dfc8cb6845f413b1",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P1.html": "7761c334803b3775a6e5783fd4a8ff32f52c17e8d7c9b43fc8e77d58e1299558",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P2.html": "d359b8d1774fb7326a0f22768cde26c071c24567b544c3a3c9268244a0b7ed2a",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P1.html": "e322b80e08f3691033e3180ed28bbf770bbc495a799d57be75ebad29a7d6da51",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P2.html": "96d75ebac0833657f077bec3a361230e77cda59d472e33193631694b36ed4003",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/approved-mark.jpg": "f1095531d88d17f20c7464c62887703321a0872f108d3fb78a4afc0226dac2a7",
        "Art/Build/Autumn_1_2026-27/manifest_a1_aaa.json": "0f0b7eec6daeda548c3ddef439afa5d4740a2dbe172fc45495feeefb9071fb5f",
        "Art/Grow/Autumn_1_2026-27/manifest_a1_aaa.json": "e033e3045b2ba8250e891fe287eec6784bb96156b2b0adb39886cc2fe2590885",
        "Art/Launch/Autumn_1_2026-27/manifest_a1_aaa.json": "d42816956781ac206a57e208e1aa2a736d365e36176b2c306992566e3ac4ef62",
        "Art/Build/CREATIVE_ARTS_A2_W02/Public/ART_BUILD_A2_W02_P1.html": "fe1d0c7a92cab6b53ca2457a4bee2c33ff87e952bab43bcdda698d7f0d0e75f4",
        "Art/Build/CREATIVE_ARTS_A2_W02/Public/ART_BUILD_A2_W02_P2.html": "d968244b64a4680e395f18d079114c247f994e880938e9689515926de589d20b",
        "Art/Grow/CREATIVE_ARTS_A2_W02/Public/ART_GROW_A2_W02_P1.html": "66bf01b8ac6f340d4872d667d8fc6d3c794ef681789dc703a7150efcd5cc9249",
        "Art/Grow/CREATIVE_ARTS_A2_W02/Public/ART_GROW_A2_W02_P2.html": "c18e9583320f10686de1798f26aeec3002b94f5d4eb73a6474aaf3ae26e92e06",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W02/GROW_A2_W02_Knowledge_Organiser.html": "1e3fbe313eeacabd4ae52029e8d46eb95b64f4a95b2fdd7b95da4712aab73d9d",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W02/GROW_A2_W02_Model_Transcript.txt": "bc1ff074a178966b13ebd461b7bfbcb23fef49f56b7a9817f2942575f3e9c03d",
        "Humanities/Teaching_Packs/HUM_Autumn_2_GROW_Reviewed/GROW/Autumn_2/W02/GROW_A2_W02_Pupil_Resources.html": "d7371ae139cd65d66fe9d82ad6dcdda72b860e142221f446a04ad1c0717a99cb",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/LAUNCH_A2_W02_Knowledge_Organiser.html": "790f3feeaec2c80e05cd1abe3aba9ea8f50c22b86bc590780a5580b32294cdb8",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/LAUNCH_A2_W02_Model_Transcript.txt": "b9a55ab1ad4d79c280ce3f8425755d84d863e59dba4b2f423de7e73897aac818",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/LAUNCH_A2_W02_Pupil_Resources.html": "f493d509fc989946df982b61c734103ff17eaeca32fee845089880d11c64df22",
        "Humanities/Teaching_Packs/HUM_Autumn_2_LAUNCH_Reviewed/LAUNCH/Autumn_2/W02/Teaching_Visual_1.svg": "0bab17c7a2ea500fe2868748cec341bc6bc2e094c621800a6400fa4dc9f89b0c",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P1_Editable_Pack.docx": "d7d682b78a44fa51113dee0d4ec49b6a851f298334ab9524df68432aee0ad7b2",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P1_Knowledge_Organiser.pdf": "1f700881499554772a259aaf4e75e439d5c093ad7343f312ed56bf6528249b91",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P1_Pupil_Resources.pdf": "36c7f23fd85e55027a722aa07c1a71cf3a58bd0a80aaa71a45098613661b9d63",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P1_Slides.pptx": "2cf542ea2ce8566d12d0fc168a161994ccb8eed4064e98bde83795f421f72c7b",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P1_Staff_Answers.pdf": "5fa4e8ea61987eadb5c20a13298eb3625451f080142de76a2154451a5ef8e3a6",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P1_TA_Brief.pdf": "8909036e3d87c6aca7253e91f3c592210933c77dd39ccb1acf1732f89119cab3",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P1_Teacher_and_Cover_Plan.docx": "6f7ef25171f5cff0840b4f56531a5e316de6fdb27af56e3c7e204bf497267dae",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P1_Teacher_and_Cover_Plan.pdf": "ef73f1b9715f1519af7101fb326f9159dbcc69947dce4338c14a2947b5f41a37",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P1_Tier_Pack_Standard.pdf": "0e72b4753417ff6baa1dfa9bb9657f614fad583f4a41d0d981f76a5ab8c9a075",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P1_Tier_Pack_Stretch.pdf": "9788c3357ccc593ec3c32a5fd335d4e568800be00f1651065e91c06fc7390904",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P1_Tier_Pack_Supported.pdf": "fc0326243761f172a6e4d222e956dc85051d93f7fb2d7102a775cc3679a352e4",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P1_Word_Page.pdf": "bb41ae1b5894f8cf92c56572a8bce9c5cfd7aecd198de1ece8814058fdf47aec",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P2_Editable_Pack.docx": "b8c2b1614f65464c90d55d28f182a53559e8f8ff9fd134c51130e687e167b816",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P2_Knowledge_Organiser.pdf": "bc9cddefa441adf0e708c038125a04aeed6963c3315b3b1972216e4bbabebf92",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P2_Pupil_Resources.pdf": "48ed15e497a6b8542359adf7dd90092fb238dbd298ee4eb18043adb0c48bbfb7",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P2_Slides.pptx": "678a63203480d4c2af0a70af32866200cb22b46b36b46686f657d8e568fcdf04",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P2_Staff_Answers.pdf": "d842a73b75cc3e1f5c3e4499b874636c0889afffcee01127c88af6b5776d1559",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P2_TA_Brief.pdf": "7143a0859a41c53f3789222191b0605e80563dfcad500164e65537e1c3a0b5c6",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P2_Teacher_and_Cover_Plan.docx": "bcb780c29cd76e831f62349c5120b713bf4684a3ce35fa5db182828d58052433",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P2_Teacher_and_Cover_Plan.pdf": "3fa3ed5f002da9d35daa910da631960c6b9990f65f33808edec16c8a97546dfd",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P2_Tier_Pack_Standard.pdf": "147ef28cae075823c7247a0eb316401960879ca6100ce7a6eacfb271c21a2f4c",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P2_Tier_Pack_Stretch.pdf": "cc8befe82a009bbea580b176b7b015c0f6461c7d07545a70984c9c326998c0a7",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P2_Tier_Pack_Supported.pdf": "f6a9d6c2a5901fac590108f933730ebb7cddadba7b8668d59c5e54f9d97b5978",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W01/ART_BUILD_A1_W01_P2_Word_Page.pdf": "8367cb3d3f4a48272be26512f137080ee03301c462056706b1beb73d8f2688f9",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P1_Editable_Pack.docx": "82d8a72daf1ae0fb1f228c129e24ff630603315cc730f74af2dcc4efcb9ce031",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P1_Knowledge_Organiser.pdf": "00fc6c9e5b2d9f573f12dddd7cbf8d18f182ca98571fe7b72262b20b0a51a092",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P1_Pupil_Resources.pdf": "1d6b00af1e46374c1e4457f649a57dd8a56e53e35fa8a7a96dfa775ac2a7ba20",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P1_Slides.pptx": "2ef65e795c6945f51d2c9a22bb43455f32ab4241f8513b6a4ec5184ab11676cb",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P1_Staff_Answers.pdf": "0f0c0c7df3ea7ad808676e3fef28901fc113056b42a67760fe14fbc790a69d2e",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P1_TA_Brief.pdf": "0af9f5f201123db8d470f60aa74f2cd79a08e5013b281ecbd36ef63bf8661995",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P1_Teacher_and_Cover_Plan.docx": "3d660c332893ce26af7c855213100e6593c4d1d85634752ec2239229c0753aa1",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P1_Teacher_and_Cover_Plan.pdf": "f1d9ac128f06b521842647b0211cfef628e438e9dfa34efef1ec614c2dd15522",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P1_Tier_Pack_Standard.pdf": "d6360f0a7788496f754df39d312960b03bf3e1d282bb6a4a23a0e45e0096a0f2",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P1_Tier_Pack_Stretch.pdf": "ff403b0dc084876f308fc4705422049970b0cd7fa3529620c0069dc4689682bf",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P1_Tier_Pack_Supported.pdf": "0875bef764dd2dbb9a2c1506ce86dc6896633db1a71e186a5150d14d1a8965b9",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P1_Word_Page.pdf": "18fbadb050a0eaa7e1e309ec9343b8d076d5141089170e2bd994bb83d926e782",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P2_Editable_Pack.docx": "11e11cbfc9df692368cbf77535c041c3a63d994117dbade5a8a47c7c36393633",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P2_Knowledge_Organiser.pdf": "e3bf6f5ff6cc2e40fe3d94d29ade8d863845a6296e1977eb2831c10444e49895",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P2_Pupil_Resources.pdf": "ad255a4d70a904345492a323d5355f0fab067dc135c92041d1370921e2c17476",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P2_Slides.pptx": "96ff611a7975191a03a6ad4e30755bf79cde36e772a8e30f7fd580352312f1a4",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P2_Staff_Answers.pdf": "8b5c4a269155c079f5f09b7e7913a0f264575f60efa6d0573238d5d30a789df6",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P2_TA_Brief.pdf": "1f8d2d7e89992c90f3ed1c9ac43b20cfdef2ec851a481643af4a148f205e1b28",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P2_Teacher_and_Cover_Plan.docx": "4a3d7853c05e76416d6c4adb13086783ce08809650405f1843c89b70b95e979c",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P2_Teacher_and_Cover_Plan.pdf": "9e9c36a4180b44e41ce8424bf8c93ecc692c7b79e33415a56b2e55df5f6ec19c",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P2_Tier_Pack_Standard.pdf": "5d3d33474d0f91018346e5bcf668d29b15a70d9b7c9a04910dfddd1b48171496",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P2_Tier_Pack_Stretch.pdf": "80f4eacac12bfda9ee0b474775bd2b2d4f3bf8ce2b3c8ae35f2601a4e56be1c9",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P2_Tier_Pack_Supported.pdf": "31e60158280ff1de4fbf5524975c41b9cbd27776235bcaac9df940221d61da98",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W02/ART_BUILD_A1_W02_P2_Word_Page.pdf": "8198be6a6db2507a80aae1e569e91ded6b19504bb097efd55821fb4fedc004a0",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P1_Editable_Pack.docx": "cb34f801238d6e111d36d92e7702c10b8af1d5283be195ad36af17949ffb6a0f",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P1_Knowledge_Organiser.pdf": "83461a2dab5bf8e38336c089ba44b6aee3750c40e75bc0f599583efaa6657966",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P1_Pupil_Resources.pdf": "fc313725f66a0162fd627f3c13e75567db52eaac4b2de855798c8bb5231c93a5",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P1_Slides.pptx": "052ea509d0e88d7ebbf28711dade1696e99b3da53346990f45df28f157e25474",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P1_Staff_Answers.pdf": "4f94f4bf541116a5213dd7ab0ef2ccf218a46253edd28d5eb720b1f617e74a1b",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P1_TA_Brief.pdf": "e72a29621aa74631fe6f0193a4873d34a802e81aa77103b4c5916d33904cf9a1",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P1_Teacher_and_Cover_Plan.docx": "acf9e8f03c71ea177ee9aefbd81e03124bdac9c1106a16aec37d1b3e97075531",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P1_Teacher_and_Cover_Plan.pdf": "ad37ca4c97c35ee1f66b7d8e8523539e2d6a70d40d942ef5c0fbf38bd56c4512",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P1_Tier_Pack_Standard.pdf": "d90fa73c7732d3971ee249f05d5f5be517ba49cb1dd209d79fcb4285a4d60d72",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P1_Tier_Pack_Stretch.pdf": "f4ed90f8be4152c3abdc2b90241fefac89753bfd0f7f5e505ae8ac592e61e093",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P1_Tier_Pack_Supported.pdf": "b5f46be1e71d5d4f94bc22a2612dd4174a615617f67a3bb1820b171c122a0788",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P1_Word_Page.pdf": "8393b41a6681a74af4f81a63361ab50a63e78e6b4200abc5fe9aba790fef73d3",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P2_Editable_Pack.docx": "afd8222a430782ef9d4380b09720089172e967dfd1d5fd89a1af521118027aca",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P2_Knowledge_Organiser.pdf": "5667bc0ed944de465a94c09cee7bae1e91ea37e2e5d8741e786b406ea118f2cb",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P2_Pupil_Resources.pdf": "fd865f957c4f74e8de8565f7ad9e89f2ee533521c9c6002d17f5d09298bdb062",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P2_Slides.pptx": "14d473605bf11814cff1bfe5ac9618b80e2b1735d3f46f7fed92e55f74781ecd",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P2_Staff_Answers.pdf": "6536783520b5d570cb448692afc7787bbc005f7da80a247c0c8532d25e072634",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P2_TA_Brief.pdf": "2e2a99052b9e1346d1bf021d97e63930c87816877a2f4643052c95bc1326ecc2",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P2_Teacher_and_Cover_Plan.docx": "47c2cb1ce211b25f4af8988e2f838afc6c881ba95eb3a5855f22bb3ba6fa8fcb",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P2_Teacher_and_Cover_Plan.pdf": "014bd1cbb86af7d19ae532ab6e45141ae9979574330627921a19431ab41ff016",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P2_Tier_Pack_Standard.pdf": "c0da7b3595cbf166cfc4cdf747cb994691af73f39440040f68cdf6f1878ebf19",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P2_Tier_Pack_Stretch.pdf": "368d6bf0e498bd30157a450e26f06d0c7eb5a5570c8e3506735a3efbb74f7288",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P2_Tier_Pack_Supported.pdf": "cdd870b2061e6261b79b938887ec8bed1ddd68e39b7b0df381a3c5dffc463083",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W03/ART_BUILD_A1_W03_P2_Word_Page.pdf": "0b2811483bad8a43698c06d6794231fda78288b431a24af345df2e13f6494312",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P1_Editable_Pack.docx": "b446670a50d2a2eb53a9a1bdd53268853eb204ea4026a68799e14c8f96b8fe48",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P1_Knowledge_Organiser.pdf": "b88f418198f9eb17b2e5dfc9f366c1170b0c038ea0bafa4f0832659482ff44dd",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P1_Pupil_Resources.pdf": "8ea0c63b7df7f3a1a8d38206d2203ffda8c416f4b94434d2f399af45de610916",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P1_Slides.pptx": "c310396f554082e479cb9203606a83f7f4ce620a60fc1c42649775114bc57d93",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P1_Staff_Answers.pdf": "41a7f560a0c01e9e3b3fee17a737b18a2e6336814dfdd647d416a52f6229b0f3",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P1_TA_Brief.pdf": "284e8e8974033de5dd2fed01ddef77dd992ddd2de14b35d2892df9b32e41ea5d",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P1_Teacher_and_Cover_Plan.docx": "94f98d13ac84d4cb534e0c0e64b0f91600bcdc53a6a52b2fcb2767cc85959754",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P1_Teacher_and_Cover_Plan.pdf": "83e904ddba2dcf25564f733649c43d27515ff4f3a386c4d16d73c569cc786104",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P1_Tier_Pack_Standard.pdf": "929046ee1937c0e6015399d3462a9990fbe140a8fbc9903b5165a6eedc6aae10",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P1_Tier_Pack_Stretch.pdf": "94a4a79834f05f4e74956eda5e8512937b060af85472f6ba3872b80f6fd0fa70",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P1_Tier_Pack_Supported.pdf": "96eef7e8fc4d5ee041ff561a62aa11d5890196bac0d2cec38cbe3c92f3261a4c",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P1_Word_Page.pdf": "9278897901c715c2ee56579104c8b0fd24b8a9c9843d565fb3bc165190096c71",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P2_Editable_Pack.docx": "e33f485d032ac70b1ab562337a2968c9fe3353c3a107d3e2e541eec5849c4d8f",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P2_Knowledge_Organiser.pdf": "f3f061ded794c7dc2fbda4714dced1545248ce29a78b18abc1c72c1772bf5f3e",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P2_Pupil_Resources.pdf": "ef28b7b08aee5d6585e982adcd6be6667ea70f7b4681056ff1a93557fdf3b3b0",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P2_Slides.pptx": "5e87aa1cf57342f0b0720f4a0b9d08753f58dffda444d0e583ee495f6bc34a31",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P2_Staff_Answers.pdf": "fcf01a01a0d75b88e96685a47bab91a56d45d22760e7cf7e715556e49f846330",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P2_TA_Brief.pdf": "2bae0a3ccab0c350f547dfbd86cb7e115c8fadabb3346b0c74eb0428dc73042c",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P2_Teacher_and_Cover_Plan.docx": "b65e365333db00262da92cc66993e35d7b3a04187635739dfef79c68650644c1",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P2_Teacher_and_Cover_Plan.pdf": "35e3b84b8d01c4c8262ab53071af8594df0ee4127ad6daaed8b5ae555bd31ffd",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P2_Tier_Pack_Standard.pdf": "cb00875bf74bc944331f20bd5ee9356a6db2baebaeeac40f7d49490732a6f566",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P2_Tier_Pack_Stretch.pdf": "b1e7f43ecd18930989b5d4d303b13fb5cbcd19c819ca9a26c252289deb29e0d0",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P2_Tier_Pack_Supported.pdf": "c5e4dbba1f12e190001b0b51780a893ae5ac5117aa8730ec775a0b4c5f11ced4",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W04/ART_BUILD_A1_W04_P2_Word_Page.pdf": "669ff823e92ddeaf58ba405131d155560ed84388359cbdb98b6a4d50630bacf8",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P1_Editable_Pack.docx": "8c35e6a888c8510900deabda13884c2dd2c7810802a222e240760693b8aa5a36",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P1_Knowledge_Organiser.pdf": "12eb2e63c3da03e61c333881548c361ab907365d83c346ac62df69f112bec82e",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P1_Pupil_Resources.pdf": "671594fe271dad7d2d2cdd94983363d33608942ed87a691e726118bc27f46cd3",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P1_Slides.pptx": "c81c2b4f9ab869cd782f88861dca71c719822a0ede198b7268349714cb95d42a",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P1_Staff_Answers.pdf": "d6a64cde06dfaeaa8a02253517318dc330792b348b46ddac5e3612d8f4c3539c",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P1_TA_Brief.pdf": "96916bd6d4ebdfed61a9b85bc06a7a86623e60c483b434056ca6ddd83ccec569",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P1_Teacher_and_Cover_Plan.docx": "768af5d8ccbbf38b4d2116986c7f4a37304cad5cad100cbcfdecf1e37f984e12",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P1_Teacher_and_Cover_Plan.pdf": "232a066b16ed1c027e00b957f4c9aa14bd895ca91ca9da165c0771c754eb1294",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P1_Tier_Pack_Standard.pdf": "29f7c229f245b9e6565682aa15b5a4d2c2c36404c4cb1ee49b26ce165cdf6929",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P1_Tier_Pack_Stretch.pdf": "a80e778de06554e81130142c71363b2171428702954ce058362bb91d8f4f67d3",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P1_Tier_Pack_Supported.pdf": "02be7731bbe4e44037379e884d9952e43e408a3d8b4eb8fcb28cba9fffd3a65b",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P1_Word_Page.pdf": "3ba639fea7c0b4560d8b30c156db59de273d0cfdd20fd7d1403539aaec1592a9",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P2_Editable_Pack.docx": "51904e3e41a7dde7fe5cf0a92a7be3037526d9247c00f3fec2e80ab86e6a90e7",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P2_Knowledge_Organiser.pdf": "c13815ab968bda7fd520220a0ad7eae180af56ec4a44c6673557ae635df8af70",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P2_Pupil_Resources.pdf": "fa2be6ce11549bf3fb97daf18055962d8a922351402801e1fdbc112e2a3bd199",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P2_Slides.pptx": "f57404bec0b9caf0be31f76187329f56b7c1da6f12853dc730cd78cbca3151da",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P2_Staff_Answers.pdf": "53d4b660aed13b244c7087a3fe425b17b72d4bc7b892015c38ede477d49c9d1a",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P2_TA_Brief.pdf": "46bd00c1e85b9c05af27ca998cdb2b37b7b115f3e96870a650d346b3b6858138",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P2_Teacher_and_Cover_Plan.docx": "b58b33efaca7415c514126314a7ae2fc1d698ee2453f4b20ecf65a72a23d340b",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P2_Teacher_and_Cover_Plan.pdf": "4179cbcc366de65f2b852391b1e082027aa2bf09ad19b91bb8b9bf1971a8a8f0",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P2_Tier_Pack_Standard.pdf": "e97a7d0c092f21a23eaae08b99586462dfa9db0eeae1661bd853f32b91fe053c",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P2_Tier_Pack_Stretch.pdf": "f18971c1738590c8e9af575511442247dd7b47a90deddc93eae737f16158dce7",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P2_Tier_Pack_Supported.pdf": "d08398870a23cef0ade11bfaac9f85b0869828c4a812420d02cd612e68a3f3d9",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W05/ART_BUILD_A1_W05_P2_Word_Page.pdf": "3ec74bf953fcdfdafd69d8cbb27d8b5a483cf6cf8aaf3347656b6e99431d4623",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P1_Editable_Pack.docx": "90df7f8506026c6ecca94ccae1c7f46021a1422543a89d063f498be64f6ebabc",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P1_Knowledge_Organiser.pdf": "9ecffc70a54d0a3ea9eec69fa0011084933dcb556ea7caf7eaf815c2b34704f9",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P1_Pupil_Resources.pdf": "15a4b1b1ad4604545f8241629b09878b28123049acb3c4926a25fb5cb9cd59af",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P1_Slides.pptx": "c614d90c8ac8534f2957a26b873d22af342687d1d9b28ca68426bb43b7b455d8",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P1_Staff_Answers.pdf": "9ed5613b90dc6a385ea023357ada5db356f6b5c411d4de80b73dea8ab873586a",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P1_TA_Brief.pdf": "64c7dc36994ae004c8a441a17e8381b433dac2be8b02deea3dbd8a890e4658da",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P1_Teacher_and_Cover_Plan.docx": "74a83c0d60ffa722c22a7846c69201249576ad4f873cc2787f4d9d8e0acd92d8",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P1_Teacher_and_Cover_Plan.pdf": "6add0c7bc24ac46f7d65c6cb9cae032a64a3fbed362c86f5e058e161a148f5d2",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P1_Tier_Pack_Standard.pdf": "64f90ce73d057780f179e4223fdfa5dc8301646481877089a17d3a4d61a77443",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P1_Tier_Pack_Stretch.pdf": "7fd922de644491bbea4053d079bd03a8cadb5275d9a649a82886a4c3faa89b1f",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P1_Tier_Pack_Supported.pdf": "fc36afbccab74e784fb6dd5d006ae87abd77a5d6d76e9fc967f37bdffa986fac",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P1_Word_Page.pdf": "bbf89116944eecc688e94a876c7400ce2fabeee41be5d86f011cd9f708e6d22e",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P2_Editable_Pack.docx": "af85aa58102a4b829c577282623f3744a2f90c2191694f7790ffddb0d414dedd",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P2_Knowledge_Organiser.pdf": "494e715961082d33f2007a13634def22ecdd0a3a5a3d3b64346dbd577751527a",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P2_Pupil_Resources.pdf": "ada123782b02e4f47e16f51ae45232a58d3a5d242802e4f20efb56597e18aae1",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P2_Slides.pptx": "2cac0835828bf8832e8aff9ac5cb18d78ce60bb5f4593a65dd6a6483798ced2d",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P2_Staff_Answers.pdf": "1d5c283cf92b204caba54a64d8a5b925fb4dbf86533f8d43e3aed91eec4896fa",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P2_TA_Brief.pdf": "b81eda978c72d80578da01dc654c6d89880b2d9bc92ccd895144aa16d591e7f0",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P2_Teacher_and_Cover_Plan.docx": "acf257f5221ccc67e5fbe3cf7a4494012e4c0d658201efb9897c4c3ed5a15c2c",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P2_Teacher_and_Cover_Plan.pdf": "d96f4686d0643ba1b6e304afe0ba222fa85fd05c3ac39c18c1ce4e7f566f7e51",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P2_Tier_Pack_Standard.pdf": "3859d1c6a02836d78b48b5a4debcf38d9ca585ddb6a058e0d55bd330586edfbd",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P2_Tier_Pack_Stretch.pdf": "80e99fb12efffe5a7c192f240e4d9d9fe061572e6b51d67401f09ec5e2393342",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P2_Tier_Pack_Supported.pdf": "67f5a65faaa5571acfa8dd9ab1c49c0fac81bc00cda3fa5a4e5c35c7beec3835",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W06/ART_BUILD_A1_W06_P2_Word_Page.pdf": "3343d91e1d8d93db8d448d687679206009d74bce9acd1d26c00f3d76acd0a2a8",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P1_Editable_Pack.docx": "ab7003785009ce2f9b0967856eda94fa8890ff7e49102dfa6159dcd1ded66ffd",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P1_Knowledge_Organiser.pdf": "b9467fe0bc3707d3e1dd366cef5dd10dee8027de2ccb5c66ef240438eb7249d6",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P1_Pupil_Resources.pdf": "926de86f4b0a844f726b794486c7e74452c2a011f0d06af557c402ccd016fddc",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P1_Slides.pptx": "01426360d0a71f619ec3ccad2ee9ebc3051ada5a5590d0561102fa6ed6332ba7",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P1_Staff_Answers.pdf": "3cb948034a9040c3ee579c937870e9c7d4660e42cbe6ab89c909112d9e6debba",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P1_TA_Brief.pdf": "98a5cd07b378584b9647831fd2bafb6451898e474de4f02604159810e29a631e",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P1_Teacher_and_Cover_Plan.docx": "f6c016418031a52fb0a8c4d71ae45816c46b5989fe2965661e23471ff361c2c8",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P1_Teacher_and_Cover_Plan.pdf": "dd774e671fa810e7d1655aa2bbb4c60d21f4c09ba3244156e86900dc1a76dcf8",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P1_Tier_Pack_Standard.pdf": "15ab8e543a81697839077fd6a1214767d4641915bbf999c6ec9b1e7d8024c4a4",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P1_Tier_Pack_Stretch.pdf": "7b7e8797dc3e5a0bf704ce448397bfa8b37ae40209795af1215cee136ff4bfa9",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P1_Tier_Pack_Supported.pdf": "ab27142d446bdf88ca7804011f8b30ed239239b6750afa50344ab6ed9b646bc0",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P1_Word_Page.pdf": "ee397dee30e81d567bac8da12bbff815a9c60d30b0f39b264be0c5e0f18fce44",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P2_Editable_Pack.docx": "6ed7c0d0d9aedcf1b60632a58cff66b7a12ae5eb877fa27bd677a8db005a80a8",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P2_Knowledge_Organiser.pdf": "64ec2be2a6af20bd1f7f2167bbc7e83d3c46b47317beca5a1e14242e509aadaf",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P2_Pupil_Resources.pdf": "24c0f00077df9743e56879003a1bcaef0755fca66cfced7335f766d169ed25d6",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P2_Slides.pptx": "6b808825f6fc7036116c21314b6cd3f0096f3ac631d81b05695246ca1334b87f",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P2_Staff_Answers.pdf": "7984880f00c454cd43ead71c52dca497632bc2d1bab05fc343c1d3f57236ba77",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P2_TA_Brief.pdf": "a20f5b4ef6fc114436882056b7e0b9e9c28fc1c1f5187a11a28581017df60bb2",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P2_Teacher_and_Cover_Plan.docx": "8f85ff2deb6d070103b823b29214a0e5df09eb23f0b7c7b6c40f1c3c9786ecbb",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P2_Teacher_and_Cover_Plan.pdf": "e68c787ef738e8675000ac2bb650b216c05e3e42bce187579f4a85ca1ec51564",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P2_Tier_Pack_Standard.pdf": "9f2843464b62cb9a410905f366a361052cbf62293011e34d8126917d0cdb86d4",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P2_Tier_Pack_Stretch.pdf": "fdb5bcea64b6a35ad17a624d005b5500f3ab6fe4da786af1edcc519ba538711e",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P2_Tier_Pack_Supported.pdf": "db3f10f7ab67f97f6d0fad4a9302f0fd59366805e41c7e898b61ee263b8aa697",
        "Art/Build/Autumn_1_2026-27/ART_BUILD_A1_W07/ART_BUILD_A1_W07_P2_Word_Page.pdf": "52b8b45b8aeb7ff920a779bd1dd79f393a0a8425762ea243aba8928b7ad11a3c",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P1_Editable_Pack.docx": "ad5f24874b5a879b81fa516e074728362a654d64b20bbd365c1ba42580a9f4d2",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P1_Knowledge_Organiser.pdf": "dbaa8b4c1a17d84c1d3b53d99f7e06ae3ea23071ef559bb02eeb775947f1cb7b",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P1_Pupil_Resources.pdf": "ca4daf5305f2cd7cabdcfadd9bfa2aa32bdfc72dfdd1c9bc7d288f724775d1b5",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P1_Slides.pptx": "98ac28d45aeef4c337ec8d81b92cfe5eb9c2821d3bd76cdb942cf04a9bf9cefb",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P1_Staff_Answers.pdf": "5b9a4efa1d4549f7181be3fcdb66b0439d6778e84f96cf5ec425423524836da4",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P1_TA_Brief.pdf": "38dcb01bbcb125b8aa7cbdd48a4b65b673c4282d5c33b1e7c0a16aafb375372d",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P1_Teacher_and_Cover_Plan.docx": "ca101f1878e886057bdc38745804cb05ee491984dcc17366bd43644c742c5ba6",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P1_Teacher_and_Cover_Plan.pdf": "53cb2b0c65958c28c4725b00a7c7c0e478259a12b8bfe4496d788181e244890e",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P1_Tier_Pack_Standard.pdf": "fc4f74c4198b8114b3d0b0dd98fa2ea84c25ee45cbd8562ef2345f736bd8e9c6",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P1_Tier_Pack_Stretch.pdf": "a1b898d4af2ad2f4273cd17d5dca96d723f07a1a5fceb151facc7343c6732688",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P1_Tier_Pack_Supported.pdf": "31051128958031c50d9780237c8a53b65007cfdf693e43dfbc579234387a4108",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P1_Word_Page.pdf": "952230cdca55a8c506c8c543993b796f320e2a08f61766a62710418ce2d962da",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P2_Editable_Pack.docx": "642a517db618a341afc9c0c6cfdab7b7b68f5444fed6449771990cb512605950",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P2_Knowledge_Organiser.pdf": "4ad108dd2c29b60797021f7f3895083bac5fb73f3a12f3f81f33d618e41d6940",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P2_Pupil_Resources.pdf": "2b849ec2af5edfc5b209c4cd2a4453635347fb3605cf4682bd852b19c8d96add",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P2_Slides.pptx": "84af8e0dd8f3a8a3ff38f488b56edf8a6414273da3c2451e85841c150bf22745",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P2_Staff_Answers.pdf": "7e2ac2a844e5e863acc784e2d241b18e044e11e6e4b76c5e085b6f0f59e8c733",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P2_TA_Brief.pdf": "8bd0420d2ca564d750242cc4eebb6e7e47b008d1d2c36625a725d20a8b1d6752",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P2_Teacher_and_Cover_Plan.docx": "1e5290658795cf2f4988b6ca5588dabc20ce4854c8ebc38eec46ff15f755fce7",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P2_Teacher_and_Cover_Plan.pdf": "b0130c6bc134b635cb6654f3e3ba56f40f38e38f5ed303d1f5928f7f022dd921",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P2_Tier_Pack_Standard.pdf": "e8c6b8a7e45088e02b8a843c508216409542f63c652a8dd67cc2c545068c36e6",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P2_Tier_Pack_Stretch.pdf": "105ae2f36e16ed4073fef7b6961bfb57e0aca3b70b80cebaea4f88a7b4977340",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P2_Tier_Pack_Supported.pdf": "8ed16b5e26e7c5fd7d7ccf455e4b40ee12064143759f0f91d8a96c62b856e582",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W01/ART_GROW_A1_W01_P2_Word_Page.pdf": "55ee8d4c815557b16f2828e07272d4155fd006054b6e7de90a11cf15adba567c",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P1_Editable_Pack.docx": "8c8fa0ab45fd88dbb5ced2653ebc9e1dd54b92cb3f6a8b694982c884c4f92a86",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P1_Knowledge_Organiser.pdf": "4790053ef8d9178db797074592f5302e5fa51d16c3403acfaa3b62e8c64bfd52",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P1_Pupil_Resources.pdf": "50f1ba2d57f50a5ac39d2ae34b660c3009999a3144228fac7b56bbac4f6c561a",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P1_Slides.pptx": "e8b75f550b39ba18f80978b288a4126e8b457ba32e79d4f6fb7c95ca8b257a5e",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P1_Staff_Answers.pdf": "e2c0c6affa61e981fa29e7aaf8777aced681d99b9125fdc6e5c3321841dd2804",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P1_TA_Brief.pdf": "0f124ec65aaf54b2f2b58edaccfc41d5015ae57a8b1e69a91d5efd5738d8fb44",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P1_Teacher_and_Cover_Plan.docx": "14961e99267efcfb5eb37ca2e6d3d8684ca9b3c7448111a257e10611947156df",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P1_Teacher_and_Cover_Plan.pdf": "d4dbe8d950aa37cbfe30417e75792904d87bb77906026d7da85e3056e2dc0067",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P1_Tier_Pack_Standard.pdf": "d78510b19ed21e7d3867444c84a52e05af7d42d2e3d2949895afe463ac37b6c0",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P1_Tier_Pack_Stretch.pdf": "ade87f8eaad2a55383faa08fa9f0dc3ddd09d60a975af6b15d0b191f598633c9",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P1_Tier_Pack_Supported.pdf": "b113fcc8341cad8df449e9b7709a37608f659bb45b08ec688a224655ef6fe3b6",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P1_Word_Page.pdf": "a9c21010db3ae7d83926348c864555f304b2fff81833e50e6ba2889e8273c346",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P2_Editable_Pack.docx": "8b349111d9afc0bc75e5b85c34fdb7e253e70cdb636e5529090226e24e3dae8e",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P2_Knowledge_Organiser.pdf": "9e4051779bb8357ee08eb89cd79618576b4531fec20c9a38c7592267163e1ed3",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P2_Pupil_Resources.pdf": "5116afc5b00b97a1e70921367deb2e9d00a19e8282aa2f12764dd73f66388263",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P2_Slides.pptx": "ca90b13f93ffbe9b00a0b044bb760a1951c6bda53b9787d163472fbd95fbf9e7",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P2_Staff_Answers.pdf": "64dcfd7aa100b16831a9c16022a5a9bb8477fadd8b5481a8a800672bb839edd1",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P2_TA_Brief.pdf": "7371e72c272978df737a6816599fc5b801a7f5f49b1916f833d33b4732a6ca50",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P2_Teacher_and_Cover_Plan.docx": "8cc739706fb093fdc796dff60bde87dd583479f6d79de89e56a9be54904e33d2",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P2_Teacher_and_Cover_Plan.pdf": "57ff96e9f5b9ae7e014d611da8ef2af4ac69fbec421c6ef98a7616f8469049be",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P2_Tier_Pack_Standard.pdf": "96b825358b43cfdf757abc2c2968cd32bebe8977c1d71296360315e83c1e62e9",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P2_Tier_Pack_Stretch.pdf": "ee329dab32ca5fb428a0dbf0e4bd0642774a16b0cd396a2c953fe3a2791c5f92",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P2_Tier_Pack_Supported.pdf": "975f2296cbc805a55c7f97e7043cc937ede16f9df93b0c9edff08ed46e3cc466",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W02/ART_GROW_A1_W02_P2_Word_Page.pdf": "9b9a5f5260c4a712441fd60be12c425ff933231df7f4719f393e66696a2c0246",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P1_Editable_Pack.docx": "bc88d54fd89a1545f2c4a1e131c722aebd03ecdb04a1b89f93cea78e72bc95a2",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P1_Knowledge_Organiser.pdf": "b64bb517d991e18f8e388fd970e1a90fbbee48ec6ba900353895b0ec0a9090f9",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P1_Pupil_Resources.pdf": "ec532cef87ff99dbcefe505790da81c4ee8f7713bf3c281e4502ad4eea846d30",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P1_Slides.pptx": "6c77a7ddc678f317af8d878cd588b7a4b20d574b59fc45ea50fea4e3acca232e",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P1_Staff_Answers.pdf": "82f3c71436e1b2eec7980eb8ceff5c2db78d24a980c37941e5d0b04080ef887b",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P1_TA_Brief.pdf": "a642c53bc36ea4e676c32d000d59c0f2a5a192026b2834a3ef0c654ce17edc45",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P1_Teacher_and_Cover_Plan.docx": "48dceb4e61ceb8b7d165bb51d3104b36d4e4929a462bf0e33eb9d11cfbb863eb",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P1_Teacher_and_Cover_Plan.pdf": "bf054cf1e8b806ff0e9498d9933ed2ca5ce0f45456511c1f2afe9b48d167b23e",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P1_Tier_Pack_Standard.pdf": "bbc8dec009c310e705c439e0b36a9f66dcd10c10d4a74780988fcc4812ec1dd2",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P1_Tier_Pack_Stretch.pdf": "2e4317b2ba8ab876b9108ca216f55fca5c87544f682373fcd487196277663989",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P1_Tier_Pack_Supported.pdf": "93406a30f971a48162023c532af28942150d1c8c93673bd553f4f06dcee9a215",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P1_Word_Page.pdf": "37cd9f7bd4f742a8fc06c66c3d0c702030ca93ccac7dc77c6e434e43011f1998",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P2_Editable_Pack.docx": "80cc1da2c13e9ad7cf17e370da5af8636a5442509b97e53bb113cefa3dc300f6",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P2_Knowledge_Organiser.pdf": "4ca1634fc7fad7bae6df825fe190d0d1ce6695226f1b2f8530d60fdd97b8f8c0",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P2_Pupil_Resources.pdf": "b320c949ebf95ffbfdca43b74c33fd1ccd12e59c63d7006b0d6d93d54d81ef78",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P2_Slides.pptx": "a0d9c698c6b391399136bb3c2191293fe49329a888f3a327ad8a845a97efee8e",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P2_Staff_Answers.pdf": "e434593e4fe0d72fa047d27696a852b4e30584ac00bb2a48279a432bf0604942",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P2_TA_Brief.pdf": "0fd6dc942dcb11d12894d8073572dc5a3a930ee03ab17caf570734facba2404a",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P2_Teacher_and_Cover_Plan.docx": "6e6f93d46a3fcce527ddd11149d175bed1e42d8750ee3d50a1baf9da497d708a",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P2_Teacher_and_Cover_Plan.pdf": "17d69f332bee5160e0beb404d99ab93c345904a000aacf41e59b1f54d7dd42ba",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P2_Tier_Pack_Standard.pdf": "d81faa4c1eea41eee324e82b0acfb9e384cd8c5d16fab05315592a4a418fa097",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P2_Tier_Pack_Stretch.pdf": "508a7d4db9daedf7dd1bd320babcbfbb0c9c26c608fd2501c5be2e9ba801f363",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P2_Tier_Pack_Supported.pdf": "f1be548f531f47f2e9ac2d11e37c255652287605a52c913deafe401cf4eac1a9",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W03/ART_GROW_A1_W03_P2_Word_Page.pdf": "c66153b16eb41aee5200cefc93d52ece2d63968e18367e917c5aa7a893bd58be",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P1_Editable_Pack.docx": "38932a3108606ec09b051d4965b366a74e64c896e7807f06eee450fdd45c3f10",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P1_Knowledge_Organiser.pdf": "141a48f17a548b3be51e3f93b1d8dae7713679071ab14180a2b21b3ca9dbb97f",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P1_Pupil_Resources.pdf": "1833b7bf82f89cd4a2291ae3f2777daeabe08b8024b8064817b40af999f8af41",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P1_Slides.pptx": "37e723db2bdc244bf17fa8b73a378886ff4a0dcc89620091eb01a4a95ce6c5d2",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P1_Staff_Answers.pdf": "c4d820e2694d91d841d610d919fa2e05894f978b907d116022ac99f3184fa3fd",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P1_TA_Brief.pdf": "ccdf8e88a76b9d681bbd9dd7d18663d2a2079ea12abe353d7016fee11ffd8172",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P1_Teacher_and_Cover_Plan.docx": "fd313969787d3fb4fada529277edf275b4cc21664ce28b3cc458b52368727287",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P1_Teacher_and_Cover_Plan.pdf": "1215e25c96cd2ce9bcb9e47a5834dd62e49faf33a67b0692becf7ae9a69f559c",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P1_Tier_Pack_Standard.pdf": "d09a6c37effe894c50291de142402ae9d1aa2421adcef039ba64958cba2b5c50",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P1_Tier_Pack_Stretch.pdf": "fd08a45e6dbae3efbd71fd4be044078ab3d25b1af81d94add51731c1d7e105cf",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P1_Tier_Pack_Supported.pdf": "08c547473fd86aac0f3a150547244f48e8c84ec6ca578ed531c062ae5aa9da4b",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P1_Word_Page.pdf": "228e0cf154d8fd9b797ade086cab72d11923ef23dd239c64c3c47c9c04ba6e4e",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P2_Editable_Pack.docx": "af038891b466fa13cb0e5f1964b837f66eaafe6e2f4779e59e39bb3b0e064204",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P2_Knowledge_Organiser.pdf": "aa01f6d7bf127ebeba91d5ad4ce00e0c8a909784067933d4023c9087491efb3e",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P2_Pupil_Resources.pdf": "0487063fca0a0e516355a09e4882e71ed0720967d0982696767da1a2c8094558",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P2_Slides.pptx": "162c0070a3d9874388b30fe377e414d575366bb4586aa6025c4e12d1c6a0cbc3",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P2_Staff_Answers.pdf": "efd1ca7d205769cd15de106e70a464e016ffa55550da79b3bfce60c96b3c2add",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P2_TA_Brief.pdf": "15f0831abc70c13e10e8dc1af10b67ad17a274505deeff36f053ef07f041e9d3",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P2_Teacher_and_Cover_Plan.docx": "6ad8bca262ec6624f064422661c7b836ef8117a36993881016df897bc33c88c9",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P2_Teacher_and_Cover_Plan.pdf": "07de1eea9fb2275eca1587a33b21cdd2a461dc2975a4858b792cff0890a67c94",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P2_Tier_Pack_Standard.pdf": "8eb62d5959cc4a1302f824739cefdac8f3e8796472e5c08e52118643a0ab8c98",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P2_Tier_Pack_Stretch.pdf": "f43fc2219679f3064c4e50aacbd285fa4e0002388bfe25fb4c64e44f3dcc0981",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P2_Tier_Pack_Supported.pdf": "c6935a37eadff6eae8d9bc48a1f0dfe715a568406d0be5a4eaee0d2c2c048033",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W04/ART_GROW_A1_W04_P2_Word_Page.pdf": "c589d791137957b748b4c4d96727043f4ebfbce774d318634c220829ef157c48",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P1_Editable_Pack.docx": "dc09b474d78879f0ed05b57340176e069ca10cfd117c7a0ee909ee978446ced2",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P1_Knowledge_Organiser.pdf": "fd6cad9f7a6f63f8b3fe16f9321b6a2e9f69c2c13f05ecf3ac7d1779b1760717",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P1_Pupil_Resources.pdf": "fb4b2a4ff9c9e83e436b504e5de60f92ce291145d2b15d87a941542154828890",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P1_Slides.pptx": "051f5ee79e9426e43dfc8ba629f50de3c5c8ba0e19f4f8bf38bc802ac0b339ea",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P1_Staff_Answers.pdf": "27775f42e28f95d9a05238a7f7f1737d04a124f5fd86e49b970855fc1bd1fc31",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P1_TA_Brief.pdf": "75d6b96a46a3e1a608b5e8c01b5ad7c9d64737f885fc6c11e1646efbef64f4fd",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P1_Teacher_and_Cover_Plan.docx": "888aec1d14062151dd832b89e12a40edd0541cd521cc540710edcde8f49d436f",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P1_Teacher_and_Cover_Plan.pdf": "4e3d74583d88c979f9d30d0491efab054285f951d06a1bbbcb5c3e7a2c50db6b",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P1_Tier_Pack_Standard.pdf": "0fde81027fece49274360f8d64fb3b57b3850ee2d916d56de941a44917d6b19f",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P1_Tier_Pack_Stretch.pdf": "f43a84e65b35f29ed32720e13e2ba086e2793e39f4bd7d75170732dd2ee1c788",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P1_Tier_Pack_Supported.pdf": "179b296530a03e427cb1f93819b05d4eab8e5b42fa1bd8b40f384e99c8482a20",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P1_Word_Page.pdf": "0110e6077ea9a61843c8834115ffa1b8674a7285bec157257b9e907489ac0ee0",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P2_Editable_Pack.docx": "e12f30bf8c0043dfc922c8d64c2858b6068e5402df9e05d646c8bcad0c29c4d4",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P2_Knowledge_Organiser.pdf": "5c7fb25882755a6859470e5c6fd299884c816a85a24bb118c3ad77d99340108f",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P2_Pupil_Resources.pdf": "03f5466fefe2e2d5e23ba31aa268773a3b5392ed701f38ced8efa0833662cc2f",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P2_Slides.pptx": "8d14316afa8a566f99f7b3f6521f1badd75d375061b615bcba0435874d8bfeed",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P2_Staff_Answers.pdf": "567c2fa37dbc2293ab8ac8b9c2c81e42a48232edde6c3160675529a1ad36b2f6",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P2_TA_Brief.pdf": "e8ceb296b419dc11cac4bbaba8afd0eec4a8823dc2f7ee6d0ba57e6830815ba7",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P2_Teacher_and_Cover_Plan.docx": "0f8990691d6ead0e7e89411199fb6a18ae9b692d1f5e80897eecd613fcd54e06",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P2_Teacher_and_Cover_Plan.pdf": "17b3bc7cbf6d2edd4ddf0269684f7cc2e136d92cfac14144de22fa775314dc42",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P2_Tier_Pack_Standard.pdf": "c45f872639d3d0bbd2d48ddac5cebceaec5a93b029eaee18cec09f1c7130c670",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P2_Tier_Pack_Stretch.pdf": "448cc8a1507cef4f6bcb996fd93ce6ebf3c9501162f7f4329707863297eda685",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P2_Tier_Pack_Supported.pdf": "a84bbdccc9de492b551ca77a1a30792dc941a0d83b6a48253ff309313c3587e3",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W05/ART_GROW_A1_W05_P2_Word_Page.pdf": "0599ac9606ceae78e2bad760176783aef645937be1231bfea58e524f37e34416",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P1_Editable_Pack.docx": "b24e2583173ec1f8f871d0fd238706ffba73ecd11e5b657c03180f0202fb9ea3",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P1_Knowledge_Organiser.pdf": "ef8c4702ae07fd2b070f0b1b2dd8bdd33fc058f0b47fea5ef75351d0466e1792",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P1_Pupil_Resources.pdf": "db7f677a8254dc3fd9652e5ba85c1d4deffb269aa2f8348db6b56fb2304611eb",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P1_Slides.pptx": "e6842a984e042936d073446ba2bdc1fa4a512b0129c0757c8d65c3a8d5020f86",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P1_Staff_Answers.pdf": "0d3df3e0242069dcf14c46f920ded07d87b893cfe82ee287040a2c7728720b88",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P1_TA_Brief.pdf": "ec889a0b012e1e1c3b8ed1dfba5cfec43a49b8d00b1e5d2e3302122c7a94b968",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P1_Teacher_and_Cover_Plan.docx": "e7716f574c308548b577e51787e4e796bbcc5fd4b6597865ddeccb6a5a3de34d",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P1_Teacher_and_Cover_Plan.pdf": "d45669876fd0a1dcafa9ad2bc1f6c17ae9eaea03794aa84f12e502b8e7a93972",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P1_Tier_Pack_Standard.pdf": "5159bb19a3d08ef5fec88a5dc1e10d7e364f95600400754db40456f7cf4e8636",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P1_Tier_Pack_Stretch.pdf": "80325fe1ac30c03e795c6889859e5451f2daba1cc997f34b0fd25e8e41175c61",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P1_Tier_Pack_Supported.pdf": "b9c3022b8246096b905239cdba6d79894aa7f840178a8e3766c9a4a59cc7b111",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P1_Word_Page.pdf": "22922fbe81ac9e3387d6403b7ec26c9882f90ff4aee2ceef0b735069b6c48ce6",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P2_Editable_Pack.docx": "e616f45401a63059ae31ad4ee757783641c4dab0118a8c1cb7ace0c6f2828f71",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P2_Knowledge_Organiser.pdf": "fd0c6a3dd33f700ca47c5665f3bd2863de1fd8bdfe5826d177148416653d466f",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P2_Pupil_Resources.pdf": "656ad193c6b9d8b5c84da2fa4f77b39937e064426170b3de71a6db6037aa680f",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P2_Slides.pptx": "bf2be32dbbb7cf7676e4b8396d5f720eca7199698d6376ba035bb891726a6e52",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P2_Staff_Answers.pdf": "901b54c12e14d31d9d052564a09c040538bfdf465e6960a8e603910424970c25",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P2_TA_Brief.pdf": "d7598f4cb7b3a38799e10e7d7c29ddce06240acc1f418d16d0aa5f5c8f917605",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P2_Teacher_and_Cover_Plan.docx": "2036c699934304f81b82f6dc02d45992e823916477a0b8881f44fdbd48183546",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P2_Teacher_and_Cover_Plan.pdf": "b98a689794a21a11d4607080a2f8f4239266aaa5d48be024ddafdf496d04a5ef",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P2_Tier_Pack_Standard.pdf": "d45c0427d9bb571bc359edeb0cd33be6102963ecc2eb43ab6cddc25e7a6318a3",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P2_Tier_Pack_Stretch.pdf": "cc38d08cc39df3a6ce2bbce85fd41d41552bb026cb8b5db72c9495ac8b86998a",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P2_Tier_Pack_Supported.pdf": "ba0d9690ea8aa8f8cfbef82054c94198fd33fbf6bf1de1a8aa4b89dd1cae375c",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W06/ART_GROW_A1_W06_P2_Word_Page.pdf": "51e329d56d5a9963597c94666720f8b47aaa40d36acfde1b6152292e45e9a170",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P1_Editable_Pack.docx": "faff7cdce28c234e66b3eab2bdc805c02efae102070356e48ae7b9027783f93e",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P1_Knowledge_Organiser.pdf": "6876ff68092b8fb34aea4a065c139518e21236a8a9622243e30ae1a11b5a979a",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P1_Pupil_Resources.pdf": "062eb206ed2444dae8808092393fb9ef45a687b1aa2af2e08c36390a25b38b14",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P1_Slides.pptx": "f35a69779e4e8d99449d56c85305da46c375b49c7f88c815884af10acbf01a5b",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P1_Staff_Answers.pdf": "5469c437db2b18c0aadd8d0dab62d1c3c14dfa56737f7c2c33a3696641b1c130",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P1_TA_Brief.pdf": "c787bbe14c73cd19225719cf092704b6e894a0af2ab501276d51c28ef5d1c505",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P1_Teacher_and_Cover_Plan.docx": "8ed53b6f02aa13da2c2823c8ee4996b0fd4429ed8f4a9b49816b8d2438ae6be5",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P1_Teacher_and_Cover_Plan.pdf": "0d6e872d984832e8d2d53449177f6b94e7e7c8d9df962b6cd5ce6b0c8720acf0",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P1_Tier_Pack_Standard.pdf": "55e6f9e8fdf10b5c5956f15bd56edb3cdc2930a4eb5d075bd0e5fcd00354766a",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P1_Tier_Pack_Stretch.pdf": "740048b8392bd37c3e5748f0e3be9aa192a2289473783b1f0236d7a6de518a13",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P1_Tier_Pack_Supported.pdf": "ff59b9fe0177704b0c0c9a2c00f742d781ae9c7aca33e23c69a0d6a5905c0ef8",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P1_Word_Page.pdf": "307c6559d2e2e0e8ddc5f70c879a42535c783c4addbfddf37915f5f7a315bcf6",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P2_Editable_Pack.docx": "85cb0bf2715f929cde94d56354834b6a70b17bc9881096a5bcc3b7731a8f9ee0",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P2_Knowledge_Organiser.pdf": "16671843976eb67923bbc42f68bced7b5713fd8cf259269e9f71387fad603bc8",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P2_Pupil_Resources.pdf": "55a6df6e7f1c9cd76198bf888e548917ce34f1e41fe98dc873e4a0428e268c15",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P2_Slides.pptx": "a1c6c7ae595be6d536fb458d9fa7ca873f3b46249e087bcbefab5d1082d0f323",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P2_Staff_Answers.pdf": "0819a35e731c07c82a1323be5d3a4c9d290c48501495fdcf87ee602e12a03769",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P2_TA_Brief.pdf": "1140bd23d6c7daa667a7f4122b8cb9eab7b965abb91eb245a15df9d7bbc44eec",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P2_Teacher_and_Cover_Plan.docx": "4d1413d7cce711ac8da033fde73f7f15fcb5ff0d2bb597ef013272c83c710368",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P2_Teacher_and_Cover_Plan.pdf": "e5343c0f6b5ee6f4201d1467393767b6a670a6c35ca818f56cfcf0288ab16ee1",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P2_Tier_Pack_Standard.pdf": "d91e9529b47d3be70fc876fa4c0aa138d801b662454019f52b51f51ba5781af2",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P2_Tier_Pack_Stretch.pdf": "9b6a219d9958a70c2e80b7b5d607369f03d6be5221fe9e446f236ae39574f8fa",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P2_Tier_Pack_Supported.pdf": "fac2d2522c0e2befac7b3be72a4f2c5e864e8630ad6930bf7e9297065b318693",
        "Art/Grow/Autumn_1_2026-27/ART_GROW_A1_W07/ART_GROW_A1_W07_P2_Word_Page.pdf": "7a1dc0126cb69b7f7e0729df0498d35d0e16cc5ab95665afa3272af2a39d54e0",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P1_Editable_Pack.docx": "92a821f1efb305746b0ae487648e6a42954d6e100fe53ba65cd786a15e9d47e6",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P1_Knowledge_Organiser.pdf": "24f4168320ed6debe178295a842430f8b830df1e9e89178d1fcbd35b809ed807",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P1_Pupil_Resources.pdf": "6a47926cb2e2d07342fd1a0ff590e34d2fc43ff9f53d36a55612985310a2e64a",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P1_Slides.pptx": "4f90791b30dd14c27135dcaaf55396875d972285e439de5c3c6fa821547ef942",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P1_Staff_Answers.pdf": "1b0fc16881d8d2f062d75d8093fd79b048d4d02df15578ad414e30c8128437f9",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P1_TA_Brief.pdf": "0f95d22b233c82c447a84040a2c26ff40035d747df0fe81472738a5c876aa393",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P1_Teacher_and_Cover_Plan.docx": "0652b8c4eda2e3bee7548e1aac8e021fb7d5950584814dc9c7bab4e9eb1b9e75",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P1_Teacher_and_Cover_Plan.pdf": "ba1b5da2a454c918c722efd6288232659f6900e8b41831f14c829206cff8e74e",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P1_Tier_Pack_Standard.pdf": "411e2899b73421c96d47d96020dd507c7eff583b3ec8d43815e7b75e8d6a8fb9",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P1_Tier_Pack_Stretch.pdf": "33c0e081aafcefc2133cfaddd9b225e9f72dd1e96c164ebdf762230d2f0045ea",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P1_Tier_Pack_Supported.pdf": "ad9b40d38068cdb7ca1390c610083ce11c4498416825b7c82361a644deebd35d",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P1_Word_Page.pdf": "ba21199e34d98ff9cb3060fb931ed4ec5fe4dd1908f009bfa514886fb2583c94",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P2_Editable_Pack.docx": "f769a97aa02bbd6641513e978ee2a2a746c14b2db5b6dce972d08f9584238b9e",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P2_Knowledge_Organiser.pdf": "6c349b7c64655e8c36cbd6cabe07e58695bf26aa396327a96482b19f506ea9cc",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P2_Pupil_Resources.pdf": "468e33b77e186784b786e808edf78720ba954d77648ca039696b83e25812ccaa",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P2_Slides.pptx": "93e3697a7cfd9c90899f0038e9b449fe3aed2caa32f97b7c604e2d499d8b57f1",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P2_Staff_Answers.pdf": "05a13be235d1f12ad812fbbcfc2ccfc7534411c347e8335cabe708a7dfe56642",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P2_TA_Brief.pdf": "2556aa5865fa794e249c86b135ac0fa2f2f7653319d100698d03a3119d7c7615",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P2_Teacher_and_Cover_Plan.docx": "e78143fafebe3789104fe1cde2ec7a465737c1fa9c41be6b5cee1acf38d83a42",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P2_Teacher_and_Cover_Plan.pdf": "f329ba103e0c4c19ddb0138bdb3c7f4e61a0d79776b2f20068714fe7879bc246",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P2_Tier_Pack_Standard.pdf": "faa375a3a1b08e60ae82d8d1cfc30905f1e2fa975fcf1f3728eabfeef4dd4a92",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P2_Tier_Pack_Stretch.pdf": "3355adfefcf1cc7e72bbf888748366cdc9e02a7630b107a136352bd143125fd3",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P2_Tier_Pack_Supported.pdf": "2f60ef242735d15cd2e4cd65f6faafef037d18c52711b3c753da1dcebb3afb20",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W01/ART_LAUNCH_A1_W01_P2_Word_Page.pdf": "f824d17ecb19972a497536967a07e32dbb9e5a77028f67ff6aa2ef3320a6ec34",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P1_Editable_Pack.docx": "8eeb594f7fb9f6290dd74fa8e23d2bc4193f2423a8b235dc25f4cced31d91041",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P1_Knowledge_Organiser.pdf": "2b09698bdc73f8863a3486c9fecc18e70cfe680b98072912a4544eb2034a489e",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P1_Pupil_Resources.pdf": "8e1b7bf56bd92cf4c485ecf4dfe33f150786e3977ddb1072cb33e94153f1a2b3",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P1_Slides.pptx": "a2ec13a4c0a44ba60ce1c9696ab7b70ce7a80705bc79a1e24e42a7b893cb42c6",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P1_Staff_Answers.pdf": "a3ba86d205725de2f66c9c95cd110b4cabdbff43775a85352eaec4436609b6ad",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P1_TA_Brief.pdf": "a254627661ca3f0e019fda538fa0782325b49fdb65ffdec558300a70d1538208",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P1_Teacher_and_Cover_Plan.docx": "60bc143473e79c12e6d99e912b2016f745bc31ec5143485b6521def2872bbe17",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P1_Teacher_and_Cover_Plan.pdf": "516595fdc8dcf2313d08612a6bfaba80ce7843724883dbb778289e5b97d1baee",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P1_Tier_Pack_Standard.pdf": "167b51bbc1d144e679aad29005faf1ff74c9a168358bc4159c21dda5533001c3",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P1_Tier_Pack_Stretch.pdf": "95a9b5eaaa2630b7b247eb3cb33bbe3e5b7c334006761a0b2497b05ebbf92367",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P1_Tier_Pack_Supported.pdf": "39b96578882bc4bd0f08aeb42dc8b47738309c62f02914bc5fd75cccc4e072c5",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P1_Word_Page.pdf": "3ebf165aed56b32d0fb7cf89d220f9fc337f63137e77b9951bae0a6ba00e1e5f",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P2_Editable_Pack.docx": "3947e1e25fb1521d7d87081eabfbe6436af65f4e093a7e0c3e29b1ef5f654c53",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P2_Knowledge_Organiser.pdf": "d4405f025723958643a4ba3d7fe702352d7dc920e395ab1b048b44c4285c0efe",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P2_Pupil_Resources.pdf": "7ccbef86359206a65e132958bc2bd9d99a1427ebbb74bc176039d1575a708e08",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P2_Slides.pptx": "4e138f1e0002a8b6a8a80ebe6c0e206b1d30989d9c9fdb19b463957b1f88ca7f",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P2_Staff_Answers.pdf": "dbf851aebe79abc3cbd6d0233b5d57c7bfbeea0d1dfe0c4d1513ea9e60c50c44",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P2_TA_Brief.pdf": "89554c6111b2814b468e39865767d8d7b73c2f694e7b467e12a083b65abd556f",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P2_Teacher_and_Cover_Plan.docx": "bf5b80452401c3afd6a20ceb092e2239540a6c613174d1d4dc2aab1bf943caf4",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P2_Teacher_and_Cover_Plan.pdf": "76526f170356354ef85af573f3b1247d18388eb77e557215e8ff6313b5630f87",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P2_Tier_Pack_Standard.pdf": "9cd116beb7003cab3dea6389ae1654220e44946523994f4ff37c1a8b5b6e0d23",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P2_Tier_Pack_Stretch.pdf": "9f6b9c25ac9c1a124f29bfa3beff4d5e2a1177d470e45bed7f4639b61bab1b72",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P2_Tier_Pack_Supported.pdf": "4275a6291ee747812809f0ea4dca9a0d979a4967bd8f3ad27550fd616d3d04c3",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W02/ART_LAUNCH_A1_W02_P2_Word_Page.pdf": "3cbdba01a938e31f999ef7dfc1ba77a19e47ae044572694c6f419d895a1a167a",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P1_Editable_Pack.docx": "ec8c441dcd3e91c8ec0aa85a4c9ba02e326f31bb5947130d0bd3d4b4ee1e7937",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P1_Knowledge_Organiser.pdf": "3d29ea0eb77c070b07aa66cbd67792b80bcb191c332ed1d681fff3b252f61934",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P1_Pupil_Resources.pdf": "75c980951340085a6eb71fe6a463ad98733f69cfdc4294f60612b156784bee18",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P1_Slides.pptx": "2dd797c5e1c9173786852f0d731fd51112b2850efedc316db176bd8cdeda3e2d",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P1_Staff_Answers.pdf": "88bf5152644b695ff4ef76ef9f328b099977185216d0a851ab3755dcd783b1dc",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P1_TA_Brief.pdf": "c219729ff448934e51edf79af692134cbc28e8990d3ea22eed4c0384b0fcc95f",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P1_Teacher_and_Cover_Plan.docx": "5abf7a4204ac5d0aaaebdd6f4c11b3b671aaeaba3eadf5d0242abab6d26dbe63",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P1_Teacher_and_Cover_Plan.pdf": "79a11387120c83ad4b6f493d349ba5f7ff39abaa3331298c537ab530d828a639",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P1_Tier_Pack_Standard.pdf": "93356976d7401f7454bad4d119a71ff95b50371b4580b4945581155fd7d4619a",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P1_Tier_Pack_Stretch.pdf": "4610a91390336e83c4039b25cd78117d33615d9b7cb12fe4bfbcd4a40fe0d705",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P1_Tier_Pack_Supported.pdf": "c80c1e4af2c12ac74727dc8d99d9c27e3fdd8ba10e4cd398db2264dddffc0330",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P1_Word_Page.pdf": "cff22a624a9fb5ce58c116beb71cf1a5447a05adfc9f37dd9fe31bf6d9afc587",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P2_Editable_Pack.docx": "b5582edbcb1b4bf80994c4898146e0ee7979a504fdd72da30eafa7e53598c399",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P2_Knowledge_Organiser.pdf": "31e965842d6fa28242f3ad41d6da4f14295c8a40251a16778e3a80564cfe4bd4",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P2_Pupil_Resources.pdf": "98cfb10c6c6ced2cfef89cf9c26f211970dae3843f5394b78d621ca3cef60fe5",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P2_Slides.pptx": "bca4da97795cbffd254646e9b03087912e92edee179afc91d903f9bbbc3fccdb",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P2_Staff_Answers.pdf": "cbb9f139eb32f58c25f0bb847b9d1523eb850f36fa74a4b27cfc4fd7d0e00738",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P2_TA_Brief.pdf": "c2b5aff163b801067ca57d6282e94a22644702e20b09a1da4d119cfb8bda3c64",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P2_Teacher_and_Cover_Plan.docx": "b388e11218aa40d585f9567fb1bf91fd0da89a7eae9fa68d5bb8812cca6feeed",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P2_Teacher_and_Cover_Plan.pdf": "445c2127ba004d20845cc900f5cec6ea628a56b2f873cccdfb0c1fd9dbb21832",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P2_Tier_Pack_Standard.pdf": "160c2b48cf583dddb7ed88a283f4b56b5badf3152a836de2399fc4bffe731a91",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P2_Tier_Pack_Stretch.pdf": "df2df71952e65557e50bd829045a16c2d51b1f0df7f0e00843983a5f2b9b2f5f",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P2_Tier_Pack_Supported.pdf": "9d2875eaf4a975cb8bb6169ae28a2a062ed2d7077ba86698c239ffed0e33865d",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W03/ART_LAUNCH_A1_W03_P2_Word_Page.pdf": "202cce70c72ca24017098b3810153c63e7200ae91d64ce50534120001d7b2042",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P1_Editable_Pack.docx": "c2d4b706660e40fa5c5679718b2e18a202277a06249ccc69d2a6a88cb79ed8aa",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P1_Knowledge_Organiser.pdf": "003b92cec71e21cf14b16db7778291e17bc526d83d4589f2a7dc55c2ac6b6f17",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P1_Pupil_Resources.pdf": "206f55cc904fe1cb9ba45bce62cb19560873b0af035c43c3976b3ae7ca5e6b75",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P1_Slides.pptx": "be6d706a2931e85bcf323181784c02dee5d8352c89d6217a50f38e872af8e486",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P1_Staff_Answers.pdf": "910224f5033ee75a41823b001a1e483f27d0884d8a4c556f21aaf81f7422488b",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P1_TA_Brief.pdf": "fa94d2fb9aebfe0e51182c556279142ca5fc1f3e6bdfc7405a6912f07dcba5f0",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P1_Teacher_and_Cover_Plan.docx": "c4728e569d0e680b3c6a6983d2f8226ea22762c70aa5bb945db319f26b6f8830",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P1_Teacher_and_Cover_Plan.pdf": "28eccf1da3f47da96811684ab2fd5594a6b5a98c4aa085b72da7d625534d7268",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P1_Tier_Pack_Standard.pdf": "34953d75a6227ab5f8fb9bed0f223fac5cc7e3b423c3021355891db1b105d40b",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P1_Tier_Pack_Stretch.pdf": "394482027822c0410bb53f0b71a1cf5f01ac2ea2d1debdebb51b06826b1ad117",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P1_Tier_Pack_Supported.pdf": "e776faf3a9c2ea98222ae1f64a8361c6eb27e07dcb7fce4648937250dae8221a",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P1_Word_Page.pdf": "4626c98ae68729fa2a19fbef21a17dc168d9c9e9e6ba2a650202e08385af3270",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P2_Editable_Pack.docx": "ade57205724500ddd59c5777f81db5d64b6b994755e72dc04158e4f073d41096",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P2_Knowledge_Organiser.pdf": "c199ab236b355065885779839b44f006645f2998486b15f4b955f6ba86973782",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P2_Pupil_Resources.pdf": "ae56a439658f5016b9e5a1e546f090994a8432e97ffcd2a06b619c12825122f7",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P2_Slides.pptx": "74796a22815a1edb67a346ef8029c8180091e217d803b41178f0aa64ff37bd39",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P2_Staff_Answers.pdf": "fe367dd4262abeadab84bfd303151868f2da4b4338fdf2c226247fc71fe5a5a9",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P2_TA_Brief.pdf": "e0e35b3ea146a7f058a3ac1d397b6e3257ee0fd4f55c9ac0bb95e7a84e7e5beb",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P2_Teacher_and_Cover_Plan.docx": "22b0e9f195c2921d2dc81fc47c0191f7a8d8c9efd398d90914458acba05e555e",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P2_Teacher_and_Cover_Plan.pdf": "39410d65263bee60b501f3d8e006408bc5d52d5d1de76500ee0d36c0c5ee5161",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P2_Tier_Pack_Standard.pdf": "6d10c665935d6505abbb04666b8a1ef45524af0bc3213ad9d3de60d6eeb73a9d",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P2_Tier_Pack_Stretch.pdf": "b694eb81545cc7bade232bc3e9142c41c5d1429bf239878813d9073adc47e5ff",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P2_Tier_Pack_Supported.pdf": "c5a8b4b33393b06c878306af03ec86272d2b56e19821b437c03ff9971049d7a2",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W04/ART_LAUNCH_A1_W04_P2_Word_Page.pdf": "9f802985451920be9db10a3546b58a68cc2549e31673c299cea3a409086d551b",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P1_Editable_Pack.docx": "d38a2ce82ef507056f39ec6b9ef76c8fc1828b7a7f12ffe7560e0ac75cef9693",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P1_Knowledge_Organiser.pdf": "d8c7e05605308285c3ba91b43a8330253ef21e5a905391322337a5228bf35cc7",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P1_Pupil_Resources.pdf": "2005e76de0e79f344842c6d1417fdb489a31ff42d1b4cd36522148a1831c399a",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P1_Slides.pptx": "530b00673c0ad5077920a6549f83c19353d1001c246ca8e25e626179e02515b1",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P1_Staff_Answers.pdf": "02d23d9765dc66f6be9043e3ec590de72617539d7ac5708b0570288feb33afbd",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P1_TA_Brief.pdf": "481834e6a318aa8bb4e234bfb757a96bc95d32cd1e09cacd7af92f4c54bcdeb3",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P1_Teacher_and_Cover_Plan.docx": "299552a0beb6938650b55e3472851c642bc25722938c672260a802d57b5352f4",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P1_Teacher_and_Cover_Plan.pdf": "0329e7e02047615dc494d3957afe285cb9ffb9115b9efee1ae6886d9409371b5",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P1_Tier_Pack_Standard.pdf": "beca66ba863d578b10e164309c5223e6193c1c4b5f80a08689dcc4977ef92b99",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P1_Tier_Pack_Stretch.pdf": "9deeb82c4dae506544989165da09d6fa40db8038559850ed442a1dcd52c0b9ac",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P1_Tier_Pack_Supported.pdf": "e8045361189563ef8a9a0dcc0576944e47cf4766ded2e0e7aac301774572540f",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P1_Word_Page.pdf": "c8a9032716d173c2a9072e7423080095d24d1f711370df5ce785cb29a9e27fd3",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P2_Editable_Pack.docx": "fd5899a504d9dc4968fa052abf3ff008066a6a1c5d2dae38cf881e62c71ae240",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P2_Knowledge_Organiser.pdf": "e2d15f417c50caedd4b72fe299ea29587dbd777ba9a21babbbcd35f84e49555f",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P2_Pupil_Resources.pdf": "ca57d08e8c38bc3a0634a42aff6c6191be09177daf0b5a0c953a633d2bbb7137",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P2_Slides.pptx": "6e9bacb387dbb7aeca50a1ae1a621376bfbd3120b42af524f20c56180cd91a90",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P2_Staff_Answers.pdf": "f072941e5e905616d701ed4f33fcf2acd6480ee060b7c24284aec7646218eaa0",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P2_TA_Brief.pdf": "04fa0c219e22a72ddf0dbbe4713bab40d3eebfbd502c95d2cde5c0e46809f651",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P2_Teacher_and_Cover_Plan.docx": "36c898669fb51b435b5386252659acd5cb69a0356412c82349d41f328223b223",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P2_Teacher_and_Cover_Plan.pdf": "7e6ec7b5fd53696953ec2b5cb98590f3ae7d1c4777a78219198dc31b52c36825",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P2_Tier_Pack_Standard.pdf": "5b36de370c96622fd075a8b2be223a7b4ab2fb637b5f95d6cbb167a51e263cc5",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P2_Tier_Pack_Stretch.pdf": "437c74b7e7bee19e0c0ef47026b55ae223f0a86087d985f35cd43cb1916b67aa",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P2_Tier_Pack_Supported.pdf": "aaa3fdae6b416a08fd2dd64c07385d60c56acab2a8894e63848514c37a07852b",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W05/ART_LAUNCH_A1_W05_P2_Word_Page.pdf": "78a7ff2f24e25cfcd9167c50c0447f9a1a148c5eca9a4da7e4a6a2846a4a165b",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P1_Editable_Pack.docx": "c5a8cee956b7868579744fed5df73a905b6d0e9b50cc3d1268651f91d0e74796",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P1_Knowledge_Organiser.pdf": "07dd56cc3d0772eb7cdd512c98b00c9dcd588c9f222adac37ea13dc3e262adf8",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P1_Pupil_Resources.pdf": "e34525f5a8905768f12368f8403971d609af33c1ad29e84dbad6ef21a0e0ec13",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P1_Slides.pptx": "9687c3b723caf7d4dc1275959c5685e0fc893897a2914e02bfcec7b8e6455603",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P1_Staff_Answers.pdf": "6f7f9b86e6ddcfeaca834ce22f1f6599cc05b9233f2d9e826f626e792916d5cb",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P1_TA_Brief.pdf": "0d7695891fc5837df664d9d24efbf2337bf1d7d74a20428e4342aae43f3b345b",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P1_Teacher_and_Cover_Plan.docx": "34fae99c9bd193521269fdcbb9dd6c0a8f85ba5135406d3244422fd3846f1265",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P1_Teacher_and_Cover_Plan.pdf": "0a60f271c42aa312de7cc12757fd31ca663b43a8a0fdbc9775ec821a77b7c6c9",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P1_Tier_Pack_Standard.pdf": "9c21df8ba235f18d8e62a31e48c0a766b9382ef13e28489517b5b7aff043b826",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P1_Tier_Pack_Stretch.pdf": "795365536f76528a7026528834c99f5e06a24d4ee77bbc7d864683a76d4c4bc2",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P1_Tier_Pack_Supported.pdf": "5e45b4f7e11d4040c5179e50e04199566033953bb8f6149ba14232a80dca8525",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P1_Word_Page.pdf": "76cf4b76ff502f4ce7078b60d70a0baac1b9a977979acd2616da0d19b069c26d",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P2_Editable_Pack.docx": "8bf8ea911e972049822ddede6e5ea46a07d8d109f519015b458f82e38b408311",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P2_Knowledge_Organiser.pdf": "77504b39008d21f82b45d62619709339c298e031b2de8d85f0a326fc110f6819",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P2_Pupil_Resources.pdf": "7016181f2d6bb1803c1679c0032ede6519a4ad5c7a4286041a6557485ddbbe51",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P2_Slides.pptx": "ab98bd9c26fffecbeb8b5de0212bd5eaef2f1710b678516dfcfd7fbb2f2b62b3",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P2_Staff_Answers.pdf": "70e4b7df7dc30630c6bfbefbdec0be6553992dfc45d408d908c94a307d0a70fb",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P2_TA_Brief.pdf": "13684d149f2fe6263b518250cd27ae975d26117b37641c90993d8a6071f4e839",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P2_Teacher_and_Cover_Plan.docx": "a34c4e9c27a647389e419278dd41336ce02fbd901281e3987ebf7a81c2d3cd4c",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P2_Teacher_and_Cover_Plan.pdf": "eb5f76be70f0c862e368f0e79dee191b41621d4d0a3fea45fefe0f1f5cd5d331",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P2_Tier_Pack_Standard.pdf": "af78697e4edc5a1fd8062de12c8577d24b7e435b7d7596e1c7ce54f705579274",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P2_Tier_Pack_Stretch.pdf": "eef854103ac4d331739fa48c04d4936fa75aa3500b2080d6585307042b3943d7",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P2_Tier_Pack_Supported.pdf": "6ef3c715cec4397357957313734824173fe343db4eee9cbc3cfe3211eddb69b6",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W06/ART_LAUNCH_A1_W06_P2_Word_Page.pdf": "75c70ce3f6e58e350ea72a438437c5c5c88ec36e8f2f90ca065d7ed276ff6a94",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P1_Editable_Pack.docx": "161314df5143b511880c74fd1f703d2d6ac05503c463fc915a58b03b79637e50",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P1_Knowledge_Organiser.pdf": "38b36bca5e6d20571ef4e6c40fc9eb1636b7b8649efbb8ec71b33f0935aeeb1e",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P1_Pupil_Resources.pdf": "5932196f36407c7adae6b431952fa3da0c9fbf4c40805cbdfeaaaa43570da1ba",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P1_Slides.pptx": "859bd8decffc1b17a60db8c05ce2cc7cfb2bb53398dba822e1c655050db36703",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P1_Staff_Answers.pdf": "62f5e8fbeedc6161d725a09bb22985187741646ae3a84fa70f2562d968f2a614",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P1_TA_Brief.pdf": "d238a06aa618f544b1559b4eda9edddede3706cf51b1685f9a54a6ced991820b",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P1_Teacher_and_Cover_Plan.docx": "9f8cfa7882a16e04dd4967106bf4dd9f69041ed00a7390904206f32765afa370",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P1_Teacher_and_Cover_Plan.pdf": "f74b23181c91030aac14bfc30020752f997559a19f7ce6a65347102da8e64184",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P1_Tier_Pack_Standard.pdf": "cc9307a4eba1abc6b33cf4bc94389849915118e3f33e251d6bbbcfad4804a80f",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P1_Tier_Pack_Stretch.pdf": "e08495227ce0f92a2529419f0b95d6d75dea3cca7d3bd5b100a8725bf59889cf",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P1_Tier_Pack_Supported.pdf": "e70b18539c0025f2a12d15e8e0ec658706e36ad151c3b0ed583f874655d5b132",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P1_Word_Page.pdf": "dd28fcbe894b89d7fbdbcebe2dd51fa052988c5d829ca82a399f8691d6726795",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P2_Editable_Pack.docx": "1657d6f28cd05d97c1d2ba605c071fbaf25ac70383346fd5350c57777aa70263",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P2_Knowledge_Organiser.pdf": "86458b0cae9019289427ba3ec01ececa8a8c37cfd106740fc0e785e018d2d402",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P2_Pupil_Resources.pdf": "4831b4d76b83366a8b4a6a0f2eb1c966d368e77eeaff244a4880b42cc26a4bc4",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P2_Slides.pptx": "b770cbb789ba1b10dcd51a753c9143cc5950e9c286ef0e2aefc9aa5ec7c9fcd3",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P2_Staff_Answers.pdf": "3027f40886a5222fb57bbad075e31e6e911bb54362180bdcf1181c2eef0c61cf",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P2_TA_Brief.pdf": "e0d9e800314e231105b8c79e31667f19ba2ccc11ad3e4eca0b7f330cf603c3fb",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P2_Teacher_and_Cover_Plan.docx": "e2f1cca4c90125ebb7d6137643956f7f706b97ddf8dfd4689043bf13ba0dd6c5",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P2_Teacher_and_Cover_Plan.pdf": "35656feec32bde126ec6f6b768fe9d996a11de0786863a294f7e88e9bc6478d3",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P2_Tier_Pack_Standard.pdf": "ab14fcd90912c501ac22645d5c9a4c761f3d2d49432897d521ee747653a70536",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P2_Tier_Pack_Stretch.pdf": "b2a0ba866ec37dbaffe74d9ef05853298d7178e54a40d5594efa722acc450945",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P2_Tier_Pack_Supported.pdf": "5e95b9fecc0387bc154fddbbfcdfd80b46214d9046392d8043708ad3dc868c83",
        "Art/Launch/Autumn_1_2026-27/ART_LAUNCH_A1_W07/ART_LAUNCH_A1_W07_P2_Word_Page.pdf": "8a32acd19b02662628e637fee4513d5ad5b0f64ad49921918e76e77905988c5d",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P1_Editable_Pack.docx": "a31dd739b84568f62d248aaf30483c083b8486f1e282ed7591a3a6ae71a04ecd",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P1_Knowledge_Organiser.pdf": "e3e913be88398a926264325e5478b1f431d60800e28c00698d422014acbf0655",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P1_Pupil_Resources.pdf": "04561500f2f3c993ff207f2096f26589354a9df6a84cdae0ce37ab005c7c7e47",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P1_Slides.pptx": "d2754887c16111339821bb29376038c00aa64ff169e00a9e5d5f4eb61f0b79bc",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P1_Staff_Answers.pdf": "8a4e1066742861cb17c6d68fd22e9e9f0b480c4047e3aa8ab33e716c51de1224",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P1_TA_Brief.pdf": "1501e6aed594cff463a7619c7183f66138e242ebcbe017ca345931500ea943a1",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P1_Teacher_and_Cover_Plan.docx": "b758a2a5491a06c32155c4b93072b242bd9d955a211b10b5c8665d7e82054118",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P1_Teacher_and_Cover_Plan.pdf": "5afbd176aa0af7836ec892b153595d79683714dba5f4b0f9dffd975eb4d90525",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P1_Tier_Pack_Aspire.pdf": "d110cfeeeb04e49fdbd886047b772fb1fabf521ffa6da46d502ff73cfa57c0b5",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P1_Tier_Pack_Independent.pdf": "493766e723f905651fbc030e2d4c47f584fcd78107985588ae9592e075363615",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P1_Tier_Pack_Supported.pdf": "c30b8af9692402d1066725ca00272aa90cec942d4857adf7c60d7c3bdd4eae0c",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P1_Word_Page.pdf": "75adc2859144e69450898f15e9519ea62921b34c7c9a654301152e701c154af8",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P2_Editable_Pack.docx": "f8053374952f44eb2ab68fb7385c1eb5d2b88110247c3d62eb807d491ec0ce5f",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P2_Knowledge_Organiser.pdf": "8b490094e5bab9ddf9c567dc7f828f669f952e8cdda4c4899a9c1830cebfd2c8",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P2_Pupil_Resources.pdf": "599f1a39a8214a97e1bcd9ad76b5dc8368416ab46b04d2ec16ddf1eebea0f9e7",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P2_Slides.pptx": "d973359cd6018963485b0f43473fd22cf6b7c853ee420bf7c9038c29801a3c23",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P2_Staff_Answers.pdf": "35c31853f5eab54cb5b30cac012b684b4c147326218380f749c36ed46d3c139a",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P2_TA_Brief.pdf": "e19f098e2d6639de8952c518090da9cdb0f73e29284c6b605500e253081efec9",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P2_Teacher_and_Cover_Plan.docx": "3afefa3db1010ead2ef712614645a3ec63759b699bf4c6dc55f16cfc64ab49da",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P2_Teacher_and_Cover_Plan.pdf": "3d3bc2e8668930d1778e8081a5960ec4c9d8c64007e2d21c9d9fd37e3c2a41e4",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P2_Tier_Pack_Aspire.pdf": "4de67c5cd50ffa044580dcf26f85c93e01761683b5f43e727cd76c01f09ad899",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P2_Tier_Pack_Independent.pdf": "9b66be994da75621a2b400f3f889424aa01c2d649298ad53c7f23e65129ca99d",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P2_Tier_Pack_Supported.pdf": "09058d3c0bbcc8cf5fc86258ca39c498d756bf6b3b9901318c55ddd3da1c27b6",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W03/SCI_BUILD_A1_W03_P2_Word_Page.pdf": "3d5355119a97e5d2a61a90672ad70b914b4f4a55eac4ddd557ccd60652bd146e",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P1_Editable_Pack.docx": "b91119d5fabcb71a141b7357187f5273dc372b2102a82f023e68ef3ab26ebe5b",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P1_Knowledge_Organiser.pdf": "8022dc214559b15b66881e7ae31181664d0b2ded11c45112525c7c93a28c88c1",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P1_Pupil_Resources.pdf": "2fba91b3a144984c788f9eef9b72ae6d195b4416d9b4bdb2d0d38d4d1cc162ac",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P1_Slides.pptx": "f907932c8313ee596f1505399b798b0bed8d22b219b92aca6624ab629fd9eb42",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P1_Staff_Answers.pdf": "996590a062faab51e8efc1c2fd166f038d6f5a2da3dbbdb05bed038a9757205a",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P1_TA_Brief.pdf": "e323f080d9eeb2cc8a7f70aeea3ca3d4f9e0c57e11983dda69a770e6fefbbf5f",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P1_Teacher_and_Cover_Plan.docx": "24a2a30e48ffc6bf26c1e4cde7e3c003aae7ee760db130405d9cf3d20bd513f5",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P1_Teacher_and_Cover_Plan.pdf": "8b3267b66f75afa27c219bbf732856e78aeab0fb85310f5609886a4c47dd1a04",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P1_Tier_Pack_Aspire.pdf": "8b69067fbfff75560cf17a2b581109c3725b9397f4e2f4f7be51a0bd591afb02",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P1_Tier_Pack_Independent.pdf": "5686ffc5e0a4aff674d9c056801cc7c9a7c79209833280bfe91e0821cb27f73b",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P1_Tier_Pack_Supported.pdf": "173f857466ffc7a140aeb365bd1febee0696a215ffdfac042d98ab3af6b5a656",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P1_Word_Page.pdf": "47e2d3c3db91e1ddca132314ab7f953f6a6652ea5699b05f0c9bda12c74f989f",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P2_Editable_Pack.docx": "ba9abb247f4a7fd350a15b94d5334b333ef292b4dda0b3b529cc5fd2cace42f8",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P2_Knowledge_Organiser.pdf": "b1f66f12bbc4397b0a5be1b0ddf3501298bf2ad07cb008779eab28190d98b565",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P2_Pupil_Resources.pdf": "584fe5da1382b1dfb2636112c631dbf0afa5ef52bb1798185728102e44a9b9c3",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P2_Slides.pptx": "b78011325b5527ec3ed1a66023746a7ddf57e0918a19f57e91846a2a7e5a902b",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P2_Staff_Answers.pdf": "cb0b77675d07c190db2233ad8799ff5ca5138c3cfb3da2ae754f09c1619f5793",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P2_TA_Brief.pdf": "cc9698e3345265adcbab674d851f7b4b7d1b8a52a3b0d4efee2e7b202abe4660",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P2_Teacher_and_Cover_Plan.docx": "283625b816cf8fa88a8389ca7774150a7351b8043e75a0ddc470829b546b1e5e",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P2_Teacher_and_Cover_Plan.pdf": "616891e0719779b39e9073de436ddb84db22ab9021ded0dd59680ab6c2eca835",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P2_Tier_Pack_Aspire.pdf": "a806ad0091f5b7439f6158f3347a994ac41cff2702a7e5b086c1fb50e4a1ae1f",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P2_Tier_Pack_Independent.pdf": "724b5897bcaf9d98d0737468b1e9608f7a7ccfdc03773f3f5c2281227dbd0c80",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P2_Tier_Pack_Supported.pdf": "ab2b609e94cb2e894f36b9de99a5ff8b2a547fda105bf5d4dd09861b50138d17",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W04/SCI_BUILD_A1_W04_P2_Word_Page.pdf": "ab6665acb9f83217a82ddf820be955e32d3d136d59c9f6ff388bdff47b719f26",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P1_Editable_Pack.docx": "b0bc8cf60e94372643f485610c409172ae2af10649ba5e884ab187a881204281",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P1_Knowledge_Organiser.pdf": "915ad1af6cd668708b899ee0a9354af1554daf18116fea5eb3b6c0325dac7f4b",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P1_Pupil_Resources.pdf": "f3610b966bc44525eb0b61661213ceab197392372ccc3c803d56c9e2ab529748",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P1_Slides.pptx": "66028bc1830269017df93443ecabc90b4a7ab4483483f93ace8a1903a6742c3d",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P1_Staff_Answers.pdf": "4d7bd12b1d4a335a09046a9919f2af94b0b6257affdde80cb243e0a95b366f13",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P1_TA_Brief.pdf": "35286dcb1a6d161c1f8dbfa3da77a0cfdff175325b443ac63206573ac8829fd6",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P1_Teacher_and_Cover_Plan.docx": "843a63e3bbfa5c77890b3770f75651f80135f9e5832689ed26c0162756c9fbd2",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P1_Teacher_and_Cover_Plan.pdf": "a5cb4d7f3b4a2109138646ab1f93a016b2267481f3520a32989057ab6abff15d",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P1_Tier_Pack_Aspire.pdf": "55fd955fab0645a6b299b0ec19b129e0ca96920b4d0a36116252d599b2454321",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P1_Tier_Pack_Independent.pdf": "e76f7bbd6fdae3dfde0d5ddc177c176b09e945bbb1e31363578256ebe23ea987",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P1_Tier_Pack_Supported.pdf": "a153ed6768f1b960cafaf0bf2092911c1dfec663c20c54fcee478f6c45b2e20a",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P1_Word_Page.pdf": "74affcd6c79ff629be3068edb12e6f41994a275efa3693af2c6b3ab9eaa346f8",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P2_Editable_Pack.docx": "f98131be71085de35b1342f2d56a0386eb6233bef141278c0c38e73a8f85f4e5",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P2_Knowledge_Organiser.pdf": "1855aaad218d4cf57b00edac01a55b431acc537c922ec1570767382b4c3bca3b",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P2_Pupil_Resources.pdf": "1b1fd1d1d8d0d0849d2c307007e5cb006981b7e8d3624b287b18bb41fa61b726",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P2_Slides.pptx": "b16f40111c68cecb492094fb05a97ffd5aa45c4e89eba314d8f5eadd4f12efa7",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P2_Staff_Answers.pdf": "c2a74bdad47399d9786d6298dfb348436fe99b13da7a033031f4f27df68511c9",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P2_TA_Brief.pdf": "e7b6f296ec260ba104fc216d5776b52bf0ee662838d76bb3489471b1f13152e4",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P2_Teacher_and_Cover_Plan.docx": "3844861faa40a07a5d6b7e21a9487013b8c63be1171dd89a26df2b3afc08b6da",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P2_Teacher_and_Cover_Plan.pdf": "6c50e0f04b0b91ebec7c2d45e850e2eac0f4bcd83ba15c042a9d32e1d17668ba",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P2_Tier_Pack_Aspire.pdf": "646dcad5500e44b700bd897cbf6f7d66a96f6ed750591abb1326d596808caee6",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P2_Tier_Pack_Independent.pdf": "07fb21c3bcdcfb03990465e2884fd872a4db8a2cd2dc2adbe152e748bd5d5e95",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P2_Tier_Pack_Supported.pdf": "b0af6e26aa54c490eedd67508a6b19ec77b17f983dd5b149454c819c739e7681",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W05/SCI_BUILD_A1_W05_P2_Word_Page.pdf": "910c399036112a4587395c3aadc7c38b25660a305dc7eb001cc6f798f814ae25",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P1_Editable_Pack.docx": "4137b66dba3a50719dab8564b6ac5860b44baf220303e240474018040d62dd8f",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P1_Knowledge_Organiser.pdf": "6547737a934f4ddc904eaa34d7ed7ca7b1027deed6f6311e131e419283301ca8",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P1_Pupil_Resources.pdf": "ad9439da86b1fc2ba896b4bc5a377736ed21209a7d8abf712b4f57b5f781b58d",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P1_Slides.pptx": "6e03c043dbbb9a408939238101f79ac8e3f0ae7a7df4a136fb00df98ce61f11e",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P1_Staff_Answers.pdf": "a355733336da518bbfae496e104e5be0c048ffac1105fcee3da348267cd8fc03",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P1_TA_Brief.pdf": "2764267d51a8c15b9cf266e538f8fc25fa770c7763e0128ce8010d0e1ee952cf",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P1_Teacher_and_Cover_Plan.docx": "dd21eb0e17d9c7bfe3a2fc5a2ddc22cf7977481766f507051d705d8412d92f7d",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P1_Teacher_and_Cover_Plan.pdf": "a3a11167a43833afd502ea0fcd677963776998e83fee11ce720f3692c4fe79ba",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P1_Tier_Pack_Aspire.pdf": "d727b0c25345f5530780e18d133566560791ce94d185343a19a2afb7bc7d3491",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P1_Tier_Pack_Independent.pdf": "cad6c89189a436bb9ed1c1e8385ccba3272855eb5213937dfffeb139ee8cf0a2",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P1_Tier_Pack_Supported.pdf": "ca5f25b775f4f42c3dd9946dbc4e2a3ae9dc419f476c896e772e9cfa461f6fff",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P1_Word_Page.pdf": "84dfc55ce36dccd0eaf9a8512404e459e8c6d3ac9b146c1f1d5d7d65f8513d93",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P2_Editable_Pack.docx": "0d1652f2eb10c4c68cfb1917a0e0b714ccf937e07d3f5c663c528cce539e1d08",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P2_Knowledge_Organiser.pdf": "4da993ee5f9d47e500b661980fa0ec57f47853eb1ab40e44562ebcd4a4cc0cca",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P2_Pupil_Resources.pdf": "f72adbcaf3a043b3cb2752ffba3f07dbc817516eb8933feae50e3f2962a4b338",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P2_Slides.pptx": "8555584bccd39d584854f396fbf739bbef83637e6463dbbb4e5d95c1b135ae13",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P2_Staff_Answers.pdf": "7dd3618dd2735f7643554fce30e5866570d4bb21c5146faf1eb55b5cedf36425",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P2_TA_Brief.pdf": "8a5dabc279291f023dea833964a3f4471fc32def04fc10edc3fc2ff577ac5d17",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P2_Teacher_and_Cover_Plan.docx": "64e59dcf0798013e1549f7246fbe6cb966330eae7c3a98389a6b4ac90f389b21",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P2_Teacher_and_Cover_Plan.pdf": "3e0bb94568d84515c2d9890d0ff3b210e0feabb858a8646d6bfefdb0561db7c1",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P2_Tier_Pack_Aspire.pdf": "1a6ca5a94bb6daf56f13d6e07ef429663ace0ef8f96c3007980447b390fec13a",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P2_Tier_Pack_Independent.pdf": "cce2b5424f7dd1e729d9df26a950cbe03958aa2cdd856a81b774029e4e529a95",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P2_Tier_Pack_Supported.pdf": "e72ffe4ef0a91b83cc6b46ad33eb63280613becb06d1ce6031d263dbb4d08230",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W06/SCI_BUILD_A1_W06_P2_Word_Page.pdf": "4a7e1e0fad6254942427b063a2cb2f46c752b9b566eaa339ff5c76af064afab2",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P1_Editable_Pack.docx": "551d505eb1f259ea5cad3cfe7866111324ca0c1309de95f973843f5c874747ac",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P1_Knowledge_Organiser.pdf": "b3c9f43c16191df633f11b3a6256351ee1fc91c4c1e14d02ce18795812386945",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P1_Pupil_Resources.pdf": "9d6b0b81770ada5c4b77708814df5a403b7e5166519b52adbb4ec961f9192ffb",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P1_Slides.pptx": "96ea8fa9ea952e3c55d9f25c85629852563db289af8e21fa3faa4ff0c4642bf2",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P1_Staff_Answers.pdf": "b966ff93551bd78e57722ef843202e0add8bcd700169c34f575889a44b050805",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P1_TA_Brief.pdf": "4a3e6d3bfe04dca4ed56bf554c0a3e0c712230e1572b849e557a06bfd990d253",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P1_Teacher_and_Cover_Plan.docx": "9fcb5e2c07e410319e393b8104df8fa680892ebef34fe7ac6a0ff3649bb26ef6",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P1_Teacher_and_Cover_Plan.pdf": "e1f8802534a03a85edbb183cb5255d6f9fbff2cc71587d6111eb1ca22b83da2c",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P1_Tier_Pack_Aspire.pdf": "73c06fbc23fe88fe38ac0ddd9f9d60a1bbebf81b33eeb7ea338864bf7fbd2054",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P1_Tier_Pack_Independent.pdf": "c1cae888be3d8708a324092e52dd46f794514eef22ba027c3c0ca0960e344db8",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P1_Tier_Pack_Supported.pdf": "9e328b8c5dd0a1b2ba33a2d8e1490794e0b278a70375d22fc2b852c0480abdd0",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P1_Word_Page.pdf": "4fd83007b2d374f27dcb926d3340fc51a17f1286bbe5b2c7f07d1649592c13a0",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P2_Editable_Pack.docx": "12262d2a651bf89cb88c44d140d360e5ea364d16b2db39ae5583d5159adda5fa",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P2_Knowledge_Organiser.pdf": "cfbb1203598512c5a916d60c5f68d339c1c30c0521e7344742b79e36d2a6702e",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P2_Pupil_Resources.pdf": "26950e8ed09bcc0534d370eba7acb7e6632d4bb3e4a8cc8cc7e8b2351c2afd90",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P2_Slides.pptx": "ac8a8d1ebb57ff28e062308623121a2c0026870a40a646e3a43e8b97dea3567f",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P2_Staff_Answers.pdf": "01e815220c0f48e6fa758deaf6a1619db320fecad73b241d79ba5137a04d7675",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P2_TA_Brief.pdf": "845d7406c1ba745d1f8be75bc2de28bc5a815af163f3985414ef495485b75cdc",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P2_Teacher_and_Cover_Plan.docx": "b57918a9528884142a7982f49f0bfcc1c23b2af814cee470fe89cbac21eae057",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P2_Teacher_and_Cover_Plan.pdf": "6c602279a87698b088e53895b0f36687ea0df20206bdda36def6994cec89601f",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P2_Tier_Pack_Aspire.pdf": "34be604a31b09fd14a03cb6c54ab89bb34099880e344bd896310f443a17be45e",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P2_Tier_Pack_Independent.pdf": "de5e0a5cee8d360feb682db4b50f60968e376e40c2efdbe0a31522938dbf410f",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P2_Tier_Pack_Supported.pdf": "31028bdd229254aa84195e7932760e7d03cc742e30e6be129df50d251e729a80",
        "Science/Build/Autumn_1_2026-27/SCI_BUILD_A1_W07/SCI_BUILD_A1_W07_P2_Word_Page.pdf": "cada2be6accd5d88f4a95dfd6a0edf536698e2d8c84eb246b30193e8ea02a91f",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P1_Editable_Pack.docx": "9a0bd3f1e5515a471a20c3ef7b62d4c35822810354d5687983fec10d75239fb5",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P1_Knowledge_Organiser.pdf": "f353670e96b32fd055fa5d7d390eb5f9aac0cb05e271a063c1bb81212372e754",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P1_Pupil_Resources.pdf": "4032b440eb7fdf65c0adc4fc3c99a83513faf39ec552bf83da5ed3728e3926fb",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P1_Slides.pptx": "378c43e1cca7a423ef156bfa979ed567c57cbedb7bfa3c529e7749b5bed9114f",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P1_Staff_Answers.pdf": "9074a2164606716f02104d4478e4bf17d24aeaf11be389f02ebcb2a4706b0743",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P1_TA_Brief.pdf": "13323b8c1aaff098ecc61b87549cdc1454ef1722fe6ebd30745cc3e4e872e82d",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P1_Teacher_and_Cover_Plan.docx": "34269afc49f310a3a92a5ac3bf7fb3328ac07d8f96008f2420fecebe52044677",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P1_Teacher_and_Cover_Plan.pdf": "eb701fa10066f8e4504087fa21222f6f9ff6c96bd30e6282d8179b6323b4ba9c",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P1_Tier_Pack_Aspire.pdf": "e46811f37f1319d3559a0d9aa913d2a95147445bb18c269e47e0dc4582a852ba",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P1_Tier_Pack_Independent.pdf": "9b1096cddff7f07dc032a3a0eed5386af25e0718bc3952fd1740901caa4a3e66",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P1_Tier_Pack_Supported.pdf": "9c0685400720127cdfeda334b7f7d22b8212088d4dc309d83a08834545869dae",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P1_Word_Page.pdf": "14ced1b7e7bd11a27f8fda73ca2b3939082281d12aa054ed7eaccf5cae555b4a",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P2_Editable_Pack.docx": "9f21bd46ee2ec1282dfbb34e5cbdfaffa925b711eeec5b231bfd914a70d1b488",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P2_Knowledge_Organiser.pdf": "3027edf815e1203e7d63320e6b13fb5bcdf9438f4b45eabaa6c850997fcd5e23",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P2_Pupil_Resources.pdf": "7d2597cff60565bcb93dc81e9c1d30d1559688e6fa497e74fae6f9cc1944fc20",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P2_Slides.pptx": "a1ec6621b89789e4753f5942647c715bdc4f045fdfbf94371d9e8afb4fed0e96",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P2_Staff_Answers.pdf": "c8383dc5236010f913e4a8f938cf166d452f4c576a46f82350b8755d6d06c755",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P2_TA_Brief.pdf": "f880f3fcc4184d1bef354e50c6e75ae30c165da5b8d2c463042f676f6f4a2586",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P2_Teacher_and_Cover_Plan.docx": "636f0d37b1d377c1b407878af5b32eb7ac2029904647d276f9c2e45474ea3bef",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P2_Teacher_and_Cover_Plan.pdf": "5674d4745f476d405cb40a7c0311747e81c4e29e6326fda275e3e48f99980745",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P2_Tier_Pack_Aspire.pdf": "ad4328685255c02b237b79e705d73a514f1d4285b0f0a6ad4e1687c99bccc582",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P2_Tier_Pack_Independent.pdf": "607be7ca3c344bfb3d4dae37eac1f4aae1dd35e2d86a86b98440fe83f6dca51f",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P2_Tier_Pack_Supported.pdf": "a8c8127e85806b21e0c6be8c8bbb6806ebf27b245dca2daabe71f437d80f6a90",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W03/GROW_SCI_A1_W03_P2_Word_Page.pdf": "7dbf642b80f440c9f18088e337573220c16db9385412257963be88fae3f4c9b0",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P1_Editable_Pack.docx": "9406504b55495adea21d975267828f786f7a83d7514dfbc30f5fd19fa106c790",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P1_Knowledge_Organiser.pdf": "15152916f8f7ff59aa0feb6733430f90aad80fcbf5897a26db59eeab7c925a15",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P1_Pupil_Resources.pdf": "0cdfbffef2a69745477d260a7b764d2c7dec638a2cf357deac91beed7365be02",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P1_Slides.pptx": "aa1877f331306ce62d6ace44ea0b31245dcacb2e417f330b3e300dedb67e48dc",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P1_Staff_Answers.pdf": "4a411af5b687d22d81246fef3e20efb21ce6f84d2b2c445dfe7a26ee531befc8",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P1_TA_Brief.pdf": "005e081e882fef5f86c5331edbaf518e01e74c3abd348b876327fe9a306bfab5",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P1_Teacher_and_Cover_Plan.docx": "1eaeb1863ddd1ababeb91dfade9b711a87880bb82db486784b34b76860731489",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P1_Teacher_and_Cover_Plan.pdf": "4e60d95ddbab929e3921b2f885e11496f9b4a8b58737e567a85347685420878b",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P1_Tier_Pack_Aspire.pdf": "25f7393824f3ef02539fe514dfbc196386291a0f7155be401b3ced1dcf0ea096",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P1_Tier_Pack_Independent.pdf": "9d682826637324b3712156faf32aefca197c7256f8e6891509e5614a6e94fec3",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P1_Tier_Pack_Supported.pdf": "cb7dd52f6a93ff1dd064f818e741d6a079b7ab5937b4b890517f7b8940629860",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P1_Word_Page.pdf": "4845682d6adb9bafd4486658a9f610df051559c666c51f3589b897ba17c2ba3f",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P2_Editable_Pack.docx": "4f03fe16f39dabfc73c7fecd7f78563c7e82608cc2c6cd077029eed27a00e121",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P2_Knowledge_Organiser.pdf": "1abc318e42d5e81a1370dc90a73393d4526197d623f4bf91f9fe5f05f08c6d24",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P2_Pupil_Resources.pdf": "d45f20a5a78a666629eb06b841918e80845ba813221fcd412b83dd8f04092914",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P2_Slides.pptx": "7b62ab9ad5cf55045a50d8602c87ab0c3c6565cd72f668f6f6213528008d47fa",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P2_Staff_Answers.pdf": "5ba5fa864b9fef09992048d81ee9d6bbc28ccbb93008e021ae7f22be68550bd7",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P2_TA_Brief.pdf": "a24b7819f8516803c969202e690855bc0ba57af746493541c89746552db4b89b",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P2_Teacher_and_Cover_Plan.docx": "e9de04dd876da6edba81a7d851a963382e56a4961500f4cd38e51844067fea6f",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P2_Teacher_and_Cover_Plan.pdf": "b626d36d2e3702f207c26021177cdc6ca241d53f09f7d9347de012e09e5607b8",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P2_Tier_Pack_Aspire.pdf": "6404796aff3c76ccec9b52f81aab34f82286676030d13d2c151449b16090d2f1",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P2_Tier_Pack_Independent.pdf": "57a2724a5e3214197ac1fe94841e2c5e56d01f8798554bf6f7b080b8995fc920",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P2_Tier_Pack_Supported.pdf": "d9f346381cdce4ac28aeb1691f6c75cf88e265029d5c7ce3b1e61d1b4b857358",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W04/GROW_SCI_A1_W04_P2_Word_Page.pdf": "0d9561804b7322676dacf851b6422e232a4c2a8a8b2df077e033097ec5c29c6e",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P1_Editable_Pack.docx": "774cbcf992b84d0ceed0ace6266e12a998c6d2c21f0bdf623a6277096168fea1",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P1_Knowledge_Organiser.pdf": "5d9d28cc16413be90d5c8918e280bdf7d9f2218822e836b95c138b73fd09659e",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P1_Pupil_Resources.pdf": "46b18b04f982d1b57b41ac4d874dfea0c53fc555466605d976cfd6d8d32b3d53",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P1_Slides.pptx": "60a03321ed80586bda693921cc0f3d9546b3a7ba9ba63ff472b912ba24fa4532",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P1_Staff_Answers.pdf": "9ef0028f04a1e2b07c47e7e204bffce937433a76579eaca91b9dbd0a7c389e0d",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P1_TA_Brief.pdf": "075c9abab96d04b700b528fedec9ea4e70d5cbb3a84d91c62338e4b704e0dc85",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P1_Teacher_and_Cover_Plan.docx": "d3c368d408d8a9558e4a6b7049fa9dd151b974871b7ea6ba108554dd201967cf",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P1_Teacher_and_Cover_Plan.pdf": "c90e75cc51ea2a69221369da3242bd720240e6f05b41ea3f64603d2aebce99d0",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P1_Tier_Pack_Aspire.pdf": "d3c5ea8e86338615100e19c627096700fff14c5bec39edd9b242b75d48bd97df",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P1_Tier_Pack_Independent.pdf": "3925dc37f0bb63f3510b07f07bfeeb706795b194befeb77cf1f25bc5594ba41c",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P1_Tier_Pack_Supported.pdf": "1a230fadf19be75c1719bea6b48a80a22ce64cc2a895de82b169a6b920ff4679",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P1_Word_Page.pdf": "902b16daf10fd83cb9ed40fcd592bf33e45fae3f0c9877dcdfd404fc17502edb",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P2_Editable_Pack.docx": "58a6b1f58617fb65062a245b69e81682f01a890cb10977cbe3eac264587159a5",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P2_Knowledge_Organiser.pdf": "71cd8a2a9ee1c02c7ac718c94d93f8688ee57c567ad42cb47d3b9eff3af81423",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P2_Pupil_Resources.pdf": "0df4bc4a748c7285898828617cbb52919541d6ceceac66c52c873a99d7f6a011",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P2_Slides.pptx": "b4807bc87dbcee312085ec345e4c886765608bdbf981088241795ec4483dd6d8",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P2_Staff_Answers.pdf": "b2a75c04ef9f56419e613a2ae81ba9236e0ecf3678f1a8c8cca39a880e52ca68",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P2_TA_Brief.pdf": "a34f2646b28dd2a796b259594d135bff279a96e68d78da79d30cd9d17a2344d7",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P2_Teacher_and_Cover_Plan.docx": "71b37e3c511658a20d0b421fe915c6f2005223cd4e88d0c9aeebbb5bb68cac90",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P2_Teacher_and_Cover_Plan.pdf": "db204c022b14120e424262f5e2286def34f3c6934136e95f4c341cf9b5719493",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P2_Tier_Pack_Aspire.pdf": "fe66cdc3a8c99f697c8a09ed7a22105f92a218debbdfc27693d4e79ae160328d",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P2_Tier_Pack_Independent.pdf": "7449e82d8c036a8a6a6a5a5bd6f61084bf14666f069db683e2e58d0a1391e448",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P2_Tier_Pack_Supported.pdf": "153f5f5bc99659f6da53004e26ca4d82b5fafe5a58f1a1013f6ff36281aa75d8",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W05/GROW_SCI_A1_W05_P2_Word_Page.pdf": "d28c713713feb82bf592fd354d8a48d8439e0339c071cc197cd2f77595eecfe5",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P1_Editable_Pack.docx": "58e4b02ef6aee3db0e5d050c58d7280d58e0c1251089ee5c409a479094158e27",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P1_Knowledge_Organiser.pdf": "1f0110e97db5c1ef0ec16b8bae2ac143cc73cc2519d1fa3a58db3309fd1618aa",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P1_Pupil_Resources.pdf": "4c9dac3d1fd9e381aa9f5a4aafb88b65579d3da581dcebe16c830af2d6ac57dd",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P1_Slides.pptx": "cc8d6329f659fcfc88721e1110ec0702c8b698ad8856549b746fa2d733616e27",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P1_Staff_Answers.pdf": "9eb17c0f33ad035835fa3904c6644cb2c8958fdf1bf3bb1b59406472644ed4e5",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P1_TA_Brief.pdf": "e9e1054862e02de85e8eddddca130a816f638d78af256742475ccc00e342e8ad",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P1_Teacher_and_Cover_Plan.docx": "2360bc73d6b457deb78aff4450972bdda81b563c09bde3266ac6ef50c30af131",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P1_Teacher_and_Cover_Plan.pdf": "ddca9359f796d1723e62c3d5f6fe66ed99a31a10cf3b6a7af28e3d953f953853",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P1_Tier_Pack_Aspire.pdf": "7fbd60b07b8d443658dd3f53cabcbf1915e3ab1fea6f95145f61511aceec7940",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P1_Tier_Pack_Independent.pdf": "5ee55e1c11b2f30d196f6e77af22a5b74b8e5e19daf11d365d66fbb6454ce38b",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P1_Tier_Pack_Supported.pdf": "fb30b09b380bcad278012e621d507b854d0002badb6c6c57a3dd3fc6ee185e0c",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P1_Word_Page.pdf": "f24f2459172ca0f8addd3e0cc20ef167431b2e0e080443e4038fd414af9946ef",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P2_Editable_Pack.docx": "3fcb78d3e2bb7998d0efd54944ff3f5eefa40aeecb831efaf52515eb7ec74e7a",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P2_Knowledge_Organiser.pdf": "583e3a9d6bae8189a161dbcbee4ecf6017e6f39651b97b21bb78cdc44afd7d64",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P2_Pupil_Resources.pdf": "30243c0592837928d0ec3eccc760e56dc16ade37882200167b64c42cf1fd6a7d",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P2_Slides.pptx": "2308a8f0f6b00444ecdbe410ca9ab10bfabc33d5a0520236107b99f4261aa9b3",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P2_Staff_Answers.pdf": "726d07c85d5228d243caa272af462e809d37142c020651e717e81409f2eae463",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P2_TA_Brief.pdf": "ac1897d62495bf0d7a0b9794e1874ab795012e314c9c287ec20aedf35e542808",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P2_Teacher_and_Cover_Plan.docx": "02a829b510ac62f955cd7a514e7a879bfef5b282e40d7f5674d636f23adf9985",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P2_Teacher_and_Cover_Plan.pdf": "8f7a2edf8e14406679beb148109478d5ffc4b5f2595cc5c9d4888e7e95d8788e",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P2_Tier_Pack_Aspire.pdf": "458255e0b331f0c9d07c39d84b33d64c66da7ac2e9cf5bac1f35f27799f07ace",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P2_Tier_Pack_Independent.pdf": "eb53464a88e137a49607694d1ea5f4f5dd2edc4b19e7f8b40ebb73f19beffcb7",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P2_Tier_Pack_Supported.pdf": "fb5549c67cc4e241fad3d01dfef01e7ff8c264f52e0a47536f58b6a91b64726e",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W06/GROW_SCI_A1_W06_P2_Word_Page.pdf": "4e52c2c6fed707abef7b60270d0b560fe3e75863c3aa595fdbe0cbcfaaa4a81a",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P1_Editable_Pack.docx": "b4b49ae013b8a87286a295389fffe94cbc663981b3f1b96b9cc154cafb3d2319",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P1_Knowledge_Organiser.pdf": "3dd745d37237de8a282e8e04de59bce7398a15447abe4fb8b10937e9c56a9ae0",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P1_Pupil_Resources.pdf": "67886209d5e685538b0bbb095f4574350106aa616e94edb38fb04b10161b8cbd",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P1_Slides.pptx": "b7c59a252d65473afaec6fb9c022b0836d8371bbdb56567176e26e341d7ab837",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P1_Staff_Answers.pdf": "65dbafe023c6c7122537919386986d5bd2fa14c6e43b7ebb1e4ba676ee691d60",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P1_TA_Brief.pdf": "acf58af13711efe0332d51da948482bd8d2e827cfb888a6d09fb636b69c15acf",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P1_Teacher_and_Cover_Plan.docx": "814a0d654f839422fd778f4186b0dec18d5c397146e1f981ec8f2ed26c77c264",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P1_Teacher_and_Cover_Plan.pdf": "be2d00e7d15706b0e16d23f5fb91b9cf997b278b0648b4f9eb0a4fb7bd7c878a",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P1_Tier_Pack_Aspire.pdf": "b7773421f84df56ebbb51b2ed958629710215a304d07e3375100012eded8ded6",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P1_Tier_Pack_Independent.pdf": "57d85977bbaf52a7d75178cd2068a1782b348b731c74b463825bff0430128120",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P1_Tier_Pack_Supported.pdf": "f574bf60d627d0a532e87d2ee6f46b3663bda2653d8afc53f080fc8d8e7ead2f",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P1_Word_Page.pdf": "bd18e058f43cd63bc5dde7bfe0e3fb8bf6e2cfa0b530edc81381d0e05e5f4246",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P2_Editable_Pack.docx": "8cd1479d1ea8e71b37760dac7e672a4488618a5a1bc8ca5e8d5f5be726458c7c",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P2_Knowledge_Organiser.pdf": "3ad2a488404b7abeba8fa57c306585d111feac2cfadf93762d0e6679b8a7e2d1",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P2_Pupil_Resources.pdf": "0189b64f7adf98b22d69cdffcad9f01d158f98a279f2317e3f073e62c3f9f346",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P2_Slides.pptx": "ae0e3a6221f8581d39355d2bc67b6f565464b3292d65d9c795f3f875f0c5297a",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P2_Staff_Answers.pdf": "72b9b7740f1b246680695c655aa7850f24d78a901b262a4ae433f41ee3173baf",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P2_TA_Brief.pdf": "ec2a2e6e948d9d4d2bd2060db42890bff669a7c35d9e30bc078cff2619866b79",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P2_Teacher_and_Cover_Plan.docx": "d39677afca4aaa5088265832bff8e54620dcffc128e0419c3b68b608783ad410",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P2_Teacher_and_Cover_Plan.pdf": "d2a77bc3603dab49d5395c738bd4ca1fbb00cb35a2c9ddcc338e32e3199d40d3",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P2_Tier_Pack_Aspire.pdf": "15d5f1c994ca4e0c5ca260829aad5ff67f06e2bd9c1882e312fa0ca24bdbfabb",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P2_Tier_Pack_Independent.pdf": "ef66f6580844e58024763f2b02746471607c5f406cbb32a234d9d510a224763e",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P2_Tier_Pack_Supported.pdf": "3b053c728f75b71b13d1c7a3424da4f0c2e32092a53a8f4ed8da4975fa14d6c2",
        "Science/Grow/Autumn_1_2026-27/GROW_SCI_A1_W07/GROW_SCI_A1_W07_P2_Word_Page.pdf": "b5fd0e62944c2f582ae1c9bbcb998529a17515eab07ca4a1ed85515a4b4f3224",
        "Art/Build/CREATIVE_ARTS_A2_W03/Public/ART_BUILD_A2_W03_P1.html": "efbb66b6a8afe736a432b990efcba93f277f1f24786a5e03da969ed1a3ebe51c",
        "Art/Build/CREATIVE_ARTS_A2_W03/Public/ART_BUILD_A2_W03_P2.html": "330558efb935d59367e0cae6e7e573fd5b4a46b73cfb093474928fbbd06e5689",
        "Art/Build/CREATIVE_ARTS_A2_W04/Public/ART_BUILD_A2_W04_P1.html": "a80fe93a05bb4f4cf918976367769435014036b760a1dc3484b6ad3c0f7022bf",
        "Art/Build/CREATIVE_ARTS_A2_W04/Public/ART_BUILD_A2_W04_P2.html": "25ce55e4d0e826d7b6bb1f286625685d202b7ad82ac942de20faec9989300591",
        "Art/Grow/CREATIVE_ARTS_A2_W03/Public/ART_GROW_A2_W03_P1.html": "93ebc8d8b2d9da30b10b1af650fedcaca4f453948c207d655711f63769b6536d",
        "Art/Grow/CREATIVE_ARTS_A2_W03/Public/ART_GROW_A2_W03_P2.html": "a3eae6ce465df78ea1213192d1519e2ce24b82a160d80ad6ee0cfa65de1c4059",
        "Art/Grow/CREATIVE_ARTS_A2_W04/Public/ART_GROW_A2_W04_P1.html": "bbd03f264e7a26ba4cbedc57157de8099616666bbe1e31559992556415e48359",
        "Art/Grow/CREATIVE_ARTS_A2_W04/Public/ART_GROW_A2_W04_P2.html": "b297429e09ea466edaf1cbde36f3153dd18060e6d85f6b3c65440c5b133e28cf",
        "Careers/Build/Autumn_2_2026-27/CAREERS_BUILD_A2_W08/CAREERS_BUILD_A2_W08.html": "33f737202795340ef5f1740d2fbc1fab38cba0c59d15bb8a24e11cc5cb672e54",
        "Careers/Launch/Autumn_2_2026-27/CAREERS_LAUNCH_A2_W08/CAREERS_LAUNCH_A2_W08.html": "c0674881a561271756a7c4f3b9181023b8661f11c900098831cde20e4717db49",
        "Community_Projects/Build/Autumn_1_2026-27/COMMUNITY_BUILD_A1_W01_P1/COMMUNITY_BUILD_A1_W01_P1.html": "e6e56d299a956cfde15e6c70d5352b2af166df20616406b6910a6a668884bc80",
        "Community_Projects/Build/Autumn_1_2026-27/COMMUNITY_BUILD_A1_W01_P2/COMMUNITY_BUILD_A1_W01_P2.html": "857a910f0392eedd397a7022498cdd5fef9370199f94bbd542a3f991e5c3e9fc",
        "Community_Projects/Build/Autumn_1_2026-27/COMMUNITY_BUILD_A1_W02_P1/COMMUNITY_BUILD_A1_W02_P1.html": "46de1b323e83a03989903a364a4a5551e2726b3facb087f8aa97f8e82d67b6e1",
        "Community_Projects/Build/Autumn_1_2026-27/COMMUNITY_BUILD_A1_W02_P2/COMMUNITY_BUILD_A1_W02_P2.html": "472467c66a51a7298fa354d7b4fe4d9b60fa274c0768078d7db8a3ac94866b2f",
        "Community_Projects/Build/Autumn_1_2026-27/COMMUNITY_BUILD_A1_W03_P1/COMMUNITY_BUILD_A1_W03_P1.html": "d954d83eb074f4f344e6754c9dec24179374173485c21fff918ee79907eb135f",
        "Community_Projects/Build/Autumn_1_2026-27/COMMUNITY_BUILD_A1_W03_P2/COMMUNITY_BUILD_A1_W03_P2.html": "820898f383c0052a908d4fc83d25c2a8df88eb11fefc04c559dbd21904e2df24",
        "Community_Projects/Build/Autumn_1_2026-27/COMMUNITY_BUILD_A1_W04_P1/COMMUNITY_BUILD_A1_W04_P1.html": "9b74a2eace59733dcb4d74620dfb8aacdb4a984d9c0558b92c5bb3c17217f378",
        "Community_Projects/Build/Autumn_1_2026-27/COMMUNITY_BUILD_A1_W04_P2/COMMUNITY_BUILD_A1_W04_P2.html": "db9c4f5a2cf5c6641fc6c37eb43c385020b87d38c8034bf38be9f1d8df0e254c",
        "Community_Projects/Build/Autumn_1_2026-27/COMMUNITY_BUILD_A1_W05_P1/COMMUNITY_BUILD_A1_W05_P1.html": "d1683b4742f131486deaffdc54249ca45c03ac1dc6e889b1297ba79dc981ed41",
        "Community_Projects/Build/Autumn_1_2026-27/COMMUNITY_BUILD_A1_W05_P2/COMMUNITY_BUILD_A1_W05_P2.html": "7cbb27ebcf9fa13362b038b0b0823dbd4a690df04a1cc33608cae2de5587ebe9",
        "Community_Projects/Build/Autumn_1_2026-27/COMMUNITY_BUILD_A1_W06_P1/COMMUNITY_BUILD_A1_W06_P1.html": "8b8305468ad12a71e2435732b38f5359fc7b165ba3113a1378a4d4b563eaa45d",
        "Community_Projects/Build/Autumn_1_2026-27/COMMUNITY_BUILD_A1_W06_P2/COMMUNITY_BUILD_A1_W06_P2.html": "90e51083288dc1558710d1fcc07d561ec55efb9c853eb8e383d2ef40514b359b",
        "Community_Projects/Grow/Autumn_1_2026-27/GCOMM_GROW_A1_W01_P1/GCOMM_GROW_A1_W01_P1.html": "c94f4a465cadb09262722fa7ec1df9bbf6207310fc5b2f162c80f32489fe9095",
        "Community_Projects/Grow/Autumn_1_2026-27/GCOMM_GROW_A1_W02_P1/GCOMM_GROW_A1_W02_P1.html": "81225c5547fbb24236a94d7b5032f9c52711dab39d4b19de2ec0934f476481f1",
        "Community_Projects/Grow/Autumn_1_2026-27/GCOMM_GROW_A1_W03_P1/GCOMM_GROW_A1_W03_P1.html": "1ff609bbc586c048edb7910df3b50e2e3d341863825ffcc8b97927446340ba3d",
        "Community_Projects/Grow/Autumn_1_2026-27/GCOMM_GROW_A1_W04_P1/GCOMM_GROW_A1_W04_P1.html": "2cce08e1fcf13f56ad817448546115511cc7d55baab73841aefddc06a3b570f4",
        "Community_Projects/Grow/Autumn_1_2026-27/GCOMM_GROW_A1_W05_P1/GCOMM_GROW_A1_W05_P1.html": "e6a599776f40b240ad8b6ac922ade99f3975c11e4296998759722c9a2b92c9eb",
        "Community_Projects/Grow/Autumn_1_2026-27/GCOMM_GROW_A1_W06_P1/GCOMM_GROW_A1_W06_P1.html": "57312dc06d592e87a88e2d842f5222b74f5d06e7b63c4dbaf4ebd33bd7254d19",
        "Community_Projects/Launch/Autumn_1_2026-27/COMM_LAUNCH_A1_W01_P1/COMM_LAUNCH_A1_W01_P1.html": "c8e9fa79d879c9efbc21d1cba2ccd5ab8b6217bf62d6fb373bc0c01f3cab18fe",
        "Community_Projects/Launch/Autumn_1_2026-27/COMM_LAUNCH_A1_W02_P1/COMM_LAUNCH_A1_W02_P1.html": "d81cc5ef5bcd4608c89430acb4f4e3ebb72d2b745130e683bff873f4e2ff6214",
        "Community_Projects/Launch/Autumn_1_2026-27/COMM_LAUNCH_A1_W03_P1/COMM_LAUNCH_A1_W03_P1.html": "760f9fba9295e97eef1fd6c9c373cca55ec3a07e65471260eec3bafa69f6f169",
        "Community_Projects/Launch/Autumn_1_2026-27/COMM_LAUNCH_A1_W04_P1/COMM_LAUNCH_A1_W04_P1.html": "54675e9c8073ef0f4fc51da2abcee06832c0f8762d1f5b0b6db44305289300b2",
        "Community_Projects/Launch/Autumn_1_2026-27/COMM_LAUNCH_A1_W05_P1/COMM_LAUNCH_A1_W05_P1.html": "81b1252e74a115010788ef5302edb22f2b33577e8501980d9103418c27ac93d8",
        "Community_Projects/Launch/Autumn_1_2026-27/COMM_LAUNCH_A1_W06_P1/COMM_LAUNCH_A1_W06_P1.html": "86737d594596f8f53df31aec531f2167392a8a2c143633f06dce390ceb3b40a1",
        "Community_Projects/Autumn_2_2026-27/COMMUNITY_A2_W01/COMMUNITY_A2_W01.html": "f65c61d2511dad4d38bde320d52f79efb4cea341560b08aa313b95e5636e9683",
        "Community_Projects/Autumn_2_2026-27/COMMUNITY_A2_W03/COMMUNITY_A2_W03.html": "f9264b8831e8c1816f969e414ad9ea1a1cc92a39a87b06cbc8464b62deeeaaee",
        "Community_Projects/Autumn_2_2026-27/COMMUNITY_A2_W04/COMMUNITY_A2_W04.html": "12c7de5077f621bbc6a48c3e306d5bbfa8cd3335de143a5567635bc8d291dfae",
        "Community_Projects/Autumn_2_2026-27/COMMUNITY_A2_W05/COMMUNITY_A2_W05.html": "8680cb449129f8aa5efabab01c94daaa97d939c3dfd4ad0ef6c14ae1349a23d6",
        "Community_Projects/Autumn_2_2026-27/COMMUNITY_A2_W05/COMMUNITY_A2_W05_P5_ADVERT_Classroom.html": "24cf70f48057a1ceeecc178d9e8411903efaed2a10e65223e4c4f43532a21af4",
        "Community_Projects/Autumn_2_2026-27/COMMUNITY_A2_W05/COMMUNITY_A2_W05_Classroom.html": "36e0aa885431cd063628b06298ce0f04000e62495044b788568d3e2d9ffe4a2e",
        "Community_Projects/Autumn_2_2026-27/COMMUNITY_A2_W06/COMMUNITY_A2_W06.html": "f998461b9dfbc745b00d4423d00a25272f6e286a6e9838d999192ef511fdf2e1",
        "Community_Projects/Autumn_2_2026-27/COMMUNITY_A2_W06/COMMUNITY_A2_W06_Classroom.html": "1bc13ad6886b36e92e94dbe089f7121a0c04ef2d3700cab0bb2fedb7bd798d74",
        "Community_Projects/Autumn_2_2026-27/COMMUNITY_A2_W07/COMMUNITY_A2_W07.html": "ccb26429c9bf3c5859008b5627514fe92b03e822b3c12bb80c111dfbdeb14e8b",
        "Community_Projects/Autumn_2_2026-27/COMMUNITY_A2_W08/COMMUNITY_A2_W08.html": "5b2b26f3e3297f4189bd8f5af0fb84e41b8448a279f8df3e834feb4006040ab2",
        "DT/Build/Autumn_1_2026-27/DT_BUILD_A1_W01_P1/DT_BUILD_A1_W01_P1.html": "b741a721f74f380d8a26fe5c7fe7649c279b3768785ed9eb55274238f6335b9c",
        "DT/Build/Autumn_1_2026-27/DT_BUILD_A1_W01_P2/DT_BUILD_A1_W01_P2.html": "6394de93f925963690184eca71b30ee3b55d5d8514c30583da6ade9c8f3475d1",
        "DT/Build/Autumn_1_2026-27/DT_BUILD_A1_W02_P1/DT_BUILD_A1_W02_P1.html": "eb2ad0ac313d973545fc3d1226c5ea2decdcc851e79b0494a5180b352bccfd63",
        "DT/Build/Autumn_1_2026-27/DT_BUILD_A1_W02_P2/DT_BUILD_A1_W02_P2.html": "5070309cec6e8f46ec8154ce450625f9c95a0632353861815ee1d6dbf2f794d0",
        "DT/Build/Autumn_1_2026-27/DT_BUILD_A1_W03_P1/DT_BUILD_A1_W03_P1.html": "6d4f2cc3a90c55c2a5b26a4c9a741f719ef98ff231bc1eacb388f1e743f09a45",
        "DT/Build/Autumn_1_2026-27/DT_BUILD_A1_W03_P2/DT_BUILD_A1_W03_P2.html": "6406a0db8a92d2afe55d9a8877b249ea7182a7e4968ffc436124e7d9bfcd5488",
        "DT/Build/Autumn_1_2026-27/DT_BUILD_A1_W04_P1/DT_BUILD_A1_W04_P1.html": "2a02e064c2a494b9d88398a2cbe5a1b57a7fa3b8f29d9def59cd46740c803090",
        "DT/Build/Autumn_1_2026-27/DT_BUILD_A1_W04_P2/DT_BUILD_A1_W04_P2.html": "fd44d40017423be92975b86407e09fafe7852c04488fab5437f7aa61bccb0baf",
        "DT/Build/Autumn_1_2026-27/DT_BUILD_A1_W05_P1/DT_BUILD_A1_W05_P1.html": "d083bd8645f11f7c914ca0ed3676ec6142085cf36f5e177ec252f7b0c542eb24",
        "DT/Build/Autumn_1_2026-27/DT_BUILD_A1_W05_P2/DT_BUILD_A1_W05_P2.html": "af51fdf7902abf193276e5c2225bce015d3a552eb33c968b3882107054f4bd1b",
        "DT/Build/Autumn_1_2026-27/DT_BUILD_A1_W06_P1/DT_BUILD_A1_W06_P1.html": "f2735d581e391c6a3af133d72b68e57f4dd55b497ad9c6bb88a52e345f5526a6",
        "DT/Build/Autumn_1_2026-27/DT_BUILD_A1_W06_P2/DT_BUILD_A1_W06_P2.html": "eacac22a421fe953111735048d486f95631457097ec21d67c9a3be930de5bc54",
        "Food/Build/Autumn_1_2026-27/FOODTEAM_BUILD_A1_W01_P1/FOODTEAM_BUILD_A1_W01_P1.html": "eb01c3820327035ec2b3be9823f96be354a17385ec1724bdf518c573670593c2",
        "Food/Build/Autumn_1_2026-27/FOOD_BUILD_A1_W01_P1/FOOD_BUILD_A1_W01_P1.html": "ee61e2c4ab456452e9988ac08f70c3e9cd14cdd3b09397bd16441cb266d9e70c",
        "Food/Build/Autumn_1_2026-27/FOOD_BUILD_A1_W01_P2/FOOD_BUILD_A1_W01_P2.html": "85e2831ee4767a61310168d64490b76ae8163281a0389a1afa7bbd469179a868",
        "Food/Build/Autumn_1_2026-27/FOODTEAM_BUILD_A1_W02_P1/FOODTEAM_BUILD_A1_W02_P1.html": "e3a2b354e7e13232699fa30ac9e02df7c81582c02bf2af11ec82f0d1701782c4",
        "Food/Build/Autumn_1_2026-27/FOODTEAM_BUILD_A1_W03_P1/FOODTEAM_BUILD_A1_W03_P1.html": "0f5f00708f8809282cb1f316443dd16d8d7e2568e082b3470cc1d28dac3ba4c8",
        "Food/Build/Autumn_1_2026-27/FOODTEAM_BUILD_A1_W04_P1/FOODTEAM_BUILD_A1_W04_P1.html": "d6656c996d47cc8448f369206d7549d940b70d3c42783e065742efdc14f9cbe3",
        "Food/Build/Autumn_1_2026-27/FOODTEAM_BUILD_A1_W05_P1/FOODTEAM_BUILD_A1_W05_P1.html": "c08f2402a17f2896ed6147d3b0ade50e954b6114747c1a2a9086a9a339c736c5",
        "Food/Build/Autumn_1_2026-27/FOODTEAM_BUILD_A1_W06_P1/FOODTEAM_BUILD_A1_W06_P1.html": "22ed0c4296e3b2f81a2e3a6f3f7225917baad666049f2488eba640c16b2777b7",
        "Food/Build/Autumn_1_2026-27/FOOD_BUILD_A1_W02_P1/FOOD_BUILD_A1_W02_P1.html": "eb8d7ec2158043a580ca8fcbd06689e8f161307fe6e6c88288c8eb505b21786c",
        "Food/Build/Autumn_1_2026-27/FOOD_BUILD_A1_W02_P2/FOOD_BUILD_A1_W02_P2.html": "ff13b1138d516edeb4f481643ae15b349b714764e9ce22cc6f1845057a6ee793",
        "Food/Build/Autumn_1_2026-27/FOOD_BUILD_A1_W03_P1/FOOD_BUILD_A1_W03_P1.html": "2088ac67ee1d061005af81b9a6132ac918f45bc7de2bea42d3484c7f4310c359",
        "Food/Build/Autumn_1_2026-27/FOOD_BUILD_A1_W03_P2/FOOD_BUILD_A1_W03_P2.html": "6f5d27e0e89a68a2f81126a5f079fc0e712173431f4acd4f5de2fe3981ac2a9d",
        "Food/Build/Autumn_1_2026-27/FOOD_BUILD_A1_W04_P1/FOOD_BUILD_A1_W04_P1.html": "b730c60a81434753fce1cf55d9fe7007caca0318fc87eb682ec6598ba6129085",
        "Food/Build/Autumn_1_2026-27/FOOD_BUILD_A1_W04_P2/FOOD_BUILD_A1_W04_P2.html": "069f687451c7ed798c301f2199c59243e0b34925ac51581a195f57bb409a0b6a",
        "Food/Build/Autumn_1_2026-27/FOOD_BUILD_A1_W05_P1/FOOD_BUILD_A1_W05_P1.html": "6551028928c1cbb52903b607d2a439a9be76638bfcca77a9d9a79a95c9607a87",
        "Food/Build/Autumn_1_2026-27/FOOD_BUILD_A1_W05_P2/FOOD_BUILD_A1_W05_P2.html": "34874f5c485c2adc6f53ff1ca65dcc36232c55bace90f8c54cfdb0e398b468ae",
        "Food/Build/Autumn_1_2026-27/FOOD_BUILD_A1_W06_P1/FOOD_BUILD_A1_W06_P1.html": "698a59dd7237cff1e780915eb4a6d563a2b3ccf18af158ca732d6e504dabf8d5",
        "Food/Build/Autumn_1_2026-27/FOOD_BUILD_A1_W06_P2/FOOD_BUILD_A1_W06_P2.html": "f5c371da19147502b2d183e289b2bedc913f2d001ac9c59721f3266a00ea3aa3",
        "Life_Skills/Build/Autumn_1_2026-27/LIVING_BUILD_A1_W01_P1/LIVING_BUILD_A1_W01_P1.html": "ed0eea20eff4641e410c48e61085c413c91ede1329d40d6787f6d8147f34f56d",
        "Life_Skills/Build/Autumn_1_2026-27/LIVING_BUILD_A1_W01_P2/LIVING_BUILD_A1_W01_P2.html": "d22e3869377b451146b04afbafc796b237b0ce27110105844914f2264324388e",
        "Life_Skills/Build/Autumn_1_2026-27/LIVING_BUILD_A1_W02_P1/LIVING_BUILD_A1_W02_P1.html": "1c9a3f81006318aab0eb25a29b510aeb1f86da868ed3a58c12468aaf4b9b78cb",
        "Life_Skills/Build/Autumn_1_2026-27/LIVING_BUILD_A1_W02_P2/LIVING_BUILD_A1_W02_P2.html": "a813e9fd38798d2f26c1494abde083a51860021706f383b6eb4ec39287ac610b",
        "Life_Skills/Build/Autumn_1_2026-27/LIVING_BUILD_A1_W03_P1/LIVING_BUILD_A1_W03_P1.html": "aa93492d91b79d241ccbee0f49fafafe9ad872f23d9a76814357ccd02def4267",
        "Life_Skills/Build/Autumn_1_2026-27/LIVING_BUILD_A1_W03_P2/LIVING_BUILD_A1_W03_P2.html": "0a397d9594c5199a2189ca7b9a8174238910155c7a1168cd7060a7b47e3309b5",
        "Life_Skills/Build/Autumn_1_2026-27/LIVING_BUILD_A1_W04_P1/LIVING_BUILD_A1_W04_P1.html": "a954d0c3f97f18f7a5fae14fd809b0c63c0f4eac94ea129d95d7fafec6218259",
        "Life_Skills/Build/Autumn_1_2026-27/LIVING_BUILD_A1_W04_P2/LIVING_BUILD_A1_W04_P2.html": "3ad91f3a554004fd4631eec210aba0a6c4206a04968ee542acda56a457109e0a",
        "Life_Skills/Build/Autumn_1_2026-27/LIVING_BUILD_A1_W05_P1/LIVING_BUILD_A1_W05_P1.html": "0d87c2df4a5f4f3ac45ce01a1b597f16134014c460f2ea75866cbe8cf7c5507b",
        "Life_Skills/Build/Autumn_1_2026-27/LIVING_BUILD_A1_W05_P2/LIVING_BUILD_A1_W05_P2.html": "018f679ea3fa8b90bff7174797058a22b961aae409d8ffdc5208113afc0e1ac3",
        "Life_Skills/Build/Autumn_1_2026-27/LIVING_BUILD_A1_W06_P1/LIVING_BUILD_A1_W06_P1.html": "e1f570599bfe40aae7099171c39c8d02f7415eccf2e6152a0b7394da296789e6",
        "Life_Skills/Build/Autumn_1_2026-27/LIVING_BUILD_A1_W06_P2/LIVING_BUILD_A1_W06_P2.html": "4980798e104874c8d42f194dabb10ff7e9d2f7baaeaaab775925f62a4d7660a9",
        "Life_Skills/Launch/Autumn_1_2026-27/LI_LAUNCH_A1_W01_P1/LI_LAUNCH_A1_W01_P1.html": "dbac6a41ddeabac83e0da35a431d8d536eb75bdbda9643a5b67b8aeec8498b88",
        "Life_Skills/Launch/Autumn_1_2026-27/LI_LAUNCH_A1_W02_P1/LI_LAUNCH_A1_W02_P1.html": "7f25b7eead620ae670eed70c60e63a5ed9de4ea9ecbc6b5c75055057d6550030",
        "Life_Skills/Launch/Autumn_1_2026-27/LI_LAUNCH_A1_W03_P1/LI_LAUNCH_A1_W03_P1.html": "d4954ae6c16a94bdef718fa4e4392833a56e03e70edad371740f90ef3ad6291a",
        "Life_Skills/Launch/Autumn_1_2026-27/LI_LAUNCH_A1_W04_P1/LI_LAUNCH_A1_W04_P1.html": "5e0b33dfb334c1a818452d0aefa095379b254f85bef7899dd241f6bf6ff6c310",
        "Life_Skills/Launch/Autumn_1_2026-27/LI_LAUNCH_A1_W05_P1/LI_LAUNCH_A1_W05_P1.html": "5d619a569096fed08fd42345570f57817685bec899536d9adf78427f3bccf363",
        "Life_Skills/Launch/Autumn_1_2026-27/LI_LAUNCH_A1_W06_P1/LI_LAUNCH_A1_W06_P1.html": "8c33c6b69b17ac53d58fba7b109b3206ec7f64c2b0d044af88e0b61404f3d534",
        "Life_Skills/Build/Autumn_2_2026-27/MONEY_BUILD_A2_W04_P1/MONEY_BUILD_A2_W04_P1.html": "09ec218cf69dce1e6f48ef6bd71a118cc6fb147924068a3d960f674b858cd8da",
        "Life_Skills/Build/Autumn_2_2026-27/MONEY_BUILD_A2_W05_P1/MONEY_BUILD_A2_W05_P1.html": "6484570d1dd1404df127587124840554252bac916b68e2a30f772b69fbe642d2",
        "Life_Skills/Build/Autumn_2_2026-27/MONEY_BUILD_A2_W06_P1/MONEY_BUILD_A2_W06_P1.html": "1227e35b0aa4ce48d5702ff913b575a823331105c4e397788b9f6fb8b4099c54",
        "Life_Skills/Build/Autumn_2_2026-27/MONEY_BUILD_A2_W07_P1/MONEY_BUILD_A2_W07_P1.html": "53a28bf1c3e9f12bf422bb75c887aa58e766f1b59e9c42d6b4653979b6ca6aaa",
        "Life_Skills/Build/Autumn_1_2026-27/HOME_BUILD_A1_W01_P1/HOME_BUILD_A1_W01_P1.html": "da7f8f72980080e09720a8d738cbba4910d8f4d54fdc6a6df9cfd4dd8f63be44",
        "Life_Skills/Build/Autumn_1_2026-27/HOME_BUILD_A1_W02_P1/HOME_BUILD_A1_W02_P1.html": "17325e6f0e87b5fe283fa3c2cd65e7e089367003c4387b36b643961bbc06af01",
        "Life_Skills/Build/Autumn_1_2026-27/HOME_BUILD_A1_W03_P1/HOME_BUILD_A1_W03_P1.html": "a3f36549e7558912f4680be1f4a8aad70078af27b142ab02125c30b1595b7dd7",
        "Life_Skills/Build/Autumn_1_2026-27/HOME_BUILD_A1_W04_P1/HOME_BUILD_A1_W04_P1.html": "0b975b8b5bb07d2f6d6940595f39b33df6276d4c908a027ae37a4ee40bd70832",
        "Life_Skills/Build/Autumn_1_2026-27/HOME_BUILD_A1_W05_P1/HOME_BUILD_A1_W05_P1.html": "74d39beed7eeeb79ea9c239948d29274c781c2ecfcf3c09d0094ad2280483646",
        "DT/Launch/Autumn_2_2026-27/DT_LAUNCH_A2_W01/DT_LAUNCH_A2_W01.html": "689f8dbe9c1918e965d5522dc9c031c5aaa4f048a619af46d9007a2994f3b13f",
        "DT/Launch/Autumn_2_2026-27/DT_LAUNCH_A2_W08/DT_LAUNCH_A2_W08.html": "d61e8296e3efb04f018cd7482cba06ec264dea69db4065f81d704ed7651c8788",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W08/Public/ICT_LAUNCH_A2_W08.html": "4e6bee4eafae948abdbe9fb596b6ae9959891e2f09d8819bd2f6d7b45a424463",
        "PSHE/Grow/Autumn_2_2026-27/PSHE_GROW_A2_W01/PSHE_GROW_A2_W01.html": "926eca0ddf39161c5af010b970e8d5558a253e77c98c024668ecdd039544af3b",
        "PSHE/Grow/Autumn_2_2026-27/PSHE_GROW_A2_W08/PSHE_GROW_A2_W08.html": "ee9c3bf0c1e67907aadc5c1e8641a3471d7f77234fa7aff5eddbdccd68ebadf9",
        "RSE/Launch/Autumn_2_2026-27/RSE_LAUNCH_A2_W01/RSE_LAUNCH_A2_W01.html": "feeb910fa88f9c1cb71e8c1d6a422fba2aa059e0b06df0152c6c06e7c1714e21",
        "RSE/Launch/Autumn_2_2026-27/RSE_LAUNCH_A2_W08/RSE_LAUNCH_A2_W08.html": "ee131b6e78561e62269a4f9b3df5f0aca685c7351c076ed66f9fdecf1e64fb54",
        "RSHE/Build/Autumn_2_2026-27/RSHE_BUILD_A2_W01/RSHE_BUILD_A2_W01.html": "c3ff46ed848afcbc86ebfee4dc5944e160e32271a91ce2510dc3960614814c63",
        "RSHE/Build/Autumn_2_2026-27/RSHE_BUILD_A2_W08/RSHE_BUILD_A2_W08.html": "4cac88cd63903600a46d4e4e553c72231f2fe402d9525e3a50b020b28dffc0a6",
        "Vocational/Build/Autumn_1_2026-27/VOC_BUILD_A1_W01_P1/VOC_BUILD_A1_W01_P1.html": "75ed10698c4c2ece51ae3bf458cd6c0f4ae55c725a8e4e5d329edfe0ea4f7742",
        "Vocational/Build/Autumn_1_2026-27/VOC_BUILD_A1_W02_P1/VOC_BUILD_A1_W02_P1.html": "9a23358eddde438e0a8aa8f63e56c943776f9ace859165dca5ce07db89e4694a",
        "Vocational/Build/Autumn_1_2026-27/VOC_BUILD_A1_W03_P1/VOC_BUILD_A1_W03_P1.html": "2bfce9cd136c469eb980aa82faabf24c508a2a08d2401a7607b3c042d3a8d4ef",
        "Vocational/Build/Autumn_1_2026-27/VOC_BUILD_A1_W04_P1/VOC_BUILD_A1_W04_P1.html": "7eadb60152c2e89d637ded2241283dddcda5ae8db72f1fa965b1cf3c417e4556",
        "Vocational/Build/Autumn_1_2026-27/VOC_BUILD_A1_W05_P1/VOC_BUILD_A1_W05_P1.html": "194ca53cf91acc7a5ebad376798c8b3996bc1846f0ec29634cd5246346c4199a",
        "Vocational/Build/Autumn_1_2026-27/VOC_BUILD_A1_W06_P1/VOC_BUILD_A1_W06_P1.html": "0fbe63cf75f1c4526d4f5493877e279647fce862a40f9dc97957556a41b070f3",
        "Vocational/Build/Autumn_1_2026-27/VOC_BUILD_A1_W07_P1/VOC_BUILD_A1_W07_P1.html": "759c15b72f9d642f49adf8e98b4e5590dfa382cd9d5dd919af5a0809157e5113",
        "Vocational/Launch/Autumn_1_2026-27/VOC_LAUNCH_A1_W01_P1/VOC_LAUNCH_A1_W01_P1.html": "de997f0e416c23fb01988c51e9e8c58ba7000093767d4e26cd07f99ef6f6fffd",
        "Vocational/Launch/Autumn_1_2026-27/VOC_LAUNCH_A1_W02_P1/VOC_LAUNCH_A1_W02_P1.html": "23a366115290f7fc825bb40936e97bc8199d984352bfc8ad8f9c6ef577934dbc",
        "Vocational/Launch/Autumn_1_2026-27/VOC_LAUNCH_A1_W03_P1/VOC_LAUNCH_A1_W03_P1.html": "d75b880168e6f0e7fb9d339b6c3abec35b9f5a24bad3ba4fe363b3b4e6df7e8e",
        "Vocational/Launch/Autumn_1_2026-27/VOC_LAUNCH_A1_W04_P1/VOC_LAUNCH_A1_W04_P1.html": "5378ad82b57a956384db7253a6ae11d2011f6c59212156fbeb3505c03a7a1ebe",
        "Vocational/Launch/Autumn_1_2026-27/VOC_LAUNCH_A1_W05_P1/VOC_LAUNCH_A1_W05_P1.html": "058e2f48672ad52721840fc113dcb670ba53bbd0eaada37ee223716fc62c6252",
        "Vocational/Launch/Autumn_1_2026-27/VOC_LAUNCH_A1_W06_P1/VOC_LAUNCH_A1_W06_P1.html": "b5c31e0fd8d00ae0f04684bcbd2bba8a20c919a50d1f543c36be8dc915602e47",
        "Vocational/Build/Autumn_1_2026-27/CHALLENGE_BUILD_A1_W01_P1/CHALLENGE_BUILD_A1_W01_P1.html": "bc10d5d0a4307630ab2438dc09b324202471e46db013668921aaa18115530c4c",
        "Vocational/Build/Autumn_1_2026-27/CHALLENGE_BUILD_A1_W01_P2/CHALLENGE_BUILD_A1_W01_P2.html": "45fc0a7983b6045460ebd0b13c1ae38bacfec9574dfc45167da803fe8a5cf3a3",
        "Vocational/Build/Autumn_1_2026-27/CHALLENGE_BUILD_A1_W02_P1/CHALLENGE_BUILD_A1_W02_P1.html": "31ca1034ea2adfeebd784387aaba19c690eaa80051dcdf822d88ecc1099d8bc2",
        "Vocational/Build/Autumn_1_2026-27/CHALLENGE_BUILD_A1_W02_P2/CHALLENGE_BUILD_A1_W02_P2.html": "457e2d32eb76cdd8c39c153595950227cfd07440a230f9f0945f0b1f1ec38f67",
        "Vocational/Build/Autumn_1_2026-27/CHALLENGE_BUILD_A1_W03_P1/CHALLENGE_BUILD_A1_W03_P1.html": "d317740dd354f315d68747e80de3e84819ffc722beda1952e42aa72183b2630d",
        "Vocational/Build/Autumn_1_2026-27/CHALLENGE_BUILD_A1_W03_P2/CHALLENGE_BUILD_A1_W03_P2.html": "e28df7804894b3714566476eebfdad1eb6b0292bbccaa5a9fede5cca8cecbfdb",
        "Vocational/Build/Autumn_1_2026-27/CHALLENGE_BUILD_A1_W04_P1/CHALLENGE_BUILD_A1_W04_P1.html": "42d8678383d208eb8184d3c4eec9fd457a2342a0f62ce6f43fa069838a6c3a42",
        "Vocational/Build/Autumn_1_2026-27/CHALLENGE_BUILD_A1_W04_P2/CHALLENGE_BUILD_A1_W04_P2.html": "c8d0d54dd1a95f8359270ae127119d174d90e8011b945e335bcc26d3cb3e1cb7",
        "Vocational/Build/Autumn_1_2026-27/CHALLENGE_BUILD_A1_W05_P1/CHALLENGE_BUILD_A1_W05_P1.html": "cb1f8c4fcc0c3b10e199a76bd3dd9f56103f3ae46e9ada09000e77adf76301ba",
        "Vocational/Build/Autumn_1_2026-27/CHALLENGE_BUILD_A1_W05_P2/CHALLENGE_BUILD_A1_W05_P2.html": "01546f4cdc8372320bac235cf1f610e900a8fe3780b0511afeba268f1ffdf17d",
        "Vocational/Build/Autumn_1_2026-27/CHALLENGE_BUILD_A1_W06_P1/CHALLENGE_BUILD_A1_W06_P1.html": "59e10bfca4eb6b218ca317f2807c84eb2f88db13ee608b09c8b77dcb4a387bc8",
        "Vocational/Build/Autumn_1_2026-27/CHALLENGE_BUILD_A1_W06_P2/CHALLENGE_BUILD_A1_W06_P2.html": "1df7c87b9beaacebbe4ee3ec7178e074aec3e9ed58c8c3f1e45bea6f3b618819",
        "Vocational/Grow/Autumn_1_2026-27/CHALLENGE_GROW_A1_W01_P1/CHALLENGE_GROW_A1_W01_P1.html": "c7b8218ef5a3b7443d9e3727ceb6abff6e1b1a74c01bd2568d5a16a8760cee6f",
        "Vocational/Grow/Autumn_1_2026-27/ENT_GROW_A1_W01_P1/ENT_GROW_A1_W01_P1.html": "2f0a0ad48caa9a4d17db7892e46e13049e526e89b44f3f8337486801c713cb65",
        "Vocational/Grow/Autumn_1_2026-27/ENT_GROW_A1_W02_P1/ENT_GROW_A1_W02_P1.html": "89134a3f35bf061f459224202265dd13b84738f9d4c6314f57566deda3b89063",
        "Vocational/Grow/Autumn_1_2026-27/ENT_GROW_A1_W03_P1/ENT_GROW_A1_W03_P1.html": "a7beb3e79f9da65393323818d94086793a70d190605d19fd366f03df0749d22e",
        "Vocational/Grow/Autumn_1_2026-27/ENT_GROW_A1_W04_P1/ENT_GROW_A1_W04_P1.html": "944b24e7e46f5cc46829f3012063009e83685594b0e925d31fa2ba125724481a",
        "Vocational/Grow/Autumn_1_2026-27/ENT_GROW_A1_W05_P1/ENT_GROW_A1_W05_P1.html": "95357d01600b9ed0940dc2f9c6d595e7a5236c7812ddfbf108e019b826e183b1",
        "Vocational/Grow/Autumn_1_2026-27/ENT_GROW_A1_W06_P1/ENT_GROW_A1_W06_P1.html": "a24e73bd6d4404f9026499439a1831f7224f0d0d18758d0820f9abc3f6f796e9",
        "Vocational/Grow/Autumn_1_2026-27/VISITOR_GROW_A1_W07_P1/VISITOR_GROW_A1_W07_P1.html": "c2b43b6d56000e1edd3c9467b52bca5c3e0f493c198512228b13c1acbffea050",
        "Vocational/Grow/Autumn_1_2026-27/PERSONAL_GROW_A1_W01_P1/PERSONAL_GROW_A1_W01_P1.html": "11be111fc72ea7d6bd21582d02223fcff55fe97776b248ae36a371058eed1f8a",
        "Vocational/Grow/Autumn_1_2026-27/PERSONAL_GROW_A1_W02_P1/PERSONAL_GROW_A1_W02_P1.html": "7bee2b9a11a6efcd4287ea0a7da95aca839a2aadba1185d49ea7599a913f90e1",
        "Vocational/Grow/Autumn_1_2026-27/PERSONAL_GROW_A1_W03_P1/PERSONAL_GROW_A1_W03_P1.html": "f3233b70e842201323bc0285c9f3afbabbe375e8ed1fd50bd2751b195eeb0bf2",
        "Vocational/Grow/Autumn_1_2026-27/PERSONAL_GROW_A1_W04_P1/PERSONAL_GROW_A1_W04_P1.html": "a0126b51cb092829ec03327c74f35070d382e96ad0400f86d459155c1ff7f32f",
        "Vocational/Grow/Autumn_1_2026-27/PERSONAL_GROW_A1_W05_P1/PERSONAL_GROW_A1_W05_P1.html": "d674e082b1824bda25fea2fc80155907c67dec081f61a858822e716d1d5f4910",
        "Vocational/Grow/Autumn_1_2026-27/PERSONAL_GROW_A1_W06_P1/PERSONAL_GROW_A1_W06_P1.html": "4191704a3eb33d3b4d4f82d354494956b7896cd0a5275f137611955b9a9251da",
        "Vocational/Launch/Autumn_1_2026-27/PERSONAL_LAUNCH_A1_W01_P1/PERSONAL_LAUNCH_A1_W01_P1.html": "663bd593a3742908db8ff70584dbe88ad5bf5062121520765de63735e476a576",
        "Vocational/Launch/Autumn_1_2026-27/PERSONAL_LAUNCH_A1_W02_P1/PERSONAL_LAUNCH_A1_W02_P1.html": "ab0f3b598412e6be528253db7037d3a7c608b1b69f890a48982e3d6725d1631f",
        "Vocational/Launch/Autumn_1_2026-27/PERSONAL_LAUNCH_A1_W03_P1/PERSONAL_LAUNCH_A1_W03_P1.html": "1cb1b13a51f7bea44d9a810595c980629dd458d547e26d25bf10be1c57393481",
        "Vocational/Launch/Autumn_1_2026-27/PERSONAL_LAUNCH_A1_W04_P1/PERSONAL_LAUNCH_A1_W04_P1.html": "b0b54937ceedc7df965ecc8fa876b3dfc4f518b9714e8b5929595c522ebd7ebc",
        "Vocational/Launch/Autumn_1_2026-27/PERSONAL_LAUNCH_A1_W05_P1/PERSONAL_LAUNCH_A1_W05_P1.html": "53d00648ae96d783ee12bf10ec2d6106f90a03438095f41a3f68d18357805bbe",
        "Vocational/Launch/Autumn_1_2026-27/PERSONAL_LAUNCH_A1_W06_P1/PERSONAL_LAUNCH_A1_W06_P1.html": "3f5b85700c845da94513c47e91d201c598b56f1e7d62c502d88b8c8e30bb9e6b",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_HOSP_A2_W04_L1/VOC_LAUNCH_HOSP_A2_W04_L1.html": "8e60e2ea75e3275c7599bae8e17197537fb64468b957c5836efba00d7b97ba03",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_HOSP_A2_W04_L2/VOC_LAUNCH_HOSP_A2_W04_L2.html": "ca03308a6627e754de7a77d83f636025063fad8aa21c0f191c84464c758c7c0b",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_HOSP_A2_W04_L2/VOC_LAUNCH_HOSP_A2_W04_L2_Classroom.html": "d864297a3c57ec52d748556c5128691277a0c016389cb36729fec70a3027384b",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_HOSP_A2_W05_L1/VOC_LAUNCH_HOSP_A2_W05_L1.html": "53fd85c6908f0862c448d468a97bc5df8b2551ab6f4b8e0c5e13fc6af3647877",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_HOSP_A2_W05_L2/VOC_LAUNCH_HOSP_A2_W05_L2.html": "59ec8ce00d9e5c6a7970b31e33d8e82d358ac88c0e85ab7c5af0937482296aef",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_HOSP_A2_W06_L1/VOC_LAUNCH_HOSP_A2_W06_L1.html": "edfdd77c80ee7b8a26cf7202f6ce2e6f5610335af242e5ef2aed83aa089522b2",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_HOSP_A2_W06_L1/VOC_LAUNCH_HOSP_A2_W06_L1_Classroom.html": "545cfaf69863e0aa668ea294e217559f12e43eba4d3aef719ea46335fbe50cf9",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_HOSP_A2_W06_L2/VOC_LAUNCH_HOSP_A2_W06_L2.html": "7e54f00c0ec7e4d1f420e8b31fb4b50c1c69ec2d9d17259dca877743ced48967",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_HOSP_A2_W06_L2/VOC_LAUNCH_HOSP_A2_W06_L2_Classroom.html": "ad9e85c5984a149623b153503439099d7757059107bb0ad3d6ac7a705ace31cc",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_HOSP_A2_W07_L1/VOC_LAUNCH_HOSP_A2_W07_L1.html": "3984aaac6271de66e6f562b2f5b17871fa1cf03db3ec1d168abb238620285a06",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_HOSP_A2_W07_L2/VOC_LAUNCH_HOSP_A2_W07_L2.html": "5279c2bbf18992d8d59c903fbcc0dda8a560bed1dca948b8c9ce43a0c34058aa",
        "Vocational/Build/Autumn_2_2026-27/VOC_BUILD_A2_W01/VOC_BUILD_A2_W01.html": "18ec3fa9d6f8344c0ccb276946407538ed0ab1df648696608dd6c7f16743aaa2",
        "Vocational/Build/Autumn_2_2026-27/VOC_BUILD_A2_W03/VOC_BUILD_A2_W03.html": "c369ea1088713f34b7eaae3f5af08b862db20245b18f4807f9914e5ee76b3470",
        "Vocational/Build/Autumn_2_2026-27/VOC_BUILD_A2_W03/VOC_BUILD_A2_W03_Classroom.html": "7609db60c9ffcb1896b37b63551c47beea4fea09a0aeda0d5ac5fc4a436db636",
        "Vocational/Build/Autumn_2_2026-27/VOC_BUILD_A2_W04/VOC_BUILD_A2_W04.html": "2f46770ea00103f1aba55c7b044ca733470b7f33626f84ade6e3b0b1852586b6",
        "Vocational/Build/Autumn_2_2026-27/VOC_BUILD_A2_W05/VOC_BUILD_A2_W05.html": "06fe31a53a4462a0625e4bb01508de343bbcc7633085f2933fbb2d90f85b1ab7",
        "Vocational/Build/Autumn_2_2026-27/VOC_BUILD_A2_W06/VOC_BUILD_A2_W06.html": "36ff9d3c1e560a2fa3a514d3cea7450922140b1e1d9f5e845108e37a7572660b",
        "Vocational/Build/Autumn_2_2026-27/VOC_BUILD_A2_W07/VOC_BUILD_A2_W07.html": "6fc4ce7f11d6dba9b03f04c3827547972723f128ee198f34938d57e3bff52f94",
        "Vocational/Build/Autumn_2_2026-27/VOC_BUILD_A2_W08/VOC_BUILD_A2_W08.html": "d0bfe5c4d82cdbf7fb49b4b0eea033c4cbe65e1d7defd5bd29f4a58a93274c67",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_A2_W07/VOC_LAUNCH_A2_W07.html": "186abb7a212a4ce5af447b6590688f0dd5af22d646ce04601e042beb3430fbee",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_A2_W08_L1/VOC_LAUNCH_A2_W08_L1.html": "f36d7fb4e5819639767cd627a1779709d3d7f00152c668d39c6462e44788065a",
        "Vocational/Launch/Autumn_2_2026-27/VOC_LAUNCH_A2_W08_L2/VOC_LAUNCH_A2_W08_L2.html": "a75a50b647563adb992d86017284ba4999be3d2f3452661f57a6a27b182e0dc8",
        "kits/help/answer.html": "144cb4e1482ffa58f9f79f340b778f773dbf370fd9b9cbb5fa8e6c2f3f32c8dc",
        "kits/help/bridge.html": "5c9c08a5df787dc63b9ff6c8a5934a7364f145074392ef246d2856b4fa44e3e0",
        "kits/help/kitchen.html": "a186092140dcbd5091a74ccf667001d96b21ac925a350b84d02abe5659af52ae",
        "kits/help/safer.html": "770598ea64cf70b0653fd3ad1e1264e2c18c4383c5c8784703e6ce0786f5e6e6",
        "kits/help/calm.html": "dfe8660f56a3ea8432b93558c049a98469a8c839e11ba6c98acc3c339199affa",
        "kits/help/check.html": "f9598aa2e4c81eb06af19766145bfce9a03f863844a4cbe39461bc7d3fa88b9f",
        "kits/help/pace.html": "0f7a3ae7b162e8c26f24a5321335860c7f0117e4a987571f405f79b9dad7bd0a",
        "kits/help/gridmap.html": "f9bc09e9fe5630a7e05b12291a22a3335503a2a2e5cf772d8d6eafc4760191f3",
        "kits/help/snack.html": "87e46772c1ccd03b133083aa268dfd9ad6e98e92b3c05a66e95fb7faccac3ab3",
        "kits/help/weigh.html": "d0c5fbce6960648e37ab21ec4e843da6f1249d3c88da0fd8456bd6dfcd17dea7",
        "kits/help/index.html": "7418d99ef67d6d9e25ce266f678e2edf737b48bc169825ed30a9aeb0faf4c2b0",
        "help/index.html": "d67c8e340d39335e71de9684a75490c7819db9636fa13190416bdd0a2a6f4b92",
        "help/answer/index.html": "57c8960f569e197d5b8cf88debc4ea068fcfd1a1193a527c84e73e5c698a207e",
        "help/bridge/index.html": "9719f004337e5903101ac6f3e300348732077f9c530c0526f22b97dd10d51687",
        "help/calm/index.html": "fc1e97581382ea6ab5309bdc50e1e3e9565de34dd46b8e53e00a7f899b9a5395",
        "help/change/index.html": "8973b1b97e638111f27e5dda5a07b6be80ac1e6b0cd473fe6fcd43f83cda7683",
        "help/check/index.html": "fe9e3c65ed932632d1ff3a6ab7944b66464313bc7df73032cd85e98a50cf9325",
        "help/cue/index.html": "b504fbdbca0fc5c654eb1664b24ed61614672ddc9097f210ef67e360b5c6fa95",
        "help/follow/index.html": "ed28b55d070c0fae0d3e8a57021093d7d26f162a0ac84d5f02dbf8bc78d24c70",
        "help/toptip/index.html": "7c9c1592ed8272e43f14a7787428b888bb91a7306aa4d2ce7d03755ed51573ae",
        "help/roleplay/index.html": "007e47d9538ed0d33eb60d791d8285205f3fefbf58bb0b4fceebc785f4c4c619",
        "help/scales/index.html": "83286ac4ca4aa3b0f3ed7762646d3fc8dbb604b2b9ca96f30dd041abe4e4b182",
        "Revision/Autumn_2_2026-27/Last_week/Bridge_Works.html": "b60303e3bc8d5ddc3a78c6bc644811308e1c5a35d2c41931013d991aad380be4",
        "Revision/Autumn_2_2026-27/Last_week/Bridge_Works_Cards.pdf": "b0348bea523cfc0e597c5acaa7a973ec9966f9d58f838e7cffff2db7ced056da",
        "Revision/Autumn_2_2026-27/Last_week/Bridge_Works_Class_Sheet.pdf": "6ca9546d6802e6b9ea48edda4819f4980e6bb599aa396a2c1a2bf79243d0353f",
        "Revision/Autumn_2_2026-27/Last_week/Bridge_Works_Teacher.pdf": "6743ed9b586047618255caed84982c6ecf9842ff1ef5ff2e8614e6055ab16c0b",
        "Revision/Autumn_2_2026-27/Last_week/Countdown_Week_Offline.html": "ebcd6d42072f1fe3e9159f3a6234b79a2c3ec359ec5311825528f5d1d83b6e6b",
        "Revision/Autumn_2_2026-27/Last_week/Fri_09_00_Tutor_Count_the_Vote.html": "5bec190d46af6259e927fc639234a8a1802cc7005e5a5256034bab3a6816f89c",
        "Revision/Autumn_2_2026-27/Last_week/Fri_P1_LAUNCH_Careers_Invention_Desk.html": "e31d70e6d7b69aab5c6376e04007791e274e510a249dfe46583f3a3ffbd4d568",
        "Revision/Autumn_2_2026-27/Last_week/Fri_P2_GROW_Humanities_Before_or_After.html": "0a425a329b16c611b80b04cc3255600795ed44e316cc1cf71f14a337546d43c5",
        "Revision/Autumn_2_2026-27/Last_week/Fri_P3_BUILD_Vocational_Gift_Box_Line.html": "f1a1ff9274be99037551229354a12408b649e2b09b1f5e69a52493d44eb4069b",
        "Revision/Autumn_2_2026-27/Last_week/Fri_P4_LAUNCH_Science_The_Reveal.html": "997ec7696c0bd6a56d41f6b0051926c9eef2bb26415ab26a7ae8b758c34e413e",
        "Revision/Autumn_2_2026-27/Last_week/Mon_09_00_Tutor_The_Deal.html": "05ea78909b2d01b6fe8dd368c440b3c7d47ca0055d1c0f2d7c10ba5169cce8c8",
        "Revision/Autumn_2_2026-27/Last_week/Mon_P1_LAUNCH_Vocational_Fold_Off.html": "d59aaedfb17384c0216fbca9b7f97560d1f81760d43c11d91bc17b4a609a7311",
        "Revision/Autumn_2_2026-27/Last_week/Mon_P2_GROW_Science_Drop_Zone.html": "261a0626be45026cf3e21752927fbedeb7c6f0dde0817c07a591821d6e005d2a",
        "Revision/Autumn_2_2026-27/Last_week/Mon_P3_BUILD_Science_Drop_Zone.html": "ff18c5b5e2d97e0930a5af71abbf5f2fdd91a9b851ee788e8dcaebf4bae23cf6",
        "Revision/Autumn_2_2026-27/Last_week/Mon_P4_LAUNCH_Science_Reaction_Lab.html": "418b9438cc26073521b5da721d9c61f1e8c8cd3805c048954aa4c22a8a0f2000",
        "Revision/Autumn_2_2026-27/Last_week/Mon_P5_BUILD_Art_Mystery_Mural_tiles_1_to_4.html": "cb82cdb5a6bfee59aa638df403d3845c84fe6b08c301bfb1f7a4899896729843",
        "Revision/Autumn_2_2026-27/Last_week/Mon_P6_GROW_Art_Mystery_Mural_tiles_5_to_8.html": "c568c917e9f1f536dd07cf832ae44037b1c39edd08a75478715da2aa2e8c7571",
        "Revision/Autumn_2_2026-27/Last_week/Pupils_Quiz_Builder.html": "aac30a0b0ab77af98c0525103844d02a64fc348c77bc70c3fde27c0b9bf4cc87",
        "Revision/Autumn_2_2026-27/Last_week/Thu_09_00_Tutor_Wrap_Spec.html": "480004209ba935fd8787d0e44a97bd78d16b2ee9365e5db1a0191ffd9e566c1c",
        "Revision/Autumn_2_2026-27/Last_week/Thu_P1_LAUNCH_DT_Paper_Table.html": "6561296685875787ee3fe0757a4a2f55e3b793ac29330ebb8148a7445e630281",
        "Revision/Autumn_2_2026-27/Last_week/Thu_P2_GROW_RE_Lights_in_the_Dark_pupil_hosts.html": "fa4621aabb3ccbc24863ad5f60da1bea7eeb792dd66605f96734f9a61d2154c7",
        "Revision/Autumn_2_2026-27/Last_week/Thu_P3_BUILD_Humanities_Map_from_Memory.html": "00b481105f9b8b4454b65a08c69203fbcdaea86f04d9cd985002ddd372c53ab6",
        "Revision/Autumn_2_2026-27/Last_week/Thu_P4_LAUNCH_RSE_Price_Check.html": "ee5e16ea2905a19b97d3af865d11663c4f7008d3e7abbe4c879be8def5a327ef",
        "Revision/Autumn_2_2026-27/Last_week/Thu_P5_6_Community_Countdown_Finale.html": "860939ec771f013893d751ab215682b4e1e9b826b4d97d3b696bc443cc917004",
        "Revision/Autumn_2_2026-27/Last_week/Tue_P1_BUILD_Art_No_Look_Studio.html": "7a04851cdd3978160466e7ce19e88f46492b8740eed5034e9b4089d0061bee4e",
        "Revision/Autumn_2_2026-27/Last_week/Tue_P2_LAUNCH_Humanities_Map_from_Memory.html": "4bf4c7239ffbc012f9f1c1ac54c7a8441d07970629d34f772d9554811ed3eeed",
        "Revision/Autumn_2_2026-27/Last_week/Tue_P3_BUILD_Careers_Whats_My_Job.html": "c73074e97633fc8be330d5fe14cb9276198bb8e66cf5def3a2d1f616900b9b93",
        "Revision/Autumn_2_2026-27/Last_week/Tue_P4_GROW_Science_Ten_Sheet_Tower.html": "f0585b0088e142f99f348fbf2598f52f4d113b7c292a402e779ad2a644d82a1a",
        "Revision/Autumn_2_2026-27/Last_week/Tue_P5_BUILD_RE_The_Giving_Table.html": "5a87fc2f7006710c2d3927b484e3203a543641039f3160b55a288a71ff050327",
        "Revision/Autumn_2_2026-27/Last_week/Tue_P6_LAUNCH_ICT_Build_the_Pupils_Quiz.html": "59ff8bba4ca841c88bc679f68624b7469a0e0962e65fabdfd7187a6405c6777a",
        "Revision/Autumn_2_2026-27/Last_week/Wed_09_00_Tutor_Real_or_Scam.html": "27b1e5b812700d2d3ae2967244abd5dd42223e8cd0853109717720eca138d8b9",
        "Revision/Autumn_2_2026-27/Last_week/Wed_P1_BUILD_RSHE_Stranded_Station.html": "ca3c622b89ad7ea261ff5b58b0fd098974ad1460ee61e1d77fbf0db6b3d07f3f",
        "Revision/Autumn_2_2026-27/Last_week/Wed_P2_LAUNCH_Science_Trick_Your_Brain_Lab.html": "659cc914481f3a12ae74440b392e7ae88466847a14c66c9b06893dd1dacb58e0",
        "Revision/Autumn_2_2026-27/Last_week/Wed_P3_GROW_PSHE_Two_Truths_and_a_Fake.html": "a25d17f6f773faa87db0bf88555efcdc5e1aa09384c0dd9392e807f0b5757848",
        "Revision/Autumn_2_2026-27/Last_week/Wed_P4_BUILD_Science_Counter_Bridge.html": "39ca902531a9ba56fd9c335de4e0fc20c7bac8900fac6f10ac66cff1590c6684",
        "Revision/Autumn_2_2026-27/Last_week/Wed_P5_GROW_Art_No_Look_Studio.html": "c9c8dd194879f12198757f4fd4ee1c7f8e4685c17511157a390e6d54718a8fc4",
        "Revision/Autumn_2_2026-27/Last_week/Wed_P6_LAUNCH_Vocational_Portfolio_then_Order_for_Six.html": "f750031a82ee39b45e60556e896697b2f069ed71649d091dc9666d1c86129b00",
        "Revision/Autumn_2_2026-27/Mock_week/Bridge_Budget.html": "c291e20523a7ce2c7862764d8bbbd1d43d06b4a957eb1b7557266e405413b722",
        "Revision/Autumn_2_2026-27/Mock_week/Circuit_Fixer.html": "d9adbfdea013d2e4a297ef4dee3a132fd5259a817aee34b82b7de494c1931c5d",
        "Revision/Autumn_2_2026-27/Mock_week/Code_Breaker.html": "d3f707dd804faa65bfcfa5b1ae1735c49285398e70fa2c0da9b2a35256b7094c",
        "Revision/Autumn_2_2026-27/Mock_week/Lantern_Grid.html": "be4aed3e4e345693e9f467da85f672b9349239825c482b968c437279ee2197a7",
        "Revision/Autumn_2_2026-27/Mock_week/Loose_End_Challenges.html": "681134d104469aab869d713d332c03d8c74501dcf3182c5127493a0d01f51093",
        "Revision/Autumn_2_2026-27/Mock_week/Match_Up.html": "5a9f039729d60cce3d0081ff46e7e1e4ac73f7e50b6c4920d720dff6adf7ec30",
        "Revision/Autumn_2_2026-27/Mock_week/Order_Up.html": "a95ef12ab239528e59528d07c78854f66c8cb37060f7b2de2abdcaf059644dd6",
        "Revision/Autumn_2_2026-27/Mock_week/Pixel_Studio.html": "8412a00078f65721adab8ea6a84e12ee7bce3993b37c5aef17fb2765c67d1e5e",
        "Revision/Autumn_2_2026-27/Mock_week/Snow_Path.html": "4b9f0690feefa6f4364b459ff451a4c0828c92cc37ce1cb569f8dfcd07c430fd",
        "Revision/Autumn_2_2026-27/Mock_week/Target_Number.html": "ee876316580e206c2789215f9948ac3c2103868250f6e26e8f61c5d895d125fa",
        "Revision/Autumn_2_2026-27/Mock_week/Think_Deck.html": "92ed176b28ca09835cf886703da0daea9bd2d2dc6d982f521ef7828e407e2b4a",
        "Revision/Autumn_2_2026-27/Mock_week/BUILD_Sleigh_Rescue_Escape.html": "fb70b3a7ac813007600ef5e0fe4e27f616a5f3b9495d904252024b12372b440e",
        "Revision/Autumn_2_2026-27/Mock_week/BUILD_Vocational_Topic_Check.html": "11d3a633169cac0cb207e953c886fd762e1f58d3d77fd9a4299b7b3817ea1cf0",
        "Revision/Autumn_2_2026-27/Mock_week/Brain_Blizzard_Class_Quiz.html": "6315ec44c21ef4c3988c9c764edd95fc2d756895201e9f91430479aa4b0c3905",
        "Revision/Autumn_2_2026-27/Mock_week/Class_Showdown.html": "1131816f688bdcac53f5b3ac8aeec80f63a3f5b591e9b2d4941088a5f0699f37",
        "Revision/Autumn_2_2026-27/Mock_week/GROW_Humanities_Topic_Check.html": "94b050a84607441adbb1d4f953f1533acf83ea99eac21df5b13deab4010fa293",
        "Revision/Autumn_2_2026-27/Mock_week/LAUNCH_Careers_Topic_Check.html": "c5603dd2ae933ba4e7f22a47375f9dd351422c1b0b7ee3ff2500595398fdc7d3",
        "help/measure/index.html": "98cd55277a70a16bb2b16c39899c6d02a1d5903f84e606b25b939329beb2827d",
        "help/setup/index.html": "7cb7aa19b139184a1e26b822a7445340867845aad02b50177c1f68cf42f313ae",
        "help/gridmap/index.html": "55883c94d61fcd6821fcf9f3ac5ab7dbea12a619c17f2633dbd3b79b54d1de89",
        "help/kitchen/index.html": "9d026258373852884c41163358944b51dbe1b0f8b77dec4cced3e2a5a4f22a20",
        "help/model/index.html": "7a93916dbb9c64d439faf1b089c8d081a4fe244ce6b54be595a7502f28ed9d19",
        "help/pace/index.html": "341c1897711f3b22b9d0de9ada111e50d52d72178b6b163dc53f8d4920e19da7",
        "help/private/index.html": "6135aa99d6285de05f436575d78aad38969f9502c2deb4898c13121ab42bf76e",
        "help/record/index.html": "2d26ecebec6df49a69e7234931c5c5dfac3645906f1557d170862a765a1baebe",
        "help/safer/index.html": "e3b61008ac8cf8ac4b75f288ec2d98594eaed962354fff5b06c814cb9a967c73",
        "help/snack/index.html": "3ba12c04f22059f61c3645610b21d849be978c689a8ff016ada6ec6c51e09333",
        "help/source/index.html": "1f484a4bc4093f5812102ec935de0b3475e59a15e79249a6cb5e1b84914918f5",
        "help/testclue/index.html": "64de7192e0d5080ad25ee74d8b7d3ad90b5cb9c48bbf81298e8940f27a213ce9",
        "help/weigh/index.html": "d0430fcad318e2a672c125b2dcf6e2e1ea5ab4d6cd221f9e3d509a0a7cda97ef",
        "kits/help/change.html": "6cde324042f1599c8fbe3a4eadddd2f7455896bc33d1574e44b1b4c69c8e5b18",
        "kits/help/cue.html": "b4fab56b91abc9056c29a38a0b692b3cc0954a1a5c73a01488f93c2e1f7913de",
        "kits/help/follow.html": "a61af395a26099e4d2c2d6e4f695ed6ceca5cf8530b645807360b4e246167d21",
        "kits/help/toptip.html": "b119aa313a7141e7eab169b38d8369c77b67085a9fc794d86e11c4f77ec471ee",
        "kits/help/roleplay.html": "a0ec875f032dc9c72f4c27f9f5e4a42d370b5024cabd9049ff79594705ce8b0f",
        "kits/help/scales.html": "9bb068b0310141e83c4fd053dff9515581067acf6e06be77b7a625e283559d5b",
        "kits/help/measure.html": "e60dfb7099619ab8b9cf4075f2eb94d40137c89d8a27a7d1d3e7ab875f787aa3",
        "kits/help/setup.html": "eeb99ba9a477077c4eb087d213170536b2fc9ddbb37b6ea53c581f578e019c5c",
        "kits/help/model.html": "07ab98301aac18a2f1e8f3534a13c040198af9cdca40fc97dec6afcd9e8dc3b9",
        "kits/help/private.html": "d672375e7bf85dbe74fb055d17f962c67179d0cf88254a0c1146abc4f6c628fb",
        "kits/help/record.html": "59930189850d7ab90c5cd250fd1ec13b15495759393355fc4106367ae6d4a114",
        "kits/help/source.html": "1e2e3af88c619f6f7472b7a13972dba8bef2e825b2ea6c519a142db2853dbc8c",
        "kits/help/testclue.html": "40840aef0b895bbc51eff41a1496d2406069967e6ed0cdd70cff75abd40c41f4",
        # Frozen 24 Dec 2026 for the reviewed Spring Science evidence update. Match the standalone classroom set.
        "kits/class_tools/Catch_up_Tracker.html": "70560c324c81e9805409c52dd66069a52d7d0d61801903fa9d1f5ec4bf114680",
        "kits/class_tools/Class_names.html": "b06d62c7443d458ac968a90d7725d24b9ee042f8d11f2ccaffa7399f16d90689",
        "kits/class_tools/Class_record.html": "1a177cb26f569c3ae4718718ed1e5cad4570f961a1e7e46accccf2d46b906324",
        "kits/class_tools/How_to_use.html": "61238eb8ac5e9b5c19a92f7bdd54878a91d9e86ab61644f357f6a5dac358a4c1",
        # Frozen 24 Dec 2026 for the reviewed Spring Science evidence update. Match the standalone classroom set.
        "kits/class_tools/My_tools.html": "d92b64faa2d5eccff53bd437aace1c3ae63765cbd3ceb959b78b0b59b99114b1",
        "kits/class_tools/Practical_log.html": "cc5b36c5c13b483890a59edcf2ff712500fbf022bf0b1d4f3e263ede3ff654d3",
        "kits/class_tools/Requests.html": "17c4459bd02a6f8a6aaf1652b0db1c57580a415d31fb44a2f361a894d111c149",
        "kits/class_tools/Missed_last_week.html": "3cb2a5409e8759415ef5df746637522d9f1384d1b8ed52285c62aea621c912ad",
        "kits/class_tools/Quick_capture.html": "f90aa1058d1d9f6e59a3ad7c23f002833e54cf9bd0ac66a44a8f04ff51323bde",
        "kits/class_tools/Lesson_extras.html": "4dc981ca2602188b4fbf81451fdb5050d48a84f1bff9594eefbab01bb9fc9e06",
        "kits/class_tools/Retrieval_builder.html": "caeb0771af9339b512217b4b07df32ec21a500c4e76b55d0f4f72c2df6e297c0",
        "kits/class_tools/Coverage_map.html": "02593f2a21cca71265ac57daa8fba2a48651eb000d544db44aa5373f7d174c3c",
        "kits/class_tools/Spooky_Story.html": "00fe9fcad9af8784e8f49f6bb8cacb45cdc75ea5182716a8f7a95d948be97611",
        # Frozen 24 Dec 2026 for the reviewed Spring Science evidence update. Match the standalone classroom set.
        "kits/class_tools/Award_tracker.html": "93801988fd4bae9de58cebabb5bc1fce7b82cb9672b8a5c3b576c18be2b88725",
        "kits/class_tools/My_CV_builder.html": "1175743628145a8ce58715a02210fea95c85fd2981cd32a6fb000f42a53b786b",
        "kits/class_tools/manifest.webmanifest": "e261c5e32e376986d8a7119530bf0737e6e0d07c1904c70610798707a1e644a9",
        "kits/class_tools/icon-192.png": "30799ec2a540c07934eafb9505f17218a9b3c9da20a99849c35c3809a4e1a816",
        "kits/class_tools/icon-512.png": "ed8ef2ec50b51ccfede58a8f7695bdabb61969f38c46ced0d37007a2e1c3d7e5",
        "kits/class_tools/icon-maskable-512.png": "62780fd548528cc5949de1687aa55a00672c7a3cce4967afc1fa98b84b790fb7",
        "kits/class_tools/next/Award_tracker.html": "d837bec66d43abaa5b389e2b5468f3c884d9eac348361c3ba64cb5b4f156e30d",
        "kits/class_tools/next/Catch_up_Tracker.html": "76bd6be4d8dedd103bd772897487bec8ee8a44763fe4b932b1aab778efa8f712",
        "kits/class_tools/next/Class_names.html": "25f28e8c1dcab717bcd042e041c448c884e73a1d60f41087de88fb79cdd3c67e",
        "kits/class_tools/next/Coverage_map.html": "72e5fb159952aa175f1aec89a20b18f8e7a0e1e7607b78a73a3d490c42019dfe",
        "kits/class_tools/next/Lesson_extras.html": "edcf9569b72fd6b84f652ed9127f5b729ddaf19e5f323b5660b6b5b5cddfe0b6",
        "kits/class_tools/next/Missed_last_week.html": "44e50d1f190b7a2a8292157e1657bcf1a107ebd2ebefe436610f6e27a628934a",
        "kits/class_tools/next/My_tools.html": "17d1d8397a33d589677950cd6fa0bf600d68124da762a854294723072fbc6d0d",
        "kits/class_tools/next/My_tools_pocket.html": "17d1d8397a33d589677950cd6fa0bf600d68124da762a854294723072fbc6d0d",
        "kits/class_tools/next/Practical_log.html": "d6b699d81d70d46b3ddb492dc7833fce8872fe6b9bf831eeffeefc0e2daab07c",
        "kits/class_tools/next/Quick_capture.html": "63d47d6470f519d9797b02c760f0b03964932bc8dcfafbc0e3ba38596a20bc0d",
        "kits/class_tools/next/Requests.html": "467e67f9ef8874d9c4a534c3646546e2c476c3f7e63cb04e3f6be8cff855b138",
        "kits/class_tools/next/Retrieval_builder.html": "94090f2da56d114533243cc85a0ec1eee62b0fe9e0f765b5eaa358de1f7e8bc0",
        "kits/class_tools/next/icon-192.png": "30799ec2a540c07934eafb9505f17218a9b3c9da20a99849c35c3809a4e1a816",
        "kits/class_tools/next/icon-512.png": "ed8ef2ec50b51ccfede58a8f7695bdabb61969f38c46ced0d37007a2e1c3d7e5",
        "kits/class_tools/next/icon-maskable-512.png": "62780fd548528cc5949de1687aa55a00672c7a3cce4967afc1fa98b84b790fb7",
        "kits/class_tools/next/manifest.webmanifest": "7ce85e97cba77fd30bc9aa3590309289e11a2d658cae025c1a712f4360ae6821",
        "kits/class_tools/trial/Award_tracker.html": "51ed64bd78cfae614443199cb638d8a89607c889cb7e6c1f9d02c4174cb1894e",
        "kits/class_tools/trial/Catch_up_Tracker.html": "75a12ce59630d36b4272730bebea4fd8588900d15ed9e32a384c9763023bd2e6",
        "kits/class_tools/trial/Class_names.html": "b3108f5789beb9f6cd958263c908d2c5f748b03ee3c7fb7eef220e8eb7b7f4be",
        "kits/class_tools/trial/Class_record.html": "c68e88b1888c0899db238a3aecaeb30e65c9dfa37d17f0b03eb195fb202c422b",
        "kits/class_tools/trial/Coverage_map.html": "75b1fc04a8e472d22963f41e05b228bcd52e58fc114f93ce4b9f85e3566e4a40",
        "kits/class_tools/trial/How_to_use.html": "0783c3998fc95db02dd752dc6589ff202b43b65be3ae1b9727d92a778971361e",
        "kits/class_tools/trial/Lesson_extras.html": "6d623a451b177500a7dfc5bee87e616835c749d8d8349d8a34da7678456e8ce3",
        "kits/class_tools/trial/Missed_last_week.html": "ea8a6890ba3c0f5fde4fbbfdc7e2d370adb42962f5d9d2139ceadf4edaa940da",
        "kits/class_tools/trial/My_tools.html": "3d8797aad5ec1c3169a8d99605dd478dd0bce7bebd08940212b5d44dbc959ad5",
        "kits/class_tools/trial/My_tools_pocket.html": "93a4f3cd5ab08e36413ab74b009477ccea161cc2205ac9fb21c2065dd4d3ced1",
        "kits/class_tools/trial/Practical_log.html": "7c39cd2ac40f6640ce93f451959e6d345414a2279e32652cbdacff724931c600",
        "kits/class_tools/trial/Quick_capture.html": "c7cba41c9e464d5eb2f855bb72896b54e8e3cab7cda72a193284fe76e87d5ace",
        "kits/class_tools/trial/Requests.html": "858c65ae364cfb8d0e5950e1fad17c478fc5d2ff33e0b11e77a25cbabb70c0e8",
        "kits/class_tools/trial/Retrieval_builder.html": "bdca38fc6968c08c0a9b106ba82c81db178415e7b64352dfaad1c32b4ac5a517",
        "kits/class_tools/guide/How_it_all_works.html": "39be1e4e9650a0a57b80b0178bf0851892c97956962cd1ea9063b7e4989dbc5e",
        "kits/class_tools/try/index.html": "c61109252fdd2a6a8017d92e42abf71e3c2e38564ba407485e81950ff8fc72fd",
        "kits/class_tools/Pupil_overview.html": "c00c35d3351e5897077c198e865ac607af3980ab9fdfac882dc3abb220e957c7",
        "kits/class_tools/term_pack_A2.json": "8187b250d42f2910ae3f482bc6b69a5179e1279ad7e1db3dc67c50c7e4f62c08",
        # Frozen 24 Dec 2026 for the reviewed Spring Science evidence update. Match the standalone classroom set.
        "kits/class_tools/my_tools_sw.js": "adbf525eed7fc259730f2ea9641478ad7d2673174d1ebed40da2fda54ee17af4",
        "kits/class_tools/drive_oauth_callback.html": "9c65c4dcfdcf7f310de632f775ff5bfe7f98ce7f899a9207e1bb2d4a8555d782",
        "2 Physics 10/L2c_Ohms_Law_PhET_Take2 (1).html": "48e12e89b4377bae06c64543bc687068c9c9fab44aeb8df5ad5492237aa63098",
        "5_6 Local Choice/Rivers/L1b_Your_River_Your_Home.html": "0214768965079f1687ab605f90f41489223201cea3d79b5301ecf99f1641c573",
        "Art/BUILD_BRONZE_W1-W7_2026-27/BUILD_Art_Bronze_W1_What_Getting_Better_Would_Look_Like.html": "b6d37613e4ec6e4f5a763b19a3038624cb704a91f24c444c6a790b83de7230a6",
        "Art/BUILD_BRONZE_W1-W7_2026-27/BUILD_Art_Bronze_W1_Where_My_Art_Is_Now.html": "11245b4fb0fa29caffae0644cc04ce39f4547da161197eeff7d2230959cd5cac",
        "Art/BUILD_BRONZE_W1-W7_2026-27/BUILD_Art_Bronze_W2_Practise_The_Skill_And_Take_One_Piece_Of_Feedback.html": "dce82e723dd0e9c92b99947c2a4f3f5effc97e2f572b140818ae90979d5c4202",
        "Art/BUILD_BRONZE_W1-W7_2026-27/BUILD_Art_Bronze_W2_Practise_The_Skill_Session_One.html": "95316c9293d5f1676a2ac9756c6772daecd16bb8425c56cbab020fbfbe44bd27",
        "Art/BUILD_BRONZE_W1-W7_2026-27/BUILD_Art_Bronze_W3_Make_The_Change_The_Feedback_Asked_For.html": "c0482fac33405a80b3d3d6393456a35b359613f7c5fd3135e5cccf2125cfbb61",
        "Art/BUILD_BRONZE_W1-W7_2026-27/BUILD_Art_Bronze_W3_What_Improved_In_My_Own_Words.html": "5dc45479fcc73639b8ac9840e9f2b849d0c3a863992d50f3ea8f1ad8eaa558c5",
        "Art/BUILD_BRONZE_W1-W7_2026-27/BUILD_Art_Bronze_W4_The_Review_Frame_Before_The_Experience.html": "4591b1a784dd62ff2ad0a4dcb43e130129ff5337415a72df6fe2bcd1b132d66e",
        "Art/BUILD_BRONZE_W1-W7_2026-27/BUILD_Art_Bronze_W4_What_An_Audience_Member_Actually_Does.html": "7292cb1172c2f8adc5422929673a4661713d9c6bf9191ed816f7aaba54086843",
        "Art/BUILD_BRONZE_W1-W7_2026-27/BUILD_Art_Bronze_W5_Choosing_A_Practitioner_And_Saying_Why.html": "78e1ef336de18055afc5a0f9abbe3c53622ad70bc62147743bd84f1e01d33ff4",
        "Art/BUILD_BRONZE_W1-W7_2026-27/BUILD_Art_Bronze_W5_The_Experience_Captured.html": "7bb458cdc211f726037316aac2734b484f3a73fab6cc05983ad8cd003aa55ed1",
        "Art/BUILD_BRONZE_W1-W7_2026-27/BUILD_Art_Bronze_W6_Plan_The_Skills_Share.html": "44fc245e53e1a82806ca85f96df7d2fad74e95872b957de740fadf6b44cbf280",
        "Art/BUILD_BRONZE_W1-W7_2026-27/BUILD_Art_Bronze_W6_Their_Practice_Career_Life_And_Work.html": "5b1f39ce2a07e406a83997f0f1a92831625cd973d9ecef0ed3badf1dda63bfe2",
        "Art/BUILD_BRONZE_W1-W7_2026-27/BUILD_Art_Bronze_W7_Deliver_The_Skills_Share.html": "2d6f738f9c6c2332b01363bfcc96f9b8147b533ad8f034a6152f40b0b01928b8",
        "Art/BUILD_BRONZE_W1-W7_2026-27/BUILD_Art_Bronze_W7_Review_The_Share_And_Find_The_Evidence.html": "3cd47f485560279cc15749f30b84c682fd13460bbcb5d33aa39ba17eb3bc2210",
        "Art/BUILD_BRONZE_W1-W7_2026-27/SHA256SUMS.txt": "f563ce2277f28d2984e3f8433f343ded6d7f44aa4c35166d464abfcdd186b7be",
        "Art/BUILD_EXPLORE_W1-W7_2026-27/BUILD_Art_Explore_W1_Try_Drawing_With_Line.html": "9d3b561ac7b743f7c2fb8794fd76a43c1368624f281063299515f29ecd9db4e8",
        "Art/BUILD_EXPLORE_W1-W7_2026-27/BUILD_Art_Explore_W1_Use_Tone_And_Say_What_I_Learnt.html": "c209d73dcdab2a720c3b60b5aa40e95ad41d4e79a4b7e23a17f807f6794a6003",
        "Art/BUILD_EXPLORE_W1-W7_2026-27/BUILD_Art_Explore_W2_Build_With_Folded_Paper.html": "8256ebe0330e81a93b7bb780dcbcc095ddd9681811071c2b821dcb3a04d5c92b",
        "Art/BUILD_EXPLORE_W1-W7_2026-27/BUILD_Art_Explore_W2_Test_A_Join_And_Compare_My_Learning.html": "b53b0920623fadb95b6802cf39af1eb3f31f876fdf510c1d3888c150228586dc",
        "Art/BUILD_EXPLORE_W1-W7_2026-27/BUILD_Art_Explore_W3_Explore_An_Artist_Through_A_Live_Activity.html": "bbcfb4b182a2b627ef16b9c596e15e5e827a78241fd01a29f8d261db45070de5",
        "Art/BUILD_EXPLORE_W1-W7_2026-27/BUILD_Art_Explore_W3_Get_Ready_To_Explore_An_Artist_And_Organisation.html": "4341a28d0fb10f9adeae8a807c90a52421f82b25c5b71413120893ce57a78fc3",
        "Art/BUILD_EXPLORE_W1-W7_2026-27/BUILD_Art_Explore_W4_Connect_The_Artist_Organisation_And_What_I_Found.html": "c7bd40dee22fb9e7eeaab705755233dbedd198d6bf889e64f244a1c00624ec7f",
        "Art/BUILD_EXPLORE_W1-W7_2026-27/BUILD_Art_Explore_W4_Explore_What_An_Arts_Organisation_Does.html": "6d0f9836692b8856e2c820756591b5bd43408eb044d8c81751aa652bd3c09223",
        "Art/BUILD_EXPLORE_W1-W7_2026-27/BUILD_Art_Explore_W5_Choose_A_New_Artwork_To_Make.html": "0e0fd349e66c1d3bf79a5e5a0cc0c548afc65cb1b9d13213613cbd42c8927c8d",
        "Art/BUILD_EXPLORE_W1-W7_2026-27/BUILD_Art_Explore_W5_Start_Making_And_Keep_The_Process.html": "dff60ae200b0de762f763af8b5ddcc5038f14e718209c595af07308b26da3034",
        "Art/BUILD_EXPLORE_W1-W7_2026-27/BUILD_Art_Explore_W6_Develop_The_Work_And_Record_A_Choice.html": "a403a7dd6c727d8a832e5ac15f846f557ba8dbc4d5a79b5dada4b1efb966a184",
        "Art/BUILD_EXPLORE_W1-W7_2026-27/BUILD_Art_Explore_W6_Finish_The_Artwork_And_Show_Its_Making.html": "d1c9d1f417ad8e08a884b6a855b8158af2b9cf9a56314c1bbc65a5866871bba3",
        "Art/BUILD_EXPLORE_W1-W7_2026-27/BUILD_Art_Explore_W7_Look_Back_And_Choose_What_To_Share.html": "02da229af50bd45af4acb8c5be6f4d17e54b0e6df4d63dfd1154cf4a69555e80",
        "Art/BUILD_EXPLORE_W1-W7_2026-27/BUILD_Art_Explore_W7_Share_My_Enjoyment_Or_Achievement.html": "7fd1e4ef3eca7893cd5131698ab91a81b19c01156b4382fb988d03e363ff451d",
        "Art/BUILD_EXPLORE_W1-W7_2026-27/SHA256SUMS.txt": "eb05eec8765b8f6603e7c64c8d09dddb8a83e4ec9e3b6d86259be567c38bd4a7",
        "Art/BUILD_W1-W8_2026-27/BUILD_Art_W2_Create_An_Identity_Piece_Using_A_Chosen.html": "dfb0ca68c3b536cc255ac58efef4d41dec31d9cabfd8e32d675dd0fafa40a8d7",
        "Art/BUILD_W1-W8_2026-27/BUILD_Art_W3_Find_Out_About_An_Artist_Whose_Work.html": "8420233f6c2d2adbb00329e02b7c744c744eecbf779f563f1c2244a384672dd3",
        "Art/BUILD_W1-W8_2026-27/BUILD_Art_W4_Try_A_New_Art_Technique_And_Review.html": "6281f08074841734dde2d223258a7b9311caf57476b5e592ae9b481b00fe7ac4",
        "Art/BUILD_W1-W8_2026-27/BUILD_Art_W5_Add_To_My_Arts_Log_Photo_Comment.html": "325d0fbcc3cfa4cbd9e712289ec926f571d08c19010b9186bf6f7269d6abeec9",
        "Art/BUILD_W1-W8_2026-27/BUILD_Art_W6_Share_My_Identity_Piece_With_The_Group.html": "0cace23ab203635d55883ef7da07134d8212755c811a34d3bf613eb54222a754",
        "Art/BUILD_W1-W8_2026-27/BUILD_Art_W7_Reflect_On_Identity_In_My_Artwork.html": "61806cc09515a816c8a0c130fb2ba47aa2851cbdbe6ce9abde5dcf57c9581c8e",
        "Art/BUILD_W1-W8_2026-27/SHA256SUMS.txt": "161bb120ca1f66786c808231d5ec8116bea715b9ef94f9055b4ff90cbdcd608a",
        "Art/Build/BUILD_ART_A2_W1_Surface_Hunt.html": "339538821248bef1ebc5d19eb72f9d40ee280b8aada9ee8eb843573b151dc5d8",
        "Art/Build/BUILD_ART_A2_W2_Arts_Inspiration.html": "158a1331ece4863131ec8958990006230104dec2963468474d66472e7908219d",
        "Art/Build/BUILD_ART_A2_W3_Stencil_Lab.html": "dbfe4cbffff8ca72d46cba25747ecab634b59a91d770bfecf942730e35a5c3ad",
        "Art/Build/BUILD_ART_A2_W4_Audience_Week.html": "e3b298017df450e360708e0f8755d957ef2b2e12ee688b594d99bdff401df054",
        "Art/Build/BUILD_ART_A2_W5_Layer_and_Combine.html": "e0e2c197e6e15df6596ece38229763de8f7be486791d26b6c16b8231a2aa052a",
        "Art/Build/BUILD_ART_A2_W6_Resolve_and_Edition.html": "2973a14fbc8e1407ff226c824e1ed93f8229fe07b931988eb37abec16c0cf564",
        "Art/Build/BUILD_ART_A2_W7_Bank_It_and_Plan_the_Teach.html": "3f6e1712608e4dc0e614a1717ed704e40b77b44e6f33bd09a20f1a73a99c5539",
        "Art/Build/BUILD_ART_W1_The_Local_Canvas.html": "4c1469b91afbbd0f91f4ee936fb8ef16e402f98023d9b220205aa5804648bd49",
        "Art/Build/BUILD_ART_W2_Artists_Makers_and_Connections.html": "8cdfc05acbe4bb70cabfc3971496c7b47db38b53b90e2e7b43fce6aead7d459e",
        "Art/Build/BUILD_ART_W3_Industrial_Surface_Skills_Lab.html": "d8921d76e7dd442fcee49747ada2af2e3a8626cb1d692a261547a3766dd41641",
        "Art/Build/BUILD_ART_W4_Build_the_Brief.html": "c6f22439bc315bf7ced65f7330b6604bc44cd7412271bec76e654d8c755fabee",
        "Art/Build/BUILD_ART_W5_Critique_Test_and_Redirect.html": "67c6a93fcfb52906a08a55f61161d92a2e7196c3e2fbc88c597dbf4e433fa3d9",
        "Art/Build/BUILD_ART_W6_Resolve_the_Artwork.html": "25ffce048eb1e6536c1e74358dd3fe3c6df0c4af218c8f0e5ba92463ff7ba87d",
        "Art/Build/BUILD_ART_W7_Curate_the_Showcase.html": "74a3e3657da1b120b7aa73a1ca2e7d78e6db657d378f2c410f65fa0e3a8f980f",
        "Art/Build/BUILD_ART_W8_Share_Reflect_and_Close_the_Loop.html": "0b83969558609f5872f3ebeecc31c58e1e7abbcd0067590e214646ef0e2e6faf",
        "Art/GROW_SILVER_W1-W7_2026-27/GROW_Art_Silver_W1_Choose_My_Arts_Challenge.html": "1eda166f6a26c5c7ff12e78bb08d973071be932600f225c838301424c16cb675",
        "Art/GROW_SILVER_W1-W7_2026-27/GROW_Art_Silver_W1_Make_My_Own_Action_Plan.html": "b67f63ff43afce41d9f4a18d49fd3bb68ae3b84d0a283cb13a84db56e98e127d",
        "Art/GROW_SILVER_W1-W7_2026-27/GROW_Art_Silver_W2_Experience_Review_And_Share.html": "f09d581bd6e79eb2f564372762cf878de6d0ebb2f543a4b91a035dcef173413f",
        "Art/GROW_SILVER_W1-W7_2026-27/GROW_Art_Silver_W2_Try_Record_And_Refine.html": "6a93e2370ce262b5c7216600882fb6efcb91093f442c90ead421c1236cd8f361",
        "Art/GROW_SILVER_W1-W7_2026-27/GROW_Art_Silver_W3_Compare_The_Reviews_And_Judge_Progress.html": "d1e902112f1dd05066ea9c73703969b9963aa2e66e93c176775111cb32b6a01f",
        "Art/GROW_SILVER_W1-W7_2026-27/GROW_Art_Silver_W3_Meet_A_Practitioner_And_Trace_A_Path.html": "728467fe97972be58a69f3dc7af6b8418d239ca1d356d7658aba1195c8d25df3",
        "Art/GROW_SILVER_W1-W7_2026-27/GROW_Art_Silver_W4_Make_The_Practical_Plan.html": "2b3a51575a1c1e9c6ae7c8d361499a1f8cd1600fa0c710d3267fa20b78ba0238",
        "Art/GROW_SILVER_W1-W7_2026-27/GROW_Art_Silver_W4_Plan_My_Arts_Project_And_Role.html": "1f3887dd32525632245075995a513a7ada5b8fdb260699c5b6a14877eeccf0bb",
        "Art/GROW_SILVER_W1-W7_2026-27/GROW_Art_Silver_W5_Lead_The_Project_In_Action.html": "60d01b315261f4cdfe9f897f89acf4b1c5fa3b362b23099de9fdea41480b5037",
        "Art/GROW_SILVER_W1-W7_2026-27/GROW_Art_Silver_W5_Test_The_Plan_With_The_Team.html": "61c11833b7c52031b618c46d742f953c90cd7e8795672fca5f6eeb671e7c5d28",
        "Art/GROW_SILVER_W1-W7_2026-27/GROW_Art_Silver_W6_Continue_The_Project_And_Adapt.html": "25e54775a24a6ec79c57961494bd97a1c56b9cde96279e189096b2b10a63220d",
        "Art/GROW_SILVER_W1-W7_2026-27/GROW_Art_Silver_W6_Work_Well_With_Others.html": "040f15d91f3db5aef3d99ca5042d8575daf943a54c0980072948c38843b55b20",
        "Art/GROW_SILVER_W1-W7_2026-27/GROW_Art_Silver_W7_Find_The_Evidence_Across_Both_Units.html": "d4b2b9cde0e56bdd39e241e5dc36a848b21f3f54a50781073019e3776f580451",
        "Art/GROW_SILVER_W1-W7_2026-27/GROW_Art_Silver_W7_Review_My_Leadership_Project.html": "d2522c0eb00ca785f18fddaf8388a4035e95e2f439c140ab45d1d45682aa4672",
        "Art/GROW_SILVER_W1-W7_2026-27/SHA256SUMS.txt": "00d729085c819528e60c94dd18372b9ce675906d56bf498a25216aff637bfc65",
        "Art/GROW_W1-W8_2026-27/GROW_Art_W2_Develop_A_Skill_And_Record_It_In.html": "cfa7d71121af5877f5c2f5645326febeacf0305f07b8b68cd2c38830af0cf23e",
        "Art/GROW_W1-W8_2026-27/GROW_Art_W3_Plan_An_Identity_Portrait_Or_Piece.html": "92de8c588e36689b13ced1a9d6f1bddff5f33c64b5a527a0c95e95ed841b89d8",
        "Art/GROW_W1-W8_2026-27/GROW_Art_W4_Create_My_Identity_Piece_BHM_Artist_Inspiration.html": "06884d242383f324793c6a1b46429666366853daf92231c5030c7cc9657b2aaa",
        "Art/GROW_W1-W8_2026-27/GROW_Art_W5_Review_And_Improve_My_Work.html": "eda631857a571f7f68bcdf4333bb06ad9115b503cba712a6acfe317e5074d558",
        "Art/GROW_W1-W8_2026-27/SHA256SUMS.txt": "43db716f8a33de665d620bbb18dbcf5d47371e807f71567e31e473984c80e858",
        "Art/Grow/GROW_ART_W1_The_Local_Canvas.html": "eed1d9a71d198d4071e0d9c6493425e09de3d32fa28f94e6216bda8ef18964b0",
        "Art/Grow/GROW_ART_W2_Studio_Skills_and_Safe_Practice.html": "836e3bd38a4b8a59450bb339f9c864451f7f37ab35ebecbe41888aa7c9bd008f",
        "Art/Grow/GROW_ART_W3_Independent_Studio_Challenge.html": "e851fc1358736ecf820274a49b13526a126cdc83ab833c4adfc3a92ee4ab79ac",
        "Art/Grow/GROW_ART_W4_Arts_Event_Attend_Capture_and_Review.html": "1eb4e722bd25af2a7c13e944cea911b1afba6ec013f1483a974db5c1607871d2",
        "Art/Grow/GROW_ART_W5_Practitioner_Career_and_Inspiration.html": "2da622d4b61b8968e3d7f4e0a3d6268da6fee1ac43d3750fd465eb883abb9f0a",
        "Art/Grow/GROW_ART_W6_Plan_and_Rehearse_the_Skill_Share.html": "66f35878afe642101272ec0ef47b75f8b6d562d44b038f4704e1f3db3ec4ffc3",
        "Art/Grow/GROW_ART_W7_Deliver_the_Skill_Share_and_Curate.html": "8438ef2bbd9c8717ece528d605a475d636514ec33641f66966b6fcefcc3f7fb5",
        "Art/Grow/GROW_ART_W8_Reflect_Audit_and_Close_the_Loop.html": "7f02df93d266e30da34c7d2ce98d9123534c7245c024c5bd4ff81c546bc75cd3",
        "Art/LAUNCH_W1-W8_2026-27/LAUNCH_Art_W1_Set_Arts_Development_Goals_Silver_Gold_Unit.html": "737cf7f50316007cb24c5cd06830739a0fe825a59e9bfdff2b1b22ab7f7786ab",
        "Art/LAUNCH_W1-W8_2026-27/LAUNCH_Art_W2_Develop_A_Skill_Document_Progress.html": "8f8c067ed3a7d810dae6940e4f1f8d4528f5f8ba456774324649e1c3c67ddead",
        "Art/LAUNCH_W1-W8_2026-27/LAUNCH_Art_W3_Research_An_Artist_Practitioner.html": "87b4dc295212b2b065d372867dad3856c1c47e4afed066665b31dcaf858ca1d8",
        "Art/LAUNCH_W1-W8_2026-27/LAUNCH_Art_W4_Refine_Technique_With_Feedback.html": "a85a887d80a851942284cdf72468df1c1ba8c4fb49b96eadc551d9a3b0d383cb",
        "Art/LAUNCH_W1-W8_2026-27/LAUNCH_Art_W6_Attend_Experience_An_Arts_Event.html": "94465dafdc426486c9b04f7d041abeeed66204048afde34c8dcfcac8867a9f5c",
        "Art/LAUNCH_W1-W8_2026-27/LAUNCH_Art_W7_Begin_A_Critical_Review.html": "bca00b03ca5909124623de42e2ed5a5bf81b41e8cd975bcd8917d06d8583c28c",
        "Art/LAUNCH_W1-W8_2026-27/SHA256SUMS.txt": "f8972ba9800f1b859fd0833e3faf0c71364b8bf3a722e9fd93b0fd79385088cc",
        "Art/Launch/LAUNCH_ART_W1_Frame_the_Local_Challenge.html": "cc76f69a10107a7d269eb1b4eda34637d3b600158a49a6d100f5f60d5204ce86",
        "Art/Launch/LAUNCH_ART_W2_Practice_Careers_and_Pathways.html": "cffdeb39088fa660d28019b79e3f6fa82d16ed6355de91100a16880a9e3852aa",
        "Art/Launch/LAUNCH_ART_W3_Implement_and_Critically_Develop.html": "314014b5199795c553a8469df3b787a1fa6541cc36afa8980b96f707efbed16d",
        "Art/Launch/LAUNCH_ART_W4_Arts_Experience_Attend_Analyse_and_Share.html": "f1419022f886f7810c2901bdadb6bf5ed9a8a1fab04022501430dd179a5dac93",
        "Art/Launch/LAUNCH_ART_W5_Design_the_Leadership_Project.html": "d3b6f8aac4339694478b928f5e94931be6a03341a6b00c189170fbee97282171",
        "Art/Launch/LAUNCH_ART_W6_Pilot_Lead_and_Adapt.html": "7b8f17acd721b0c9013feaf94fdc0b111f611760c355ffe2a3127b45b3c4576c",
        "Art/Launch/LAUNCH_ART_W7_Deliver_and_Curate_the_Arts_Project.html": "8b95a1523df6ce6cfb13c729ff84db5304b4e66645c07ba4c037dcda8ac1725b",
        "Art/Launch/LAUNCH_ART_W8_Review_Influence_and_Portfolio_Audit.html": "38a82dea16a6843b1f9b0381047fd439eca0524d4137753fc3aa3a7a9a23cb36",
        "BUILD_ASDAN/Autumn2_W1-W6_2026-27/BUILD_ASDAN_A2_DUKE_W10_One_goal_useful_roles_Classic.html": "95eb932fe8de3fab5415b3af83a7b888fd0f3c50b3b7da5b4b465c27fa4ffc41",
        "BUILD_ASDAN/Autumn2_W1-W6_2026-27/BUILD_ASDAN_A2_DUKE_W9_A_small_plan_that_helps_Classic.html": "94bb6bff17411d17befa0920aa52c404092be12ef1483a484c7e05314be68ac3",
        "BUILD_ASDAN/Autumn2_W7_2026-27/BUILD_ASDAN_W15_Sign_It_Off_My_Evidence_Folder.html": "7e649d9391d147a5aedb20bf4036e4401654390cfacbe5dea3cbb30db997ac43",
        "BUILD_ASDAN/Autumn2_W7_2026-27/SHA256SUMS.txt": "1739fa3d40019eb3861f7c1ddaed34ee5ed72166773c5a1b3b708bf906960eaf",
        "BUILD_ASDAN/Autumn2_W7_2026-27/START_HERE.html": "fea60a87f834f56a6704ab0efd43aa7c18f451a7c1be0f9f8f2f868507bd325c",
        "BUILD_ASDAN/Careers/CAREERS_W1_My_Strengths.html": "a7015886e35b94e947bd3c43885773f61001518aa8c2f7ec5b0e7d69aeaf1055",
        "BUILD_ASDAN/Careers/CAREERS_W2_Jobs_in_My_Community.html": "ed23aaa51f21bc4fe93231eee6a887500344fbb1f8ed48719f11124b2533f46e",
        "BUILD_ASDAN/Careers/CAREERS_W3_Skills_Employers_Want.html": "0278c3561b8649ef3a868fd1ad6270940d49f53633ae87293ff6c0f5794c957c",
        "BUILD_ASDAN/Careers/CAREERS_W4_Routines_and_Reliability.html": "6cf196cb6c7995433743c9bae1fcf83ddc6067ae07890c782d75ecb8bb886355",
        "BUILD_ASDAN/Careers/CAREERS_W5_Applying_Myself.html": "4f9e595fc7823ab0334dac07a9ecc5d34f1695ae52cec1d23464484b88aa9aa1",
        "BUILD_ASDAN/Careers/CAREERS_W6_My_Career_Profile.html": "98d9f77a73d66d4ce7f298545057138e3dc2b392596cb5f20ae2ed1594604121",
        "BUILD_ASDAN/Careers/CAREERS_W7_After_Year_11.html": "04829ce9eddb6eb3052301bd369dfae32b2d911229e43fc32346582af06af344",
        "BUILD_ASDAN/Community_Project/COMM_W1_Choose_Our_Asset.html": "47cb7636584674851ef1f5e8b7c1c240428759c17c612a3f138fea0c65c638f9",
        "BUILD_ASDAN/Community_Project/COMM_W2_The_Site's_Need.html": "47cb2f375afd7e5f67c62c7ed044056364c8303309f65ba04eda57fd09c265e8",
        "BUILD_ASDAN/Community_Project/COMM_W3_Our_Team_Roles.html": "18fb5fa01e9b94b6807ca01387cced48b45780796279cd3ef37b9f4cb038e42c",
        "BUILD_ASDAN/Community_Project/COMM_W4_Partner_Update.html": "6634080a9430bc9fe3dc7a0861b53be4c478c3cedc8fa096dad447ff4212b7e1",
        "BUILD_ASDAN/Community_Project/COMM_W5_Plan_the_Handover.html": "95e4769ae08ee41470e773ae5ae47c290706299fe6118feab36a391d9bbfffdf",
        "BUILD_ASDAN/Community_Project/COMM_W6_The_Handover_and_Its_Benefit.html": "5d2d3f54725932e76536fc523ee22427d9257d7a5074d79b2d56ac1130fd7d5e",
        "BUILD_ASDAN/Duke_and_Enterprise/DUKE_W1_Choose_My_Challenges.html": "4d296809d008c7fa3b1f3c3cf3e9561e494c81aec467feed94b63dfef1b9eefb",
        "BUILD_ASDAN/Duke_and_Enterprise/DUKE_W2_A_Kindness_Challenge.html": "a17fe7ff8b69c1bc0e00c193369ead3e6f7124dd2ddaac2fc4715726419715ac",
        "BUILD_ASDAN/Duke_and_Enterprise/DUKE_W3_An_Eco_Challenge.html": "92dbef1c03c79238188c3c6fa09703a0b20b116012e297832c6aeb1bae44bc0c",
        "BUILD_ASDAN/Duke_and_Enterprise/DUKE_W4_An_Independence_Challenge.html": "b3c64ea848bbfdeb7b7fc943925f686f6b57350ba165be3676dcbc211b17d44d",
        "BUILD_ASDAN/Duke_and_Enterprise/DUKE_W5_Our_Social_Enterprise.html": "7a1c42a4d8ddeb22c7b2f37200ff496e3e3a32b05dacd622eb039eefb004bfa3",
        "BUILD_ASDAN/Duke_and_Enterprise/DUKE_W6_Pitch_and_Reflect.html": "8d61419b18ef9a70541fc562724cdb6ca3e99f08dd68d0c5215371ebc406ef3a",
        "BUILD_ASDAN/FoodWise/BUILD_FOOD_W1.html": "dd03a6bf9ae896637fc53d87173ce1a67e23b98b6302e7750539811d4d6671ec",
        "BUILD_ASDAN/FoodWise/BUILD_FOOD_W2.html": "5460f97250d8acedb2d46306bf5f734d08042cc609581cdbf722dcb7d7cbcacd",
        "BUILD_ASDAN/FoodWise/BUILD_FOOD_W3.html": "658baa0398338745686ba7bce339796221e463c80386dd39b263e5c8ba37a030",
        "BUILD_ASDAN/FoodWise/BUILD_FOOD_W4.html": "643bbb06469430f498c8e9b841e5f5c2cbfaebe2cc79321ce0c741b087f72136",
        "BUILD_ASDAN/FoodWise/BUILD_FOOD_W5.html": "631b4db47a510a9fa261f904777e3f7cea666dc3abcd89d3f0daadb9056c97fb",
        "BUILD_ASDAN/FoodWise/BUILD_FOOD_W6.html": "cc7b40a6dca208eb8bb10ff121f53a9b228c52a5bb9823df2a7cfa6a0980e1f9",
        "BUILD_ASDAN/FoodWise/FW_W1_Food_Groups.html": "9e3cb1125eebb5465f76ecf7491261c57a9e0dbe27474a7cf82ca4a061351589",
        "BUILD_ASDAN/FoodWise/FW_W2_A_Balanced_Plate.html": "356b7328fe54d8424af7660158a62a1698192a68bd7a7c09b12e314fb47bf148",
        "BUILD_ASDAN/FoodWise/FW_W3_Reading_Labels.html": "50240e24e8203b1703c7dd02136b24fe335d3f9390261081b825195b180f3dd5",
        "BUILD_ASDAN/FoodWise/FW_W4_Kitchen_Hygiene_and_Safety.html": "60b132b246432cf2f10caf35c5d0ed3d4dc48dd67fc7bf292f7d86ea6b7fcadb",
        "BUILD_ASDAN/FoodWise/FW_W5_Prepare_a_Healthy_Snack.html": "78dacdaf36b7f2f8060fc3f1863294e318a3762b9f034e90514d58243b1b44c9",
        "BUILD_ASDAN/FoodWise/FW_W6_Plan_a_Healthy_Meal.html": "204abea669a016088af3269eb9282e984e3db032fc464e3d33e1699b0355e067",
        "BUILD_ASDAN/Living_Independently/LI_W1_Where_Money_Comes_From.html": "0ca5b00b80221da09991d73aa9d9b7badc1d1e24d1e2850e8e21a841463fd2d9",
        "BUILD_ASDAN/Living_Independently/LI_W2_Notes_and_Coins.html": "886e533da2ca72fc42eed272c5aaf5e783fe89c3dcd728aeedf004c1fe03c3c6",
        "BUILD_ASDAN/Living_Independently/LI_W3_Needs_vs_Wants.html": "5f63edcbb931d979eca0231a9f24ad5313ce0f72ff14db7b7a17e8a6d0a57784",
        "BUILD_ASDAN/Living_Independently/LI_W4_Everyday_Prices.html": "b530374f41379c02aa6b658410f63a7031e8677b3ab29671a270877bbdefa6a6",
        "BUILD_ASDAN/Living_Independently/LI_W5_A_Simple_Budget.html": "d2c61c449af3bcbcfee095c9dda68bc55581ae01162cb93c243e6db06c00e450",
        "BUILD_ASDAN/Living_Independently/LI_W6_Shopping_and_Change.html": "daa343304309e08a6d0c2f52135186dd321986ca8a75c1d0565d174c2309daa5",
        "BUILD_Estate_v3/Art/BUILD_ART_W1_The_Local_Canvas.html": "2478abfddf370b9bafba32cad43aa6ca8434106fbe8b2b5a91d78aa13ccf9ae3",
        "BUILD_Estate_v3/Art/BUILD_ART_W2_Artists_Makers_and_Connections.html": "d9b144ec87235539e79cc10e5dbe5c79c809a625fac7dc476f4db6c662a74b2e",
        "BUILD_Estate_v3/Art/BUILD_ART_W3_Industrial_Surface_Skills_Lab.html": "49fb2a1f36c24a285cd0f96c1083feec418e0a39b3859a00aab95ef0c1eebf72",
        "BUILD_Estate_v3/Art/BUILD_ART_W4_Build_the_Brief.html": "072939da128032dc05cf30596cbc0e184445713e026910c158ff6ebfdaf2c052",
        "BUILD_Estate_v3/Art/BUILD_ART_W5_Critique_Test_and_Redirect.html": "ea8eceac8755d902afad0e036b9572ea18af816714b0c339e7cef11991d388db",
        "BUILD_Estate_v3/Art/BUILD_ART_W6_Resolve_the_Artwork.html": "5f37e23a7d589faa61ead44e6311234fbf767c219004652e49f8b6a7f66aa85d",
        "BUILD_Estate_v3/Art/BUILD_ART_W7_Curate_the_Showcase.html": "e2b469df7aed0e7bbcc05255bff8eff4cce5bf50ff93c9dd7913dba127dcaa79",
        "BUILD_Estate_v3/Art/BUILD_ART_W8_Share_Reflect_and_Close_the_Loop.html": "684307184a417654b84b52dd36386b8a3cea591db27e7f2e1e3fc074067f0ec0",
        "BUILD_Estate_v3/BUILD_Life_Skills/CAREERS_W1_My_Strengths.html": "325c07c13e11593ed1fa9c37615500037c464803a1633648c0131c8b2912b09f",
        "BUILD_Estate_v3/BUILD_Life_Skills/CAREERS_W2_Jobs_in_My_Community.html": "6cac5ae8a31075e534855d526d713c985f4320adca184d77791b0958fcc5ec7a",
        "BUILD_Estate_v3/BUILD_Life_Skills/CAREERS_W3_Skills_Employers_Want.html": "242571e5291c6f3978b556df4d44fad85f239d71c8378a36208a1be34c88c07c",
        "BUILD_Estate_v3/BUILD_Life_Skills/CAREERS_W4_Routines_Reliability.html": "46a469a2957f642d7d13e9e2f3c7806f68098db6c871785481ffdc581c1c7b2f",
        "BUILD_Estate_v3/BUILD_Life_Skills/CAREERS_W5_Applying_Myself.html": "f55e4b7b12edc6398d305eb7b61774e4c77b252ea45b70397cb569dcc68ce6d8",
        "BUILD_Estate_v3/BUILD_Life_Skills/CAREERS_W6_What_Happens_After_Year_11.html": "b958111204e065a2fc3b93c212f64a0da7bb610b5d899b664176d3a2c752104a",
        "BUILD_Estate_v3/BUILD_Life_Skills/CAREERS_W7_My_Career_Profile.html": "eb4b1a21953d706e5e0a0b1e7352620b82197c3e161e388e5b369175d73f0fba",
        "BUILD_Estate_v3/BUILD_Life_Skills/COMM_W1_Choose_Our_Asset.html": "c9bdcc07fd3ca11032ac9a69a519a57db0c9d8174380c755820a8000c2a2bc1f",
        "BUILD_Estate_v3/BUILD_Life_Skills/COMM_W2_The_Site_s_Need.html": "3af4c1a13c469bfbd0b55d6e007e0129792c3c7620199224ccbfcb5d8b4f5ae1",
        "BUILD_Estate_v3/BUILD_Life_Skills/COMM_W3_Our_Team_Roles.html": "da77e8f0ccacd9d55a70c9b357cefe5c48b3477dfd6431a73168c47137f868ba",
        "BUILD_Estate_v3/BUILD_Life_Skills/COMM_W4_Partner_Update.html": "852d028d33498343d6417ddda65f5b80604e3a7235013219fd95fba58c784ec8",
        "BUILD_Estate_v3/BUILD_Life_Skills/COMM_W5_Plan_the_Handover.html": "530fc8cba46caa268f2221ac2665ca08059414a4a18426b2366286734f602934",
        "BUILD_Estate_v3/BUILD_Life_Skills/COMM_W6_The_Handover_Its_Benefit.html": "ec28104e7baa84c86ef252d6711f74b4f4b8446a54931bcf27cc7632f81b0354",
        "BUILD_Estate_v3/BUILD_Life_Skills/Challenge_W1_Choose_My_Challenges.html": "14eed52d18753f82d1f770b8f8f30642033df20e1de55761169b0bd205abd860",
        "BUILD_Estate_v3/BUILD_Life_Skills/Challenge_W2_A_Kindness_Challenge.html": "55e3bbfb6cf523c5e424cf52fa7245bab23a34dbddfefdaad03c3568e2d5b13a",
        "BUILD_Estate_v3/BUILD_Life_Skills/Challenge_W3_An_Eco_Challenge.html": "5c0e3fea4b006ab9f35cc722647c66a93545f9883ba3323f0c70004dca0c0d94",
        "BUILD_Estate_v3/BUILD_Life_Skills/Challenge_W4_An_Independence_Challenge.html": "a50e32cdb168e287a73f41140d2d7667a2fcee0b399e9603a06f82f2b7d38b36",
        "BUILD_Estate_v3/BUILD_Life_Skills/Challenge_W5_Our_Social_Enterprise.html": "dbe1f5592bcb629e3a287887256801692b91db27a313a07c4c825f1bdfa5f12f",
        "BUILD_Estate_v3/BUILD_Life_Skills/Challenge_W6_Pitch_Reflect.html": "3288ac9931fde25c6c7a9b2c2375c254522d5f55602506993eb1ec5531516680",
        "BUILD_Estate_v3/BUILD_Life_Skills/FW_W1_Food_Groups.html": "6a7a95a220131007104cf96c9fbb3b293dce466e04ecb6bb1b773776d1c74671",
        "BUILD_Estate_v3/BUILD_Life_Skills/FW_W2_A_Balanced_Plate.html": "2225a71f3e4c74284cd286b0f668ca5fc8a90c88deff4b0b3f52eced37a4833d",
        "BUILD_Estate_v3/BUILD_Life_Skills/FW_W3_Reading_Labels.html": "f8aeca1cd4ecbbfcb5f6046b8edbcc6f339f6b862d3cfb323318afd977c14f23",
        "BUILD_Estate_v3/BUILD_Life_Skills/FW_W4_Kitchen_Hygiene_Safety.html": "9d113e1aab51fa1e7376ea2467f90598dccb8fcff31090a52ff2520e585df576",
        "BUILD_Estate_v3/BUILD_Life_Skills/FW_W5_Prepare_a_Healthy_Snack.html": "b69e19bdbe8e84a9a4cc76e6e6dcd6c383811eb875ca2b277256bfd0450be0f2",
        "BUILD_Estate_v3/BUILD_Life_Skills/FW_W6_Plan_a_Healthy_Meal.html": "eb34d4e1e6601579d77facca0363622ce77dfee00d9609d061382879b476950a",
        "BUILD_Estate_v3/BUILD_Life_Skills/LI_W1_Where_Money_Comes_From.html": "0694757508a1f0dce41666bee01f5a54a24f52d75c4df53abd913228e7311650",
        "BUILD_Estate_v3/BUILD_Life_Skills/LI_W2_Notes_Coins.html": "ae731b8e2de49f3682336c84cb068ab2d4e3751664f63045788a0bc06bff4dbe",
        "BUILD_Estate_v3/BUILD_Life_Skills/LI_W3_Needs_vs_Wants.html": "a18a76c7d9238c5f7432f7958a24371f3659a1c4b038bbc9c99c335853bd2ec8",
        "BUILD_Estate_v3/BUILD_Life_Skills/LI_W4_Everyday_Prices.html": "86f5c5c443f92f57fb83eaf3e9472373d0501d249ce37c9a3886686b2dfa3a21",
        "BUILD_Estate_v3/BUILD_Life_Skills/LI_W5_A_Simple_Budget.html": "2fd81eea965940baf5dc1631978afbf70477e653aba744cef563d5dcb208725a",
        "BUILD_Estate_v3/BUILD_Life_Skills/LI_W6_Shopping_Change.html": "282292180dcde78a6e1e26c9c9a2663149c86f2f4e9fe862c92625cb99e07438",
        "BUILD_Estate_v3/DT_Community_Upcycling/BUILD_DT_W1_The_Workshop_Audit.html": "89bb09f789c7f6b5847db969dbad23bcabc520160589c86e4edfc2b108d523c9",
        "BUILD_Estate_v3/DT_Community_Upcycling/BUILD_DT_W2_The_Blueprint.html": "b7e95a0ba1980cab8c2a5013e00f11ab6c1eb62308c9ebf1f9c26ebe0d7beb20",
        "BUILD_Estate_v3/DT_Community_Upcycling/BUILD_DT_W3_The_Core_Cut.html": "715b7e2a520f19661be427dea0c6aaca8307cfb05102fe6f6a84426cb22b82a0",
        "BUILD_Estate_v3/DT_Community_Upcycling/BUILD_DT_W4_The_Assembly.html": "a03bc7f14204b10247d9c86311a2f44df9fbe87b19bb65dc240dc7725dd4bbf1",
        "BUILD_Estate_v3/DT_Community_Upcycling/BUILD_DT_W5_The_Finish.html": "61339d4d76243a85646fe5113033905e865f043c6b3f01d09f5d939ee4ea0808",
        "BUILD_Estate_v3/DT_Community_Upcycling/BUILD_DT_W6_The_Handover.html": "8252280327d868403f92bdd8ac07eecb9389f399f55cc9bc8b8dc87a1c526d8e",
        "BUILD_Estate_v3/Humanities/BUILD_HUM_W1_The_Big_Timeline.html": "ee20c6d3e540314d1cc7e6b03f77a2a04ab83135d1fa5d57a27d835a95e4c5f3",
        "BUILD_Estate_v3/Humanities/BUILD_HUM_W2_History_Detectives.html": "de737833294c076f637e11eb43b36c1fa1a066c1ccb3380d73ea77a5766c021f",
        "BUILD_Estate_v3/Humanities/BUILD_HUM_W3_Why_People_Came.html": "671f602c8e82af222674ed7ee796f9700e91a87fad6e132775e069e15bf6e5d4",
        "BUILD_Estate_v3/Humanities/BUILD_HUM_W4_People_Who_Shaped_Britain.html": "add48d393a92db417950adb23ff2d4ca0a65a96b08cacb3ae82397496aed2a39",
        "BUILD_Estate_v3/Humanities/BUILD_HUM_W5_Big_Deal_or_Small_Deal.html": "b64ba834549fd0860f26863444ac1d2cb902d05f10a6e02e2dbc29cb5199b9ec",
        "BUILD_Estate_v3/Humanities/BUILD_HUM_W6_Plan_the_Story.html": "a4c713f26871444824c980602c1ec0638e2899f30595c382e6e7846da6afc36a",
        "BUILD_Estate_v3/Humanities/BUILD_HUM_W7_Tell_the_Story.html": "1e8793e2343a7a964f112b3694932c44168c30bbe0489d69c4c2ad785bb174fb",
        "BUILD_Estate_v3/Humanities/BUILD_HUM_W8_Where_in_the_World.html": "4d959e0f2e928f15e730d953349f134f48e9cad795eb54247aed37fb5f994092",
        "Build/Slideshows/BUILD_ART_W10_Our_four_beat_part_Classic.html": "35647de7d7229ca052ac33f3d85d1d70c031fb605a3c3919b1d2fa47d5ac4b1c",
        "Build/Slideshows/BUILD_ART_W1_Technique_Tasters.html": "3eb545b867c94f94785e68c84cd792f86b132ed4f4e6df319399f43e281a8e7e",
        "Build/Slideshows/BUILD_ART_W2_Level_It_Up.html": "92c286ff4f7dbd47da217d1c4cc1b77a3b9b3d8c1424dd25b966145bf266af5d",
        "Build/Slideshows/BUILD_ART_W3_Plan_This_Is_Me.html": "f0eaf07e8f6a06873e7b2ebbc97d45b66031702b136cf9e3bb9f4aca8700ae67",
        "Build/Slideshows/BUILD_ART_W4_Make_It.html": "9b9eb4c5fc775e116989c3c9396361f9ab4d17f159562ffb48c8b2ff6bd7e9a9",
        "Build/Slideshows/BUILD_ART_W5_Star_And_A_Step.html": "134fbef7f7003a8599631c8c517f4d1a95923f48f0694a52aa8887b606f47955",
        "Build/Slideshows/BUILD_ART_W6_Meet_An_Artist.html": "bca57799ac368d9c965c89211e986a43907971227c2c2031ad8183ec5eb6b5dc",
        "Build/Slideshows/BUILD_ART_W7_Show_And_Tell.html": "267f2a1b2b93a55cc9d9bb9d2e2a3a27a9aaa05b3db2b316e4f5750cc1c31088",
        "Build/Slideshows/BUILD_ART_W8_Festival_Sounds.html": "4fa0bf3df82189484ed5332a3efd003a14e7f4fc61b28c600fc3c484c532ba3b",
        "Build/Slideshows/BUILD_DT_W1_Workshop_Audit.html": "9802e4303e2f3bef4cdd031a67e29ba2b4b13cf4d8236d077306366fe58d8728",
        "Build/Slideshows/BUILD_DT_W2_Blueprint.html": "7f3d227b24f06c1490c6ffcfd808303b623fbc5cac3f559f421cd610d097a400",
        "Build/Slideshows/BUILD_DT_W3_Core_Cut.html": "d36ffdc0538a91b48daf63626349138a9b081a95cade59d49fc5d732b8c43000",
        "Build/Slideshows/BUILD_DT_W4_Assembly.html": "78654f20a462846344385e601d3177176ebdf03f41f4c87cc7af95aa3f44ee53",
        "Build/Slideshows/BUILD_DT_W5_Finish.html": "68b43d8a4bac7f2288e9c5fa47a437764ee7ff826291b503a6b54e11c66dcac0",
        "Build/Slideshows/BUILD_DT_W6_Handover.html": "92d2bff174c0c21210e435fd6036d9c73adb5d952f85d9dbb3e34638d012fe49",
        "Build/Slideshows/BUILD_HUM_W1_Human_Timeline.html": "7acad9746dfb118c847a692476f0c2ef95cff2e4257b444cbf1b1279a1d49430",
        "Build/Slideshows/BUILD_HUM_W2_History_Detectives.html": "29d1062db8a3aebf783244030043e6abdb9dbf60e33274570e9323016e95dc67",
        "Build/Slideshows/BUILD_HUM_W3_Why_People_Came.html": "3f1cbd578e1f064e4189187ce43e15b882705622ae5cfdd9f9bc3532ac75dbe6",
        "Build/Slideshows/BUILD_HUM_W4_People_Who_Shaped_Britain.html": "cbcc9742ba61a90424e7bd752dfa85417bb1b7771dbf3c246403d55a333a4ce8",
        "Build/Slideshows/BUILD_HUM_W5_Big_Deal.html": "a60e1441fa99c0c3e827ec12e312af16f8aa80f75727545926adbf55bf56ad81",
        "Build/Slideshows/BUILD_HUM_W6_Plan_The_Story.html": "47f66c1a32d649383c0f924bfbe340c1b70bfb27e71f1e6c10e75b4b4ceea509",
        "Build/Slideshows/BUILD_HUM_W7_Tell_The_Story.html": "5a3d2b3ea75dd6e97af1a51f119ff99a97f633e1bc9fcecd0be22af4276d2641",
        "Build/Slideshows/BUILD_HUM_W8_Where_In_The_World.html": "f3ca1261801d914f67c371fe06d44d323c73136603a01bea4e00109361d81842",
        "GROW_ASDAN/Autumn1_W1_2026-27/GROW_ASDAN_W1_Choose_My_Young_Duke_Challenge.html": "5541744a6724cb572fe086b2036ffe0ae77c0403253a1ab5a4eab1c3dea3af67",
        "GROW_ASDAN/Autumn1_W1_2026-27/SHA256SUMS.txt": "ecf29c6f7369285a1eab1601c3ac460db9b0c677b2d43d1bd6d52c2085ec0be4",
        "GROW_ASDAN/Autumn1_W7_2026-27/GROW_ASDAN_W7_A_Visitor_And_The_Evidence_We_Keep.html": "befe28037655dff51bc19548e3658fa4aeac2956681456787991519d94e6c95b",
        "GROW_ASDAN/Autumn1_W7_2026-27/SHA256SUMS.txt": "23cc1c1a069cd4d0a8b2e66e9dfc22d34315c00f2f3f12d6a2a050f2619091f4",
        "GROW_ASDAN/Autumn2_W1-W6_2026-27/ENT_A2_W10_Plan_the_kit_station_Classic.html": "732daf0cde5c1905d9a0db559e79916cfa0af0af367ed81b56b2191e5bb4c00b",
        "GROW_ASDAN/Autumn2_W1-W6_2026-27/ENT_A2_W9_Choose_an_idea_from_evidence_Classic.html": "b032c3ed36936a06abd2349e18e1c7c29d2edd67a9f10c9fa0c4650f9eb70612",
        "GROW_ASDAN/Autumn2_W1-W6_2026-27/manifest.json": "766289b70376411e31bc30c11294818767f4ec09ef15fa7f3b2d50190967a4d6",
        "GROW_ASDAN/Autumn2_W7_2026-27/GROW_ASDAN_W15_Bank_It_Young_Duke_And_The_Team.html": "0c0fff8ffcf8b6bc7503c896757b96a4f29b614c4d52e9a75e13f325bec1c6f5",
        "GROW_ASDAN/Autumn2_W7_2026-27/PEQ_A2_W7_Complete_Profile_and_Evidence_GROW_v3_40min.html": "5c80c6f7633fc6cc9a01da17f191e21dc43b15c903dae94ca4011d4546532de8",
        "GROW_ASDAN/Community_Project/GCOMM_W1_Our_Patch_Our_Say.html": "f61e5155feb0bbbf5035a3b054e799883b2179727cb3010d63ec3c83d6ee6c54",
        "GROW_ASDAN/Community_Project/GCOMM_W2_Choose_The_Need.html": "b4ee9929ff5f131f0b875cd9912514bda5475ef57025ad5f1a2a37ff038df09b",
        "GROW_ASDAN/Community_Project/GCOMM_W3_Roles_Steps_Resources.html": "f0ed0390959e2302bee83e56faf37e24271f320e8e15c2ec23c007bfa1c56d94",
        "GROW_ASDAN/Community_Project/GCOMM_W4_First_Contact.html": "ecf36ddcb4cc8558cfe4b69d0b831f29b7a668f4aee0b66f6075f60cb19ef203",
        "GROW_ASDAN/Community_Project/GCOMM_W5_Risk_And_Ready.html": "2b1b5e0a5c220e08206d54d44496179cb8e29310a5fcf470e1ca1bfc6dbfb572",
        "GROW_ASDAN/Community_Project/GCOMM_W6_Green_Light.html": "3d98a0828cbb34fa1d228d6391b4b5df98f3db3850f6702d92485666dbf68723",
        "GROW_ASDAN/Community_Project/Lesson_11_A2_W6/Public/GROW_Community_CakeSale_A2_W6_Lesson_11_Planner.pdf": "1a54a088c5f22f20d3e60bc0e37b4d900b4fcff95ae6cecb062371d508d3c4a1",
        "GROW_ASDAN/Community_Project/Lesson_11_A2_W6/Public/GROW_Community_CakeSale_A2_W6_Lesson_11_Planner.docx": "927ef17acc1c8bd667b282982ab5a3d376dbbf973d72c53ea46f11cc8ac8d0ad",
        "GROW_ASDAN/Community_Project/Lesson_11_A2_W6/Public/GROW_Community_CakeSale_A2_W6_Lesson_11.pptx": "05d0815566229a946b8fa45ff07bb8a3398363309ff2b8e1bb8eaf63e77ab321",
        "GROW_ASDAN/Community_Project/Lesson_10_A2_W5/Public/GROW_Community_CakeSale_A2_W5_Lesson_10_Planner.pdf": "971138073fa7ea05ae56a88db64b9169e2a95bd6b7f89152bec521afe82eaedf",
        "GROW_ASDAN/Community_Project/Lesson_10_A2_W5/Public/GROW_Community_CakeSale_A2_W5_Lesson_10_Planner.docx": "7e32dcf93d0f2162858e860e86175f732d65157918be3228ff35ead06b4cf679",
        "GROW_ASDAN/Community_Project/Lesson_10_A2_W5/Public/GROW_Community_CakeSale_A2_W5_Lesson_10.pptx": "ec31ef11c1bec5bcfa04de9e19a5e76d9ca9ab7419d9f3ee74c60b5409d6f36a",
        "GROW_ASDAN/Enterprise/ENT_W1_Helps_And_Earns.html": "c276145264fc68c4a63b16602e5706bb983939aa7e0e59bbf023bdfb3a731fe9",
        "GROW_ASDAN/Enterprise/ENT_W2_Spot_The_Gap.html": "8e1d89aa4c04de8c8920248903c7a7e0463f9dcd719f307246ccd810b412cf08",
        "GROW_ASDAN/Enterprise/ENT_W3_Our_Idea_Our_Users.html": "1e8c7ccb0b70dab38834b58d266f4fd7796e350390414a69b1cf933cb442da8a",
        "GROW_ASDAN/Enterprise/ENT_W4_Money_In_Money_Out.html": "064e98d3a21b106818749b68754e145922d42925b04755ee68bb1fec915292ff",
        "GROW_ASDAN/Enterprise/ENT_W5_Brand_And_Pitch.html": "63d80cdaaf382038f34f462805b34c8a9e4834ddebbd9dabd8b825cb77480e0c",
        "GROW_ASDAN/Enterprise/ENT_W6_Pitch_Day.html": "bcd8c6656bae63575cae0f0602b5f7c17d1e750a307690ead3f3fea1b7adc72f",
        "GROW_ASDAN/PEQ/PEQ_W1_Knowing_Myself.html": "e80087600c065e3d6849020ecd0bd8591ab94f36c803da291c883a14d443ab42",
        "GROW_ASDAN/PEQ/PEQ_W2_Goals_That_Work.html": "372fec2dc9f8b31c7d88d9652c950de309a39e6918e1d11a4b3c78459deaf99b",
        "GROW_ASDAN/PEQ/PEQ_W3_Working_With_Others.html": "a95924403d86c1d3d39bcf8297b7d33d017b94fffd63e0f48fbc94a90f7363e3",
        "GROW_ASDAN/PEQ/PEQ_W4_Managing_Myself.html": "32a68bb177a1af10744d1cdbaf3b3ba180220347b8a17fbae779f7a18ba93bb5",
        "GROW_ASDAN/PEQ/PEQ_W5_Solving_Problems.html": "d037a98e357266b56383613d04dfa0209ca9bd8ff43d041e7b87255200f6da8d",
        "GROW_ASDAN/PEQ/PEQ_W6_Present_My_Progress.html": "743a88ddf7399859533f932f42802553ba54b8d37f705638704e1eca3c3dc405",
        "Grow/Slideshows/GROW_ART_W10_Hold_your_part_Classic.html": "dbc40e1008ad285f4f68fb6fe49ca870f0b13a9ca328caf549f6df6d9d2bf93e",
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
        "Humanities/BUILD_W1-W8_2026-27/BUILD_Humanities_W1_Pick_a_card_and_say_why_you_picked_it.html": "09271aa34f0f9b674e3a668cc49f42ac62b34ee4c7f95dcb7eb710e091d40ce0",
        "Humanities/BUILD_W1-W8_2026-27/SHA256SUMS.txt": "c2882a77358e4b4281b0f963939f3374ad76ec3354209de7a663c05e61dbc8e9",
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
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/PEQ/PEQ_W10_Make_the_team_plan_usable_Classic.html": "2f75ea23f5debab3a8c3da353224e6ac750785c89dbf15ff8abbcadf43c9b5ba",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/PEQ/PEQ_W9_Agree_a_team_plan_that_works_Classic.html": "f88f988137baa5ab6cc38c9ca330166959ab72779dc34d631f497f38e90f6bc4",
        "Launch/Slideshows/LAUNCH_ART_W10_Whose_meaning_is_it_Classic.html": "c708fd79f5e816f64781c9c331be9f0c9a3afcf265adc715153606e2216fe88a",
        "Launch/Slideshows/LAUNCH_ART_W11_Develop_the_piece_keep_the_decisions_Classic.html": "a03e25bc0194868b937ead79863d398318e19774620148c2beed1ce2413e6ad9",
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
        "Launch/Slideshows/LAUNCH_HUM_W9_Find_it_with_a_grid_reference_Classic.html": "c59014924519ed670e0b7e2b2d14e63c6a510f8e5a3fc9e375bb4e9308ec03da",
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
        "Games/Match_Director.html": "f71342110ce1ffbaea94c6020aed7055b67c3743cc12d9afa0cda6809d72b86e",
        "Games/Cup_Showdown.html": "9cdbb278e704ff19ce33547d4c3bfcd4c0d76b69909c4265250c569d3e23ed52",
        "Games/Block_Builder.html": "e87f484e5ec8d7cd70b101f175deb7d2a8d7f51b5017e99ff59214a2ed7a0327",
        "5_6 Local Choice/index.html": "8412ffece9462a04a069d7e5d078c522111ebdd4f1e4584f7545d70b9050113a",
        "tools/verify_games_offline_runtime.mjs": "0a728df9507068bb93ca4e0fccf7ac481b317e8f6ea67ee4216b3ca501349cb6",
        "tools/verify_playable.mjs": "92be84f1cae169a53a688c6322e02202d226b2f1c6c6661cf24c8549fed95f9e",
        # PUBLIC WORDS SWEEP A2 (24 Nov 2026, Lessons #951, ruling thread 24 Nov): 53 published pages that were never pinned
        # take the public pathway display names in visible text and titles. Each is admitted by its own reviewed bytes,
        # the same 53 named in REVIEWED_PATHS of tools/catalogue/pin_catalogue_contract.py; digests taken from the files,
        # never typed.
        "Art/Build/Autumn2_Printable_Weekly_Evidence_Pack.html": "75aff5a2f5a3e6c3abfeb9df5dfadcdaa56cec2be5f6810a5ecc6afec7a01485",
        "Art/Build/Autumn2_Scheme_of_Work.html": "d345a7cc794f49b9855eb9db59a5866138d1d0ec94ee38b26bef1917a61bdd0c",
        "Art/Build/Autumn2_Studio_Session_Run_Sheets.html": "01cd8c4e48acdbeac549586d8bf0967bd61da361d30eb08eaad5b31e66fa1794",
        "Art/Build/Printable_BUILD_Weekly_Evidence_Pack.html": "ecca256596ac706b38efddd723e7ab4236e4a808c379b8b9c95df4247c50843e",
        "Art/Build/Scheme_of_Work.html": "9958fe4ca3b31c24298e5b61a80a4cb2896cfbe070ba5578d487fd948921cb4f",
        "Art/Build/Spring1_Printable_Weekly_Evidence_Pack.html": "cb97532b4295e31d5db1c590029e63bcea0f0d46207170d663f51f434e417a42",
        "Art/Build/Spring1_Scheme_of_Work.html": "9cd799f38afe19cbd5aa2e297102e09e7c3d31948bb9055f2ca5bd78db0106ef",
        "Art/Build/Spring2_2026-27/START_HERE.html": "935f644332026f6f94aaa7180ac3be86a64242f00bb1e759cd8495e29f60c3e9",
        "Art/Grow/Printable_GROW_Evidence_Pupil_Voice_Loop_and_LAUNCH_Pack.html": "bbf99d4b788ea2e2a2455de4e95d2976da16e6c6d028f1ef7e76a1f4675cb56c",
        "Art/Grow/START_HERE.html": "3a275e19220d9d6ffb674fbbd154d5e39f2fda9400467a9d5ad936fec21efc0d",
        "Art/Grow/Scheme_of_Work.html": "cb1d6f9e8895041fc366815304c654e587eb5861c0d09bb8f7d7b8e3c0fdb14d",
        "Art/Grow/Spring2_2026-27/START_HERE.html": "36503abf041582a77732eb43707700dbd525988919c66668febfae4c724bf256",
        "Art/House_Standard_and_Safety.html": "997e375b9fdae4e793a2fc5b024580dd32110c70f573c89342b9839ee210c43b",
        "Art/Launch/Printable_LAUNCH_Evidence_and_Pupil_Voice_Loop_Pack.html": "8c5e1b9dac0baa432df03aae28580c05dc9c7e27f5506523eedc29ff43918bf6",
        "Art/Launch/START_HERE.html": "ab7bb8ce11c9fee8fdb2f370969d748de2edf31ec14792a4220b2289f938cd85",
        "Art/Launch/Scheme_of_Work.html": "5ca9c1841b2df22a37b26d1b84ed909b61ba1883f0327cd30503eac8d17d7022",
        "Art/Launch/Spring2_2026-27/START_HERE.html": "29d3ec3c9bd1a2a9bfc17bea9698a9675156a58b4994419be14ae96804122ead",
        "BUILD_ASDAN/BUILD_ASDAN_Hub.html": "b66fdfe7a8718c81cdafd7322a519b7ca9d41aee65fe50f90c70c01be46f93a6",
        "BUILD_ASDAN/Careers/START_HERE.html": "32655071d2e3578b1e37d30240c741d905fdb22555e3495c4bd6b073ab787c90",
        "BUILD_ASDAN/Community_Project/START_HERE.html": "b67a7c5f2fcc81256826e69449d94f5e00fd3809e2d924a9a8ac91c6defba3fc",
        "BUILD_ASDAN/Duke_and_Enterprise/START_HERE.html": "ede6df30b172c97d240bb3b3e770e6cfbff666127c295e51d6afbe1ede8f4a60",
        "BUILD_ASDAN/FoodWise/START_HERE.html": "088bcd9cc86f0e8790fece26a2d88db77da6b5286029ae04b8ea708b24bd0044",
        "BUILD_ASDAN/Living_Independently/START_HERE.html": "3757fa802d1ccbc762805a0cd8b574ac4b02e6c28dfb2c95c8f6aab5241f7642",
        "BUILD_ASDAN/Resources_and_Tools.html": "414d861fffb7fd404a7678d9a420504f8ada9e8c8849589615ee0caabdfca686",
        "BUILD_ASDAN/Scheme_of_Work.html": "02edb33682530500d1f08549bbcc0745489928639641001b3f14e346da2dbe64",
        "DT_Community_Upcycling/Scheme_of_Work.html": "8675d096fede2b4d31625343ce4e259e167cde2d510af948d4aa2548b62a5a97",
        "DT_Community_Upcycling/Weekly_Plan.html": "497e1d26065fd7af13f14ff30e61c3d606008fcadaee18ea8bd9f7322d250e3f",
        "GROW_ASDAN/Enterprise/START_HERE.html": "035d833e37ca75c6419ae901cf3c9ac95fe91b4e11e40de805a91a1f1947bd9c",
        "GROW_ASDAN/GROW_ASDAN_Hub.html": "269ccb82ae39fc76db108b37e60e2d8bfe74a034961ca921d6fe93068e726cae",
        "GROW_ASDAN/PEQ/START_HERE.html": "f4337b1a6e85170e5aba20aa8f90db356c3f47a42e9d42ad0828b9629b3c0001",
        "GROW_ASDAN/PEQ_L2_Kitchen/Cooking_Handover.html": "f640e4c213e7234887f416aea4b28c7e25dfcd5fdb9f190353aa612acb7fcc77",
        "GROW_ASDAN/PEQ_L2_Kitchen/Criteria_By_Week.html": "da0ff6b10d8a0c4373581272584d4d3c99de3dfbc745077f09a50e0343db940d",
        "GROW_ASDAN/PEQ_L2_Kitchen/Kitchen_Completion_Checklist.html": "6f126ff45f789ce287b67f1f99cbdbfec28eb9bcd87fc3f417ae87865484781c",
        "GROW_ASDAN/PEQ_L2_Kitchen/Kitchen_Week_Shell.html": "f6962cd46dd8c0d8388087a2af7fd13b4b607424f3bd96624d9cb6789d2d60e2",
        "GROW_ASDAN/PEQ_L2_Kitchen/Scheme_of_Work.html": "cbef26ec0fddfc8efa5a19edb819c54d8952caab975bd2244a1e697c6d4eba17",
        "GROW_ASDAN/PEQ_L2_Kitchen/Staff_Kitchen_Guide.html": "f9435d8ad3ade16fb17aca5aa4549e162dc235ab572015763970a35fe1021116",
        "Humanities/BUILD_Printable_Pack.html": "0ce62239c24308086ec053275ca1cc1e411a0c3777ae803457f0fab031946438",
        "Humanities/BUILD_W9-W14_2026-27/START_HERE.html": "e3a505e983022c63ace7831bf24b6cc64e870232c2596ee5f11e563f66b59d85",
        "Humanities/GROW_Printable_Pack.html": "7c1d401ab97400da27f14fa62ebb44c1a69b2008da97fc8ba2e66cd0149353b2",
        "Humanities/LAUNCH_Printable_Pack.html": "090c51605b2170473085edc274d4386af882b1033aacc4db3b2eb3a1eccb81f9",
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
        "Art/Build/CREATIVE_ARTS_A2_W04/Public/ART_BUILD_A2_W04_P2_Classroom.html": "82c2b04c2688ec6c9e00384e566844880f1acd53d369e7aafffd785ddafce540",
        "Art/Grow/CREATIVE_ARTS_A2_W04/Public/ART_GROW_A2_W04_P2_Classroom.html": "1c137fcd0071b826a202696cc9bd9b215ae15add0996804096c193d74c00f438",
        "Science/Grow/Autumn_2_2026-27/GROW_SCI_A2_W04/GROW_SCI_A2_W04_P1_Classroom.html": "8eaed0db2ee8634b6a87eacbe3e1e7c25d46866fcb64ea72a442be9dad4ecf99",
        "BUILD_ASDAN/Autumn1_W1-W7_2026-27/START_HERE.html": "f361c8292a907442ab7e8f44451cf98cf47746769a12ea1f9fa32b90628e7fff",
        # r1258 (d) (ruling 21 Dec 2026): cover-pack records, docs and fixtures now carry a placeholder folder name
        "_passhumd5/PARTB_PLAN.md": "b97de132a7b69347bfd8afa72d4ad959a0b893542b26659ae017d86a5d89b26b",
        "_passhumd5/R1_GLV3_NO_ROUTE.md": "b13e5916fa836a7524ccc0d9f76ab5c2ca49ca4d61a5f8c0ae4c7641e960e807",
        "docs/HC1_HEALTH_2026-09-06.md": "3d793b0126801f4777473e2e045014f6c868b6ac00c7e3feb8505cf4d2bf897d",
        "docs/HC3_GLITCH_HANDOFF_2026-09-06.md": "322ffdbfa3f454c20dfac1658dd54508db89ccd3ba1ffd8df084068a62e2e294",
        "docs/HC3_HEALTH_2026-09-06.md": "ef2246d5c8b84c86a0538b032a864f32ffb461b5029393b0964497e505a566de",
        "tools/catalogue/M1_RENAME_MAP.json": "62e8c09fbdce41e56e86ac264a5d8041c0e87b84ed3e2e737df00c6dd2493122",
        "tools/hum/restamp_cover_routes.py": "5ddcb002e18eadce9005f46a3bb535f4f16edec257397809f2de71e3c1d694cd",
        "tools/humanities_resources/README.md": "9a48a821bdbc9b06dd5587e2406ddd57bd60a529adbb58c1ac8d10ddc0796f42",
        # r1262 (ruling 21 Dec 2026): the served lesson source records, their text run through the public
        # words mapper and their scheme workbook references re-recorded (tools/lesson_source/).
        "Art/Build/CREATIVE_ARTS_A2_W02/Public/LESSON_SOURCE.json": "6b106149ae9f53aa6649d76394f2bdeab77dc7fda3680b93e84882c75e770c51",
        "Art/Grow/CREATIVE_ARTS_A2_W02/Public/LESSON_SOURCE.json": "da6431e2193de93d4d00e98c65885b230bd53d4b9ad3dce18a338c4ea28c9112",
        "BUILD_ASDAN/Autumn2_W1-W6_2026-27/CAREERS/careers_build_a2_w01/Public/LESSON_SOURCE.json": "d6e284d035912471ab380923e8ea6004c7e5a0762655b2b2d2d3f30d7cf4e162",
        "BUILD_ASDAN/Autumn2_W1-W6_2026-27/CAREERS/careers_build_a2_w02/Public/LESSON_SOURCE.json": "391602f8cfd94946f4c1c0d65695911dc5a81c5faea769f05f1171fac7dfce3f",
        "BUILD_ASDAN/Autumn2_W1-W6_2026-27/CAREERS/careers_build_a2_w03/Public/LESSON_SOURCE.json": "98f07f0b5d4f5aec7718fe7475c7d1eaa6c95eff7dcfdd772e0e63f97953658c",
        "BUILD_ASDAN/Autumn2_W1-W6_2026-27/CAREERS/careers_build_a2_w04/Public/LESSON_SOURCE.json": "3b04f4ba2f7026def4efa495edbbc2d2e436c879b842e82cd73a9ed5bd2b552d",
        "BUILD_ASDAN/Autumn2_W1-W6_2026-27/CAREERS/careers_build_a2_w05/Public/LESSON_SOURCE.json": "5cfbc3bf4a2d206394573c0eead7125e0c2d6980859316a7836be29b8c841b33",
        "BUILD_ASDAN/Autumn2_W1-W6_2026-27/CAREERS/careers_build_a2_w06/Public/LESSON_SOURCE.json": "7b4d2f8a48b2cd517d5fcd4615359764cbc75f0bf649a1043501be074a346a7f",
        "BUILD_ASDAN/Autumn2_W1-W6_2026-27/VOC/vocational_build_a2_w01/Public/LESSON_SOURCE.json": "310e0b6d7ebadf6f493d99262a17e59df539b3dbd940efeda9bbf024ba15891e",
        "BUILD_ASDAN/Autumn2_W1-W6_2026-27/VOC/vocational_build_a2_w02/Public/LESSON_SOURCE.json": "5372ea7edb292168b314802057eec58dbd53e5c38b97cc0ff009665e4ac53f02",
        "BUILD_ASDAN/Autumn2_W1-W6_2026-27/VOC/vocational_build_a2_w03/Public/LESSON_SOURCE.json": "59e0ad094549b63aee7bb1d48c4c2c8a9ea2c8e87f552f1d5a6ad0a73773b407",
        "BUILD_ASDAN/Autumn2_W1-W6_2026-27/VOC/vocational_build_a2_w04/Public/LESSON_SOURCE.json": "1dab0e00adbeb89f922929e0266400b10910a568d56877904123ced2fb86ab98",
        "BUILD_ASDAN/Autumn2_W1-W6_2026-27/VOC/vocational_build_a2_w05/Public/LESSON_SOURCE.json": "6916980786b0e213692ce8404ea7e33d1259ac0e3f9a81564b49c4340fa1a468",
        "BUILD_ASDAN/Autumn2_W1-W6_2026-27/VOC/vocational_build_a2_w06/Public/LESSON_SOURCE.json": "9cf1e37d3d24ad311a43aceabc65a732dc5b8779c7169cf1d24d7a2cc8b9e708",
        "BUILD_ASDAN/Autumn2_W1-W6_2026-27/VOC/vocational_build_a2_w07/Public/LESSON_SOURCE.json": "95d5877a2d86f01263cde3b8727a374fa21abff41201003426365efcdfb0080d",
        "GROW_ASDAN/Autumn2_W1-W6_2026-27/PSHE/grow_pshe_a2_w01/Public/LESSON_SOURCE.json": "21fca61b046932103f9ec99560ceba45070d1cdadc1ca6fffe2725a50ebcb70a",
        "GROW_ASDAN/Autumn2_W1-W6_2026-27/PSHE/grow_pshe_a2_w02/Public/LESSON_SOURCE.json": "4802d87dbb9adbdf396ce5e69c0f898b691ed7c6bacc24df8d85b2f34862cc5b",
        "GROW_ASDAN/Autumn2_W1-W6_2026-27/PSHE/grow_pshe_a2_w03/Public/LESSON_SOURCE.json": "6edac12f6bf0b3b4b64b1ab74f5f143337fd18bb8b342f3021a91b68825cea24",
        "GROW_ASDAN/Autumn2_W1-W6_2026-27/PSHE/grow_pshe_a2_w04/Public/LESSON_SOURCE.json": "69d1fc3e0142afe6803d3ef0324f19dced3ee89f3e6f57e267cba905306f9267",
        "GROW_ASDAN/Autumn2_W1-W6_2026-27/PSHE/grow_pshe_a2_w05/Public/LESSON_SOURCE.json": "aa5bfff2d3b2084874ea30246df3d595ea8abeb451a1a19db9fdc2b5efa62dcc",
        "GROW_ASDAN/Autumn2_W1-W6_2026-27/PSHE/grow_pshe_a2_w06/Public/LESSON_SOURCE.json": "8f230cfad89d4de5727b3da2de156c2aa005a6eb8b8c41f1a646f3b60260e0b1",
        "GROW_ASDAN/Autumn2_W1-W6_2026-27/PSHE/grow_pshe_a2_w07/Public/LESSON_SOURCE.json": "fdbb8b5c5b44c578db8ebc4e19144a950dbece4d4096f1af84a4666637d92848",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/CAREERS/careers_launch_a2_w01/Public/LESSON_SOURCE.json": "0d4ae5295244ff6fb26a88250dd3c58e76aa1fbf26dddfaeb3c8ca947bbc7d90",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/CAREERS/careers_launch_a2_w02/Public/LESSON_SOURCE.json": "17cb54185759f5dc591bc44dd5ad8c5dbdbc80cf856eacc0aae215bd7ca7523a",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/CAREERS/careers_launch_a2_w03/Public/LESSON_SOURCE.json": "d833c64ceedfa400404cf644b1a994d24e2af55b60e0b79a44cec5ae34dea4e8",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/CAREERS/careers_launch_a2_w04/Public/LESSON_SOURCE.json": "18b825b70c84dfd389e585865230e50dfb6887904b75046c50201cabe0b37a21",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/CAREERS/careers_launch_a2_w05/Public/LESSON_SOURCE.json": "7a100f3996fd8057c9f29b038cfc82cb52abd8c124e83c25b8c717eb4a0f27ad",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/CAREERS/careers_launch_a2_w06/Public/LESSON_SOURCE.json": "0fca9486e82c7305ac31a4e4aa5d570d09efa35f2920c9e5bc723176947e8326",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/CAREERS/careers_launch_a2_w07/Public/LESSON_SOURCE.json": "3f3a21814cf8c9717d0e449b7661160b40a77fae72c1800f5bf66f930828a99e",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/DT/launch_dt_a2_w01/Public/LESSON_SOURCE.json": "6ed480fa3309052a9c11d96531fc7ee4d338c49c3048db75d2227ea343c9668a",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/DT/launch_dt_a2_w02/Public/LESSON_SOURCE.json": "8756f5752d6d7fa939c55ed987d18ebe63351d147fbdae71080e01af45c76aca",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/DT/launch_dt_a2_w03/Public/LESSON_SOURCE.json": "1c4e47392e533ad9388ef985c768915d35f55d573d918c8ff04803ff6967adb5",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/DT/launch_dt_a2_w04/Public/LESSON_SOURCE.json": "fe1a8b56cbdd6502a85ca3edfccafa01f502635d0d7066b65acc54d87e03c3e7",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/DT/launch_dt_a2_w05/Public/LESSON_SOURCE.json": "946c9e513dc0cfcb88844cbc32496823730745cb0423c20da36e874f057c3ae7",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/DT/launch_dt_a2_w06/Public/LESSON_SOURCE.json": "fa159d1f2df04dbc4c9de111350347f7ee41601864d25ce25236e8c784fe4832",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/DT/launch_dt_a2_w07/Public/LESSON_SOURCE.json": "8963f48b674d624dedf5e345db1601d16acd9cfe62399f2afad6b9fefc264c36",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W01/Public/LESSON_SOURCE.json": "2d03e25f4933466a681f42abbeec44456fa797cfb7fe70705e0219b821096c8b",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W02/Public/LESSON_SOURCE.json": "5859dd2c2025697b4d1c005f59d9199c1becd356ff4fafc3cde10a9b9f3fec25",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W03/Public/LESSON_SOURCE.json": "7c7bc7e18ece0ad2f19359f103810b1afc052fbfa0411b1910ebde22f276b11c",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W04/Public/LESSON_SOURCE.json": "ad424d9d04cd494941b1188ebd62ce5551b49b716165de59d030a6931b65445c",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W05/Public/LESSON_SOURCE.json": "2afbbb408df86c13d8987dc02759abe55602651beab1acd5bcd584697164a230",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W06/Public/LESSON_SOURCE.json": "0c41e2e67f9be845cf97a01432e14c21444b84ba0b8b7858f88e43f5c717859d",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/ICT/LAUNCH_ICT_A2_W07/Public/LESSON_SOURCE.json": "83dee5baf872e99cbb5b8afafec6e45842a2efd79e524e8e44ae62d7d647d2f2",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/PSHE/launch_pshe_rshe_a2_w01/Public/LESSON_SOURCE.json": "7fafcc5ff86cd51788b3cc1eb69b8cd0a1ef21db48c1d4f53376b62660055bcf",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/PSHE/launch_pshe_rshe_a2_w02/Public/LESSON_SOURCE.json": "4358e1f1dcdf404e371c326c3fe4540a093919d128cd3175688147fb30cd32fd",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/PSHE/launch_pshe_rshe_a2_w03/Public/LESSON_SOURCE.json": "b934268848c442b57b9827bcf3074f3d5b5944a4ab25ee2bc5e288193db33ffc",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/PSHE/launch_pshe_rshe_a2_w04/Public/LESSON_SOURCE.json": "1c0f8f4f55efc62c52f0053f2c529d63fe3a8ad89e3536a9ab94e34f12d4c5bb",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/PSHE/launch_pshe_rshe_a2_w05/Public/LESSON_SOURCE.json": "fc8dd374d6e58203fa9d4c369ed305081b34260c3073d86a56057676cf665e70",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/PSHE/launch_pshe_rshe_a2_w06/Public/LESSON_SOURCE.json": "c67657a5a84cf1b421c4621b217d3a04d46e6c577eb5020f2ec6e6d77de3d2ed",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/PSHE/launch_pshe_rshe_a2_w07/Public/LESSON_SOURCE.json": "a55968bcc220ca718160cec098caf8d0730ebd5e04b73c7c73fbbfa10e23960f",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/VOC/careers_hospitality_a2w1/Public/LESSON_SOURCE.json": "fdfff1bf7a0a1e29c5021ee60015aa45533fa2a19bf017d168b13e2975d3e1b4",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/VOC/voc_hospitality_m1_a2w1_l1/Public/LESSON_SOURCE.json": "f00867ad734432075be4b832da6e7569449a2e126c03187a97adf2d73096278c",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/VOC/voc_hospitality_m1_a2w1_l2/Public/LESSON_SOURCE.json": "c33cafc26ad85b322fa2d9e4648310a29290577c1d23b3128d3d03d8d7c348d7",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/VOC/voc_hospitality_m1_a2w2_l1/Public/LESSON_SOURCE.json": "3cfda31b424149d73726824e4b8f720f4b66acd8d5bb97509e4f500013e80b76",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/VOC/voc_hospitality_m1_a2w2_l2/Public/LESSON_SOURCE.json": "1442c7a57aedde59fe65f88dc1fbc06495759d76a1029e445eb3b18d6df2c2aa",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/VOC/voc_hospitality_m1_a2w3_l1/Public/LESSON_SOURCE.json": "0c125153723e55f98c0dad6a9ee154768a82e2678fc3e67b16911ae68fbd5eb3",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/VOC/voc_hospitality_m1_a2w3_l2/Public/LESSON_SOURCE.json": "e9cdf9ee586f1b0232acfc36ce77d69830b40b72e8502b56cdc47cd6ff0c03b8",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/VOC/voc_hospitality_m1_a2w4_l1/Public/LESSON_SOURCE.json": "09b8e00d7309002a791c0296c8db6a74430a05deefdfe93b29dc5a8291a65a0c",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/VOC/voc_hospitality_m1_a2w4_l2/Public/LESSON_SOURCE.json": "ec80873efeb06db86eaa4568b60f6fa7ad816f304e1f15e68c2181240c2101c2",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/VOC/voc_launch_a2_w05_l1/Public/LESSON_SOURCE.json": "867999af29d156cf19676f830d6d5dfd0947cb6f0b7b7342bd997409edcbb0cb",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/VOC/voc_launch_a2_w05_l2/Public/LESSON_SOURCE.json": "0ab89f71ac990d322bcd3d6815d5fed97c35a98b80f42dc682102a7eaeb7b302",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/VOC/voc_launch_a2_w06_l1/Public/LESSON_SOURCE.json": "c5c734800b7e24e1f6d625ef145c8651d773d159e2380b594eb1df91d28c5c03",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/VOC/voc_launch_a2_w06_l2/Public/LESSON_SOURCE.json": "b7401560f91dff5e3dfcc7ec4e9dd6672d9ae1f61c33d26759c7d346dd2ea7ff",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/VOC/voc_launch_a2_w07_l1/Public/LESSON_SOURCE.json": "acf057a78d34f880390ffe4e3732714ed52cd2ea851ac79f25d9a6def13d4c1a",
        "LAUNCH_ASDAN/W7-W12_2026-27/lessons/VOC/voc_launch_a2_w07_l2/Public/LESSON_SOURCE.json": "91ea31c165d53f318ba46f7571bd6c167261c905fb9c64b112ececf899ae54b2",
        "_land_a2/SC3R/SCI_BUILD_A1_W08_P1/LESSON_SOURCE.json": "0e275981d5f36f80e29746c8f385de2a184791891de031be9cd9bd2f52045259",
        "_land_a2/SC3R/SCI_BUILD_A1_W08_P2/LESSON_SOURCE.json": "948b08300258db49f20f0f76e2da1d947a2bf2be66d8aee3067526c0ae00a853",
        "_land_a2/SC3R4/GROW_SCI_A1_W08_P1/LESSON_SOURCE.json": "1fe5fedc52edced1cc0e7ea3d256658af2fc3f591742a45597f5326ba4b1d378",
        "_land_a2/SC3R4/GROW_SCI_A1_W08_P2/LESSON_SOURCE.json": "17e23798f1f7b01aa5788af19ab317f1200e412ea10650073e17398d00a62831",
        "_land_a2/SCI_BUILD_Autumn2_v9_2026-09-25/SCI_BUILD_A2_W01/LESSON_SOURCE.json": "df0b3ac18c2b98240065717eb45f08c9823e145f0c6da512d3e2c5e84d1495a6",
        "_land_a2/SCI_BUILD_Autumn2_v9_2026-09-25/SCI_BUILD_A2_W02/LESSON_SOURCE.json": "a1f5107ea71205b42399391f42652cdd8f293703b5fdc8d90f3d2764acafc106",
        "_land_a2/SCI_BUILD_Autumn2_v9_2026-09-25/SCI_BUILD_A2_W03/LESSON_SOURCE.json": "c485af257859768f45b8a3960ac9e1453597632f9ff3bf8d00d601839f082ed0",
        "_land_a2/SCI_BUILD_Autumn2_v9_2026-09-25/SCI_BUILD_A2_W04/LESSON_SOURCE.json": "857fde5876d8e45c364f9fead53a29888040f36212747498beb8827b0f30f5e7",
        "_land_a2/SCI_BUILD_Autumn2_v9_2026-09-25/SCI_BUILD_A2_W05/LESSON_SOURCE.json": "792b8547e7752d8c05e8ec4e4bd991c3bcf63a96fee16109cacf1123a4c1ca9c",
        "_land_a2/SCI_BUILD_Autumn2_v9_2026-09-25/SCI_BUILD_A2_W06/LESSON_SOURCE.json": "b58121997af7519494cf96a1d41789ad6784047e06880439fd3dd032d8c3202f",
        "_land_a2/SCI_BUILD_Autumn2_v9_2026-09-25/SCI_BUILD_A2_W07/LESSON_SOURCE.json": "a58a31482326db30cfd6a9e1d31cf3c7698c1155b414fdfa80370e0e8679fe76",
        "_land_a2/SCI_GROW_Autumn2_v9_2026-09-25/W01/LESSON_SOURCE.json": "0bf55030c883ddcbb0a7483a1045038ce1161d80922d5592eb02d46997fab9df",
        "_land_a2/SCI_GROW_Autumn2_v9_2026-09-25/W02/LESSON_SOURCE.json": "38015aa6a393ff2520fd6a0079e2d36582327469c82c77bef59deef7a7779811",
        "_land_a2/SCI_GROW_Autumn2_v9_2026-09-25/W03/LESSON_SOURCE.json": "a268fb951723ae51afb21ea56851921c6b87bcf79a1628d1bd16bf65e901d157",
        "_land_a2/SCI_GROW_Autumn2_v9_2026-09-25/W04/LESSON_SOURCE.json": "63d213cca140d8fc491e70e5c5d978e3ff6b81a625cda296b1ba7fec43e114bc",
        "_land_a2/SCI_GROW_Autumn2_v9_2026-09-25/W05/LESSON_SOURCE.json": "3b67f313261c186c8627bf2fb54728004fe4faaef4730c5660520eb646e16a1b",
        "_land_a2/SCI_GROW_Autumn2_v9_2026-09-25/W06/LESSON_SOURCE.json": "a879b78d0ac0d7b315edc2c1f5139094fa769e647cb4261f189dc912312107cc",
        "_land_a2/SCI_GROW_Autumn2_v9_2026-09-25/W07/LESSON_SOURCE.json": "bb7836a4bafc6d3069e37358bd239b1de898736141349bac1c682c40d1c4b464",
        "_land_a2/SCI_LAUNCH_Autumn2_v9_2026-09-25/W01/LESSON_SOURCE.json": "ebc11e7a87d32c79581cd77bbce9c0ba50757a2890f817f382c1f5d889f32512",
        "_land_a2/SCI_LAUNCH_Autumn2_v9_2026-09-25/W02/LESSON_SOURCE.json": "99099b5de0dc0481bdbfe70aa901858d266d2b35bb2f4125197eef473f5d6616",
        "_land_a2/SCI_LAUNCH_Autumn2_v9_2026-09-25/W03/LESSON_SOURCE.json": "0da732e8e69c84926a7d65f0d6693049b301e282d2ddf65ba65024f53252700f",
        "_land_a2/SCI_LAUNCH_Autumn2_v9_2026-09-25/W04/LESSON_SOURCE.json": "1427cc519b65a86e67c8660b0baeb30d18b05e8398997346fc26320e41372dbf",
        "_land_a2/SCI_LAUNCH_Autumn2_v9_2026-09-25/W05/LESSON_SOURCE.json": "aad6ad06752c9884da6c4efe64a8c9566d83e2bcbe2b0d47453cca7e8076dcf8",
        "_land_a2/SCI_LAUNCH_Autumn2_v9_2026-09-25/W06/LESSON_SOURCE.json": "db86cca59a1dc147586f488c08f6235e8cff8f27f8d305a25a1ba150f55f5f47",
        "_land_a2/SCI_LAUNCH_Autumn2_v9_2026-09-25/W07/LESSON_SOURCE.json": "8309f59c09caab7cbc85816404f4171837c79820718074486c569b35f19191c8",
        # Play, 24 Dec 2026. Exact game revisions, classroom controls and preservation checks.
        "5 Intervention 10/Lesson_VIR_Pupil_App.html": "27e6e6ddb0286225cf53982627ddf130ab12a8d22b6d52b4a3d462f66c2b5f11",
        "Games/Globe_Snake (1).html": "332e791b9947029b41661fd384f9d0e271f39e53597384ae85bf5924923bdb7f",
        "Games/Grapple.html": "77fca5393befb7fc5256b8e57589fd366501bfe29ae6316409169bbe8f3f4ad0",
        "Games/Grid_Chase.html": "dbf7586545b970e4fa7f2863b46879e42eb0208e039016d8e07ca0767d6c37a6",
        "Games/Hold_the_Mark.html": "76c7af5b651df0bb86b55cdcf34da53414c102a95e7ee3cf2b63c61216cde517",
        "Games/Neon_Snake_Overdrive.html": "c64876fe24be43bf5454800a098fd9ee308783f9a422a7415b1857aea78fe7b3",
        "Games/OneGuy.html": "d730aa2b835bde02d5f4a2bd373008cc0888d14643d95d5e8d148d3df98b0764",
        "tools/glitchclash/gc.test.js": "0bb12ef34e3bd65ea93cf0f39d4b821dd0a541385ed10c200add12a4528d8a87",
        "tools/verify_axiomshift.js": "2820f257e2d62968caf2a30703aaddeaab24d17512dadd01d53e2b8a566a1dd2",
        # PLAY GAMES CHECK (22 Dec 2026, owner ask 21 and 22 Dec): every Play game was played start to finish and the faults
        # found were fixed in place. Four of the nineteen changed games were already pinned and are re-cut above. These
        # fifteen were published but never pinned, and the Glitch receiver check now names its runner; each is admitted by
        # its own reviewed bytes, the same sixteen named in
        # REVIEWED_PATHS of tools/catalogue/pin_catalogue_contract.py. Digests taken from the files, never typed.
        ".github/workflows/hc3-glitch-handoff.yml": "e51493c48033e094ce39c60a17589a5fe8792051f1e8e8db979d0569ab8356c6",
        "Games/Axiom_Shift.html": "6edabb7d320561c98e724d90fc187f6e356b189b75d238acb77305834ea2b2b1",
        "Games/Charcoal.html": "b627ff013a9b75dd000a68d621fde7ba831b74eee1318869312c63146e4df364",
        "Games/Glitch_Clash.html": "a28e7d18881eedb76358d56da7aee3c7b6380f92913701833efb4293d249b296",
        "Games/KidsVsStaff_Showdown (3).html": "16b07193480a824e66e79d73bc9c57ff6bbb06f63ae575208bc9daaa05e70d29",
        "Games/Lumins.html": "9427ed58ad405d41e41e238f344300c97fff5ff151e480623c2c1131825b9056",
        "Games/Marble.html": "ad1abd2541385d6c8aa827c21c982bdbb4299b4214bb986c98af4206266ddc3d",
        "Games/Neon_Garden.html": "508725729be947d36b34c9087cc2bef49dbf9bc7b56e1a5c9bb251d7777c42fa",
        "Games/Neon_Siege.html": "392fe3e4c5fd77c2b7e5376dc41b6590273d1b4fd5127fce79a042f8f69fb89e",
        "Games/Orbital.html": "9dca8b4edbad61bc5786795b0529e0b3208d4b49b7bb7d09f099f960c59ae629",
        "Games/Prism.html": "434dbdb9be3271a270aa62ec3b82a75c7f10d71205f552a343f1b5cae062221b",
        "Games/Slipstream.html": "d19aa5eea422e0929f2a871a9fe6685aea31be783b734cc6cb592f669da69eaf",
        "Games/Slipstream_GP.html": "30278ed2e338c516b8e0f09bc1efc52bce0eabfd9791f06b14a4d2ed4723dace",
        "Games/The_Last_Lighthouse_v1_1_The_Archipelago_Update_FINAL.html": "3aa3432602224a6c61e753734b9894e3bbd1d66b5568c6e8d268f93b153064a5",
        "Games/Vortex.html": "f0ec8e4d3e1062f2966c4205e58b0dd399c01b62ba47c56047d3856b55e82ac0",
        "Games/Wrecking_Crew.html": "51120e15df65b6cf65b6270a0fafb3cbe7f610e8fff71366a7941521bc24763c",
        ".github/workflows/lesson-source-records.yml": "3e5ebd9c9d7b3b9d7ee8df302316c11621a2274a59b9f2ad2bcb0994ed8279a4",
        "2 Physics 10/Waves/L4a_Wave_Anatomy.html": "6da613439145fb43c2c91b9a30cc605d0776d66d7c8e6c100d78f0811aba7914",
        "2 Physics 10/Waves/L4b_Frequency_Period.html": "a2dd92d5be6e52158d7cd548938b81bdcac4a85851a6d769bff130182addd40c",
        "2 Physics 10/Waves/L4c_Energy_Transfer.html": "de2aab0cec8896778e87d96e8262f30c6af28268722badc151738741664682b3",
        "5 Intervention 10/L8a_Respiration_ATP_Aerobic.html": "c2007808365bf9063ea5fa7fdff5d4e905de7cd40d2fce338ab1fad61c3ad3b7",
        "6 Art/Surrealism_Eye_Study_v5.html": "45e7329850b764fd9729d99707590c7a027dd486515339b0e14dce3dd0befdf6",
        "Tutor_Time/KCSIE_Deepfakes_Screenshot_Culture.html": "28d9b087b0e82c69dce62b771ec6f6bc70cbbe5f3ff644cf08c649de89653738",
        "Tutor_Time/KCSIE_Vapes_Rumours_and_Facts.html": "0e5c5acf9eefc0462af1f1786a2ffc37db6181dae83fdd83adb01deb08e9a4a5",
        "Tutor_Time/WB_W1_Democracy.html": "7d98c211b1a48710762467ac59fb98bf99d4d6aec0b48be7e979d52e53a2fd1c",
        "Tutor_Time/WB_W2_The_Rule_of_Law.html": "0a0875861afacbeaacf9c3f8384b6beb0dc68deaabf975fba4635b0dc6c5bb39",
        "Tutor_Time/WB_W3_Individual_Liberty.html": "033c2d50081bc88f1e2a069be00d4f26c4f46aec08e1a61514e065d9c9f8f2bf",
        "Tutor_Time/WB_W4_Respect_and_Tolerance.html": "886715d66cd1b6d8659863038a4a422e0f0dd0dc86130c5cc9c2b309d400ffca",
        "Tutor_Time/WB_W5_Ready_Respectful_Safe.html": "bca102d4ab82de4de01d5262fa02b92aac8e3491826f2deb99f08a6783e7bc86",
        "Tutor_Time/WB_W6_Repair_and_Restart.html": "5243a38c62ac4892e52a1e2194b62847d4eefcff77488bcc7ae7070dd38909ab",
        "Tutor_Time/WB_W7_Pressure_Points.html": "80be6c570da6dd08c7688944312a0b1ddb013d9df80d9334a0273df1cd04e760",
        "Tutor_Time/WB_W8_My_Trusted_Five.html": "53da339a410dc363b7cbc670b81489ba8693e8f311219034cabc53b026b11428",
        "biology/L4_Aerobic.html": "080237b201d7fa757cf62d0677cbf5628e15879a51a9825b189ba706eeba185d",
        "biology/L4_Aerobic_Respiration.html": "4da8ede90998cd7dd06c59606265c72084b24a57de3e99799c86aeb43fb445dc",
        "biology/L5_Anaerobic.html": "9274d149e44465d9fc0a8f3b560e4865e30df62c28ace940a3f77a4096fa1fb7",
        "biology/Respiration_ATP_Recap.html": "9c8a567d7b46449c94ad3d5b3c7c2a4246c178581b2585a2e65ce07e732f16db",
        "biology/Respiration_and_ATP_Lesson_1.html": "60ede1fe03ab76ccebecd07ae90e2e652f2a8c0fe83bbc77ae6f97282f36c9ed",
        "biology/Structure_of_the_Thorax.html": "9cf7fab944f8e8fd62b24b11e109aae2cf7e28945f6d6167e240c417ef875d19",
        "chemistry/Lesson5_Flame_Tests.html": "d55b0bf077ed78bbec2735b8bc2de82cbe7b8a7fd7c4a1a381ee8ac357eb30a7",
        "chemistry/Lesson6_Anion_Water_Tests.html": "0e6ec8fb98278d75f4afb4f596de204c04ac21ea5f35e7fee8df1ac62b1a3654",
        "chemistry/Lesson6b_Consolidation.html": "0d92f2772b10a254ea7476e0a6e42bc1aa8345e42412cc79b822afcc177f4dd1",
        "tools/class_list/check_class_list.mjs": "1342cccc0b80aa4c10b66851b3773a8351c4b9a9c54980ec68b6d4648b04cadf",
        # Display corrections at source (26 Dec 2026): pages that take their publisher correction in their own
        # file; digests taken from the files, never typed.
        "Tutor_Time/Evidence_Tracker_Online.html": "2901aedb676e82dac9171e5a4581f5e33ad2ac629f1b4f21f364fd4e81335f4c",
        "chemistry/Lesson1_Indicators-1.html": "c3f739726a62ad1e0d119c0c0ff68ec416a4c9f98365e832e4fe8d1c0b912ff5",
        # Pupil voice folder rename (26 Dec 2026): the one moved page whose bytes change, a link to a sibling's new
        # file name; digest taken from the file, never typed.
        "Humanities/Pupil_Voice_Loop_Humanities/START_HERE.html": "6daa1cc4e60e2e86a9583079e4015e9c343d6df9065f2ca724d59439bb41c852",
        # Life Skills pupil voice folder rename (27 Dec 2026): the moved pages whose bytes change, links to siblings that take a new
        # file name; digests taken from the files, never typed.
        "Life_Skills_Pupil_Voice_Loop/START_HERE.html": "ad4d49cdc66d6f6a8525ad87fb89c43dad3e51e1f5e9bfba4fd481c7db0b5816",
        "Life_Skills_Pupil_Voice_Loop/specimens/START_HERE.html": "89b447762f13c4cba3fc732f4779507a5306600b55576136f72a89b6f19524ca",
        # Dead links to unpublished staff notes made plain text (27 Dec 2026): three more specimen pages. The specimens start
        # page and the companion guide are re-pinned in place for the same change.
        "Life_Skills_Pupil_Voice_Loop/specimens/BUILD_FW_W5_overlay.html": "3f9cf918ef108261ee971b932590175dbf26c94e4d0960ecb8274b51542c290c",
        "Life_Skills_Pupil_Voice_Loop/specimens/GROW_GCOMM_W2_overlay.html": "8d12ea73659a6c12e5bb8eb74ff1640797b9c219be3fcd963fe2c3f7731c7473",
        "Life_Skills_Pupil_Voice_Loop/specimens/LAUNCH_Personal_Effectiveness_W5_overlay.html": "af8eda472ffa407b45687d4c6f1784f1e8161d75d092c9442faec2a29cb683d2",
        # GROW and LAUNCH Life Skills folder rename (27 Dec 2026): the moved pages whose bytes change, links and file fields that follow a
        # sibling's new file name; digests taken from the files, never typed.
        "GROW_Estate_v3/GROW_Life_Skills/COMM_W1_Our_Patch_Our_Say.html": "7186c1bec649ac240a2b42dc15e1f1a99ffd31f487f1e1e750b31e8de47588b8",
        "GROW_Estate_v3/GROW_Life_Skills/COMM_W2_Choose_the_Need.html": "5ef2d465eca21b002a7fe8c326630f1ba4eca14ef6bcb7d743e160108df8b63b",
        "GROW_Estate_v3/GROW_Life_Skills/COMM_W3_Roles_Steps_Resources.html": "da32217b73a5bd8a5f0a9c8186f4dc3c42b03b356920633e830c1dbcdd62c785",
        "GROW_Estate_v3/GROW_Life_Skills/COMM_W4_First_Contact.html": "c6d6b555ac05be055b7b3ea6264a68d88692603c1f566d3bb28f92fbb9fc8818",
        "GROW_Estate_v3/GROW_Life_Skills/COMM_W5_Risk_Ready.html": "acb1c731d9e6d408d6948e34510d840930a519399f963865a9a657f485a31dff",
        "GROW_Estate_v3/GROW_Life_Skills/COMM_W6_Green_Light.html": "cab0f94f3393bc0d9c174fea5704eccabeb694d55d397cd5c8b281528ebf6da7",
        "GROW_Estate_v3/GROW_Life_Skills/ENT_W1_Helps_and_Earns.html": "113d6ebcac9f0865fb975efbb491ff258a09832adc743595927135a307bd5991",
        "GROW_Estate_v3/GROW_Life_Skills/ENT_W2_Spot_the_Gap.html": "6756f30de783533a984ec32c0d453102bf24b7abcb59c662c11ba086af65585e",
        "GROW_Estate_v3/GROW_Life_Skills/ENT_W3_Our_Idea_Our_Users.html": "86f5276dcb199fc5060f16ab5079d0e91ae8248c6877281cac5a70b6a02de1ce",
        "GROW_Estate_v3/GROW_Life_Skills/ENT_W4_Money_In_Money_Out.html": "a7d9ff8620caff5da27e55d27c92cb0ef0eabe7229110f51beb3a9db1c713a3a",
        "GROW_Estate_v3/GROW_Life_Skills/ENT_W5_Brand_and_Pitch.html": "cb2b3f421c8efb6cdf4fe48f8062788491b2666145143e2a61591c8b7c814e15",
        "GROW_Estate_v3/GROW_Life_Skills/ENT_W6_Pitch_Day.html": "057a9c8db77de9aa8781cf8c11dc85823df163e92bb9e8bf0a751a450196b883",
        "GROW_Estate_v3/GROW_Life_Skills/GROW_SAME_DAY_EVIDENCE_WINDOW.html": "5fbe7e389db138b793269b70ea47da7f22fbbfab99127582d63a763a64dc73f6",
        "GROW_Estate_v3/GROW_Life_Skills/Personal_Effectiveness_W1_Knowing_Myself.html": "271182f4960b1a4bdc50d5e38b511595236b4a952c67b780ced19edf280f3dfc",
        "GROW_Estate_v3/GROW_Life_Skills/Personal_Effectiveness_W2_Goals_That_Work.html": "abe37a63df92cd70f4f56d36436b609eb6189c50bf2ef00e2abaa70b7e7606ca",
        "GROW_Estate_v3/GROW_Life_Skills/Personal_Effectiveness_W3_Working_With_Others.html": "2ac9f721108f2d4b9ace01b680d3af6b49cfb6a36eed505d4b3617aded3254ed",
        "GROW_Estate_v3/GROW_Life_Skills/Personal_Effectiveness_W4_Managing_Myself.html": "6443c65b2bf5cd14940741606c4821cac64ad642da85b96665d2264594907f58",
        "GROW_Estate_v3/GROW_Life_Skills/Personal_Effectiveness_W5_Solving_Problems.html": "6e500e86c3244f30a10878142ca4f31ff72ae369499c1c690ddd32a758a37ebb",
        "GROW_Estate_v3/GROW_Life_Skills/Personal_Effectiveness_W6_Present_My_Progress.html": "b42049d43d104f4813197720080e57b11faa0f3d399df6770e37b74da7b57e7f",
        "GROW_Estate_v3/GROW_Life_Skills/index.html": "77ab6d39599a3e4a581d6ffc6a0245ef34eb1c49cab109ea7115f71fc7da9d2a",
        "GROW_Estate_v3/GROW_Life_Skills/manifest-v3.json": "6d5e768c4c00525326b64accc0afe82e3e411708d95c4aa283475d56ef138529",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/CAREERS_W1_Know_Myself_for_Work.html": "2478a3191a79706bb0136eb6473aeb26458056980ab27b28e0d64ec44ce338b7",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/CAREERS_W2_The_World_of_Work_Its_Sectors.html": "9f30bf202f2d056157d49a038084b91388e7bc4985c90b1fb4805a7e56febeb9",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/CAREERS_W3_Labour_Market_Information_Pathways.html": "eb3d463f22fc7018dc6fb542014de55c3fd19d8719bf2a2137cd781a4527bf84",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/CAREERS_W4_Meeting_an_Employer.html": "39c05a4607073fe31e79e247641ac33efb183a083417de8d14d7811d4cebe4bd",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/CAREERS_W5_Matching_My_Profile_to_Opportunities.html": "5616adce0e38cdbc552a480fa339665a19d1272c5e5a691d92ae776e75eb0897",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/CAREERS_W6_Setting_SMART_Careers_Targets.html": "cd4a959ea2177454ff5bd3a28446039911d67ab0c44483949d7d517726f22e47",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/COMM_W1_Identify_a_Community_Need.html": "b4c775dc28a5f52d5469d033923722386679602186df3c22bdb8d96c90425ed4",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/COMM_W2_Plan_a_Social_Action_or_Enterprise_Project.html": "77a8c97bfb9e61eeaf9427eb4eeffffbee1fa000cafe06a350f7b497542783e3",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/COMM_W3_Agree_Roles_Aims_Timeline.html": "fe159ad83d09aec54bba1517601a09b6516368a5ab05024b5060da16d6e5cb9a",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/COMM_W4_Partner_with_a_Local_Group_or_Charity.html": "608df23631d4ab38791123f59fa1be4f94604ceabec1b53bc66265605b977940",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/COMM_W5_Begin_Delivering_the_Project.html": "28da681be4471aaef0ec4d6c1503d6cb04150b52fff1c9dc5919b917d2170a46",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/COMM_W6_Promote_Our_Project.html": "df3ddd9fb6d5e76399ad56f5731748c274a2c5a9351fa73e74f8a375bdb385e5",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/LAUNCH_EVIDENCE_WINDOW.html": "01e6c3968af514e0ec6a6317ac072fbebafc284e5d5e0a0ee970dab776ddfc40",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/LI_W1_Self_Care_Routines_Organisation.html": "ffaf1b15fcd142e896c46beffb7442b3556180dfc485356f996d4835031f8280",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/LI_W2_Home_Safety_Hazard_Awareness.html": "97a7a3ad401755ca0b3ab61481b67d770eab60166e71ea98d652633c262281ab",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/LI_W3_Laundry_Household_Maintenance.html": "bf1be006e100ad3ef44b19906fce73b6267f95d902566b010f6ec38fe2e61bea",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/LI_W4_Keeping_a_Clean_Safe_Living_Space.html": "87eeed1b891d9e712c3f0e45b2eb868f9bce5ba2895e29b57586e899f07a135b",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/LI_W5_Personal_Admin_Responsibilities.html": "5246084c9172228973d0da2572ac3701442c89370abe837db74d9d532b00f883",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/LI_W6_Plan_Shop_for_a_Balanced_Meal.html": "220f93ce253b9c8d736da29a7c19ee17f115bd34116d1f14646b11d1a6aa80a8",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/Personal_Effectiveness_W1_Intro_Choosing_My_Level.html": "288550cfc852fa8b935543688b9cd3b57458b9a634bb9ba719c9a93126637d66",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/Personal_Effectiveness_W2_What_Makes_Communication_Effective.html": "d03cc7735dd1e457538b4ac0b4097d61424c1a7fbb263b86cd3c4e6636515c24",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/Personal_Effectiveness_W3_Active_Listening_Giving_Feedback.html": "38434eeff136718c6a4e511c737cc9ab3f9bf13a2da7e519b2ae8d552ff32f36",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/Personal_Effectiveness_W4_Plan_a_Communication_Activity.html": "1f7cf11a6b2735563fabb58f15b309a0cab09c7c1996f2759e775d3840a88cc1",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/Personal_Effectiveness_W5_Deliver_the_Activity_Gather_Evidence.html": "eadb83b236860734bb003f32c021958a77a7512d17dceac5a5df63abd4a88df1",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/Personal_Effectiveness_W6_Review_Progress_Sign_Off_the_Unit.html": "cadf282e5a33297582f689f2b205c1ebbfa660d814d2397ce1e3725e653b2937",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/VOC_W1_Introduction_to_Vocational_Skills_Workplaces.html": "9d9ea76edb0b8d5ea27efd2d5cfce19200da4c122ac30f2171c3eea149ed05ff",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/VOC_W2_Health_Safety_Hygiene_at_Work.html": "bae87d6585ffcac4669fa3799ecce6f87fe2c99e0c4566fd491ed5b091b4ff39",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/VOC_W3_Following_Instructions_Routines.html": "71c3a5596152cd6d67634489b94c0c1d28836e52cfbf18a107889bb3d1fbd382",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/VOC_W4_Teamwork_in_a_Vocational_Setting.html": "b4b54ec529fee52c4c459fe49a9bfd2d8cd23b5a21f1741bc803971d87232ae0",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/VOC_W5_Tools_Equipment_Safe_Use.html": "23220dc2ec024847e0a931ac3babb66d3380b35d2c83753fa2bb49957539c3ad",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/VOC_W6_Complete_a_Supported_Vocational_Task.html": "9dd2398f0aa8b148e75cbbd6d495525676602599ff6f18c8b29d57751aba0615",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/index.html": "2251124e02b8a124a2d6913391c2681d7934e6a6e1bca0fc62b822e0808e3da1",
        "LAUNCH_Estate_v3/LAUNCH_Life_Skills/manifest-v3.json": "5f49a4d34afbbf424cc2aff77d018a37426218c4c203d6aaa4be7977e84e93d2",
        # The three tools that open those folders by name follow the same move.
        "_glv3/tools/deploy.py": "7511cd60253ce268116438a7a29d137d22cdb1264260ecf34e23ec07b625e95d",
        "_glv3/tools/finalize_filename_references.py": "4580ee42c8ae699d6e09a2a34fba1c60f70aee1b5d3773996f2c5f86682561aa",
        "_passpq/tools/v3_tier_gate.py": "8a62411093326ad4647a2f5224ba94903fded8d31aa36a5cf62bb89045e8f2e1",
        # Older Life Skills folder rename (27 Dec 2026): one page and one check that open a moved page by name follow it;
        # digests taken from the files, never typed.
        "5_6 Local Choice/Trekkers_Trail_Runner (2).html": "76a1cad5608129ca18f68d1b5fa049c9d0012b13ab8264fdd993133564fa4bc3",
        "tools/verify_device_wipe.mjs": "e3e23f7d1ce183ba4bc003b427675944e2c7910ee9f5f0b43afb1718c34d4e04",
        # Saved and recent lessons follow a renamed page (27 Dec 2026): the list and the tool that builds it
        # from the rename map. Rebuild and re-pin the list whenever the map gains pairs.
        "assets/catalogue/moved-lessons.json": "779c7215127ba61697c1f850c4b6e809a407c48e96e4b4f33357c110d5a58e1f",
        "tools/catalogue/build_moved_lessons.py": "2230fc486d1475168ca396a5b29ee822c826db60d5ad8ec2e768b2fd7ea2b19a",
        # BUILD Life Skills folder rename (27 Dec 2026): pages whose links and file fields follow a sibling's new
        # file name; digests taken from the files, never typed.
        "BUILD_Estate_v3/BUILD_Life_Skills/BUILD_SAME_DAY_EVIDENCE_WINDOW.html": "fc279f5e9690a57bccf23497250e79bcdffdc064ab0e936fffec9333c490dcf1",
        "BUILD_Estate_v3/BUILD_Life_Skills/index.html": "cf30483571da6969f0b6d2dedf68682b7f4a4ec652188c9668ceca01076fc156",
        "BUILD_Estate_v3/BUILD_Life_Skills/manifest-v3.json": "0183ff279b2c8ac5ace25aa9f5c4663c62c7e11b06147e9823b570103581798d",
        # Art page rename (27 Dec 2026): files that open a renamed Art page by name, and their checksum lists;
        # digests taken from the files, never typed.
        "Art/Build/Spring2_2026-27/BUILD_ART_SPRING2_SAME_DAY_EVIDENCE_WINDOW.html": "55ed854f57fe6f792388f93f4514621f7ffc3dbabfd308042d4d2b0b702656b5",
        "Art/Build/Spring2_2026-27/SHA256SUMS.txt": "d46fd81d18f6ee8b88ec7dbadd203eb1690599ae8bb8d1c6d7851b3f8dde7d04",
        "Art/Build/Spring2_2026-27/manifest-v3.json": "7a9ced53b0081143dc81e51ee4d5102d7de6384e15edff34cb2f5b283d77b92a",
        "Art/Grow/Spring2_2026-27/GROW_ART_SPRING2_SAME_DAY_EVIDENCE_WINDOW.html": "c449023ed40757edc5557b0f5da9e08811984dc5196afab11f7ff0f9cb5e0268",
        "Art/Grow/Spring2_2026-27/SHA256SUMS.txt": "830148a4bb99cc9b16ff20101d2e78ed406868f1d94a13d2784d5eec15cb447b",
        "Art/Grow/Spring2_2026-27/manifest-v3.json": "f285ca0d8c540be2e75ce81db51b9695800df8380059719913ccc4e9a005d9a3",
        "Art/Launch/Spring2_2026-27/LAUNCH_ART_SPRING2_SAME_DAY_EVIDENCE_WINDOW.html": "57fe8260b5b65652fc87303535a5cc9a25ceedfad30460f6664464a51bdcda11",
        "Art/Launch/Spring2_2026-27/SHA256SUMS.txt": "3159bef5c6f76e1ede1a249be0f49b29fc8ae2c172c9119f5b0c08b5e825875c",
        "Art/Launch/Spring2_2026-27/manifest-v3.json": "17aa965f1ddc0f17ef8b26733d2ea175b00eda870133459c9fdf96e7cdb018a7",
        # Assembly reference posters reviewed in #772.
        "Assembly/Behaviour Focus/resilience_poster.html": "d013f89b7262c2f6f1f3e080610408e4788644cdd77b7aaf71e67e12de2d5665",
        "Assembly/British Value/rule_of_law_poster.html": "7c8dfe73b77a62d3bc63ea3c9b9881029ecb4bff35e76a64def8e45f75f0c416",
        "Assembly/KCSIE/emergency_kcsie_poster (1).html": "eea7c3b5b3cde6227c2fd034fe64fb56bc53b0853eed8646748870fcf0b05b15",
    }
}
# END REVIEWED CATALOGUE PINS

# These semantic pins are deliberately outside the movable file/manifest block.
# Neither the catalogue pin tool nor the generic manifest pin tool can bless
# an edited, deleted or reordered original resource, or an extra lesson row.
# Ruling qp-2 (A-wide, os-4, 11 Oct 2026): the original rows are 734 plus the 21 reviewed rows the A19/A24
# catalogue refresh interleaves (additive: with them taken out, the 734 are in their reviewed order, unedited).
# Re-cut 2026-12-19 (ruling thread, names cleanup): the 3 "Planning" rows (former original rows 144-146, links to the
# retired Planning/ folder) are removed; the other 752 are unchanged and in order. Previous: 755 rows, digest 15150552.
CATALOGUE_ORIGINAL_ROWS = 752
# Re-cut 2026-11-08 (ruling thread, label rule): the same 755 rows with the place word removed from their subject, family, title and desc values; no row added, removed or reordered. Previous digest d4714b20.
# Re-cut 27 Dec 2026 (ruling thread, names in web addresses): the same 752 rows with the file path of the 50 moved GROW and LAUNCH Life Skills rows following the rename map; no title, id or order changed. Previous digest be4de285.
# Re-cut 27 Dec 2026 (ruling thread, names in web addresses): the same 752 rows with the file path of the 17 moved rows of the older Life Skills folder group following the rename map; no title, id or order changed. Previous digest 57a57351.
# Re-cut 27 Dec 2026 (ruling thread, names in web addresses): the same 752 rows with the file path of the 32 moved BUILD Life Skills rows following the rename map; no title, id or order changed. Previous digest c8a61ef6.
# Re-cut 27 Dec 2026 (ruling thread, names in web addresses): the same 752 rows with the file path of the 2 moved Art rows following the rename map; no title, id or order changed. Previous digest 9d61cb42.
CATALOGUE_ORIGINAL_ROWS_SHA256 = "2ae9aba3d07bc6f76a5507a9ec7dcdbf92792d3f266a15cdadbe16e3fe4c05f0"
# The appended rows are the 49 reviewed hub rows followed, since UX2 D3
# (2026-09-08), by the companion-pack entries DERIVED from
# data/companion-packs.json by tools/ux2/companion_catalogue.py. The count and
# digest below are re-cut by tools/catalogue/pin_catalogue_contract.py from
# rows it has verified against that derivation; an edit to any appended row,
# a removed pack row or an extra lesson row still reds here.
CATALOGUE_SHELF_ROWS = 880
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
CATALOGUE_SHELF_ROWS_SHA256 = "ea43d2b6f3c05fe953bbcffdbdb0a72a767be9a30a2bbbd945eb50ed71640519"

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
# Re-cut 2026-12-22 (owner go-ahead): the carrier moves to Site main 3eb8da6a, the merge of Site #1006 (cover pack retirement); no other line of the caller file changes.
# 24 Dec 2026. Both references now use Site fee679bd for the Spring Science tools. Computed over the edited caller.
# Site #1040 includes the Slipstream GP briefing fix and the reviewed Science releases.
# Site #1042 includes the reviewed class-list publication and eight Play menu updates.
# 26 Dec 2026. Both references now use Site 8d3fb24f, the merge of Site #1059, which holds the Play records for the game files changed on 25 Dec (Slipstream, six opening screens, Powerhouse Arena). Computed over the edited caller.
# 26 Dec 2026. Both references now use Site 734de4f5, the merge of Site #1062, which holds the Play records for the six lesson-side games changed in Lessons #1196 (labels at 11px on phones). Computed over the edited caller.
# 26 Dec 2026. Both references now use Site f293c957, the merge of Site #1064, which holds the Play records for the three lesson-side games in this change and the two data-file rows for Lessons #1200. Computed over the edited caller.
# 27 Dec 2026. Both references now use Site 724932cc, the merge of Site #1075, which holds the Play records for the six lesson-side games in this change. Computed over the edited caller.
# 27 Dec 2026. Both references now use Site b7d47a95, the merge of Site #1077, which holds the page records and forwards for the renamed Life Skills pupil voice folder. Computed over the edited caller.
# 27 Dec 2026. Both references now use Site c240541e, the merge of Site #1080, which holds the page records and forwards for the renamed GROW and LAUNCH alternative Life Skills folders. Computed over the edited caller.
# Site #1081 (68b1ee37) supplies the reviewed publisher for Lessons #1207. Both references below are checked together.
# Site #1082 (28a70cb0) supplies the reviewed publisher for Lessons #1208. Both references below are checked together.
# 27 Dec 2026. Both references now use Site 55a41fe6, the merge of Site #1085, which holds the page records and forwards for the renamed BUILD alternative Life Skills folder. Computed over the edited caller.
# 27 Dec 2026. Both references now use Site 7d83c0ba, the merge of Site #1087, which holds the four science lab forwarding pages that keep a mission code. Computed over the edited caller.
# Site #1086 (66619de5) supplies the reviewed publisher for Lessons #1212 and the five renamed Art pages.
    "lessons": "2accbf78edd2a303b04ba1be7c2bcfedaaaf3e31390fd99064579039758aa37d",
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
# Re-cut 2026-12-26: the caller file on Apps main (also at c7bf04fd, Apps #276, which the Site builds from). Digest derived with sha256 over that file.
    "apps": "3853eaeb485a88eb7f664f48a09a13c4a47b61fb5465f2033d4f1849a0f8d2fe"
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
    "tools/sw2/check_tokens_inert.cjs": "2e2e3b51fe6f908076f4c43ebff0b4a4387b77cb87ff05a6a710c474a4b302f7",
    ".github/workflows/verify-lundyloop-professional-os.yml": "db2f0404944884869d84349a68b80858f81af8dbfb7eb64ddec71151f7928256",
    "tools/lundyloop/verify_live_bytes.py": "a27f791633260e7e2d8ba7ca2abe5a35db105b9ccbf96d26205628dcc1e636ad",
    "tools/lundyloop/test_live_bytes.py": "972ca2ae06da44722bfd011fda03a361c6011c699f95bb6ce78bca95b71f2e77"
}

# Only the 29 reviewed Lessons deletions are admitted. Keep their names out
# of the source and logs. Each key is SHA-256 of the exact UTF-8 Git path.
RETIRED_PLANNING_SHA256 = frozenset({
    "038d8a0a89ade3ea177296aa072b74842eec8ca22d63ce143d4923b8caf87676",
    "062f6480b71fa738048a188446ebbc9964bcfdd45d0be13f3e664abf3cdcd420",
    "0e5cfe33b2b84a57f79ea498fa08b6870c88dcde1c9e3565e21fe11f138487e8",
    "131f5753d0b4b4e5861de66218687601fd3e6f62e8320a3c613e9b608d4285a4",
    "135b3e23bfb41a2675250efa47173943145ca19fe07c1729457d7a41e837e11e",
    "13b920e99fb4c0309d8106b5e9e1eb27da92c5d1d8abacdde8ef8aee2cfb7629",
    "238eb26c2517a4691767dfb119654619dda51f88505d5c999c00c2b244db416d",
    "28a341f9d4b1fb879d17522dc4e4e2a7a1ba0b857979c0a2b32136e2baf48292",
    "31216e30b0c47e39a6a6f5ffad41174809988bc8f4f56b3c66dcde47a5e6b3ee",
    "39e7522f28115550edfd6f9125aef8e89cf164c399d8a82dd7669942b430c418",
    "3d3ffbaf0a22b65bbc560b1a5145074f469aece42f4ff83688149b744380832e",
    "3f70423ced30affc685ca530e02964fa5fb55886c590f665ed0864dad7b58f04",
    "4afcda917cc11efe19f3b2f86a4825d5d1ea7e0051659407bb7a5602b6029a98",
    "54a0e81056a58b99a957181891496d7971121fc7d8990c47dbf7c92a9906b51e",
    "582232eec42e06a2d6d567ad81653cac1588d5dd88234c28123a34676a429de8",
    "5bbac7aeada465939795d70e8f084f6294ec14716c1fbc270ae73226e5ff3dbf",
    "5e0ea6022da96f419fb0f362565a9a739561046b1cd8827b9e8da9a792ff0d46",
    "5ef210b8f03c3462c6e6a471df7eb051fe03ba1e792a3af16fa493ebcf159d82",
    "611d0e0b1574e0093bc9197b3ebb74d1eeb3c22d9d4ed91ba56502b93985d3bd",
    "714449b9fe9d35d87e47777952684646a582d048706d51917277723d7c5068f7",
    "7a4dffe596bcaac4f1413ffe2552d361e7d9ba31f69d82c187d66f15698a8f71",
    "996db3d2ed76ea0cb07eea5688701bbe1eb4ae394a34898cad19d6d3928cdeed",
    "adc4e9d58215ffc3942d707bcc655137e8068f26298432053ba6cd2c5256a345",
    "d777fb843dd78fd7b9abd9e8dc31f0d89dc724dd98345dc5f1c5dafca5e6b0c7",
    "d85640bf62d3f7c33caffd0a166af8c23d8c594f025d5d621f18a3e544bc556f",
    "de9a2d0c92539abd8192c4ea7afbb1c9a08cbb609fafc981d39d585ad2d6effa",
    "e8a1e989de3876b9a5cc5735a05087cd306cd3f00a069532ed31e0db77495e0a",
    "f5e9e839787a5d308a12bc5f88475324c37ee573e6d07ae2681e03bd80ee6384",
    "f84ac836b3a64c3c27ca7ad52bad7b8e132b5c8843a168c9fc382ce343af6741",
})

# 21 Dec 2026 (ruling thread, re-check item 1, option C): the Autumn 1 Humanities cover pack is retired from the
# public site with no redirect. Its 97 reviewed deletions are admitted the same way as the Planning ones: by the
# SHA-256 of each exact UTF-8 Git path, so the staff name in the old folder stays out of the source and logs.
RETIRED_COVER_SHA256 = frozenset({
    "0125af421e24119d672d6174c74e150020a945927bfe45530ce165419835c71c",
    "01795eb0e70c4911675c1298e880b9ca328f8aad165e017f8d2717bd81db45b2",
    "10b71c02dc38409e0267cac963c2587b43674fdf7ccfb14a0ba70f387343761b",
    "1140e1ba7c9f85c400dfaec55e81a792377cbb3b461585ffa1008b95c0403d1a",
    "1582ab6e05dd132eb63082376e251f743f29b43d9b4a4fb8be2f116386fd5e78",
    "1584bc1ae05342cefbaf544ac05afe1fbaf715faafd13842c0958a9969e8f555",
    "164c2b7895cdde1fb24eea07fd105aaa3ea3291f19d529d0a0bd711991acc52b",
    "1acde70f9db5a23ed9dc1474fa48604d4d5190d5cb09fa62f5eb815d64ea7ac9",
    "219bb850463ed278c9e031e82c010e8b2ac71c110d67d90931a20de754c21623",
    "27c1bb44c152cbb6b1186f19e54bf7f381e90d482dc442a492e539b8afe3e692",
    "27e57110ed8e9a757c80b357a5f93ac95dc5effd66502c828d9a495b3a7e71a7",
    "299dd89950fe328e09545b07fc95849fb299eab9f42653506302d686508fd7d7",
    "2abf4085fc3b698439e63d6f901f400e307ac17857f4038cc8ec330a5b8f15ee",
    "2ebd4f7d53b0c486da4512b7a4e29a21091de002127395f8cb39117ea3428ba2",
    "2f6e50ab23a6d335c4dc545fdd42b7671f6dd427fad3df984a86e3e77fd4f4d8",
    "31ea91a6c22808c0016568f02e8fb1ec5a801ab3b0ab40dda8107ff05db6145f",
    "3707a159cdee839cdbfce09eee6dc9a58d96d9b5a15e293fd2d5b439f71aeaf9",
    "38f26c1964a50eca2b6debfd72c605f1b7fb7fc77b463074ffffd892761cc5b9",
    "3e4e4bd6116a5a991dfc576eeecf967ad13c1c14f83dc96c0d99e89e0a1230f2",
    "3e7ba0d713a8753da49f1a37630dc4105108286fe9170ecc393db6f4db0721a2",
    "3f7b18e17d7fb04cb5aabcaaa417c8f459e38a761349814b1cd89b00fe795a15",
    "40c921b1fc662e6652a4489700495d608d11ee527866325c3f0e4a18ce748d0d",
    "419e79b7976a7cab30ff18e55874250eaad3af95cf6c1cb403fd238d72f02753",
    "44fec1608469d8fcf484eb33b954ca805d52a4c6e11c14311e6d759898428973",
    "465fdc119d97209ff2757c9b0baa0589f9275af3ce90dc4687b695366dd7242c",
    "477f48d86716fd50beeef05cfe47ee66e6dfd74e394042366cd895f8aaec5f92",
    "4d2e036f9303e90236ba63b9e7359d0885b9d22ab5b2d3ec85b92585cc7a0b58",
    "4d7d7bb2e815f14bbcee5edd9e4ab033842a3489ad40af8cde7c6fad4bc9e71e",
    "4f526911fd95b50fd2f34b85a44229f2fac62f48b12ae8545873ddd737e130a5",
    "504ff493a3ba456209908f60d2d9c4bcbe85827d7c353a519160f68e8a7232a0",
    "50d134fcbb4c1541d62df123838d156721bbbf62ae02db94298470acdea49d95",
    "5539c38feb1bf9131de9090ae8d616b81104029c1c3407864a710ff3372c9921",
    "58f48d15bca0cf7b405c0e209d37de8e4812efe36a2d464d0fa5a860856479fc",
    "597a2fcfb6efbb74873108f5d440b6290a64524e2318ea5bde9dac26cd91639d",
    "5985e98518668b3bc5853203f20d67a76bd8323e7710d2e501e91f5a6a8cb1e8",
    "5afc873e7ddc2105e2dbdedb45115addb12384d13176e0e3d336691a8cc8aae3",
    "5f623e9f8e649ef0659b1f26620e90815594daa4ef917672645f6f3320560b7d",
    "626930ed234fbfec22aa1ee729274e5620c442b80aa68f8d8bb2d461c01e24aa",
    "674731df11bb74d2fca5050806df1357947d154473b6abc3ba196797dc1f257b",
    "6ce38a1e9c1759e8f661dd061ce8e40d4a17193df7a54d73866f6e293bafb552",
    "6e7a6ed4ce5f6dc91afc5b9c12141f4df1873fc3b3d8ae49548c7726c223c5d0",
    "6f364328a7a7d73382cac52faad2991a2a6afa1fd2a5d92512ac5283b0199fd1",
    "704be458574b9239360e11a230b7baca560276187aea3147e39679b6bdb6090f",
    "72ff10a3e0faaa87e09ac4fc333ad37e0788dd4a669c0aec52e4ad05f032d2b5",
    "780e6c1395476343dff351adbf86be828495d98480c0b05e2e13d83d9ad01bfc",
    "7a561701a224a38f919201715b24c11e7e41e9b4dfc43c1a164ab4e7b7c4c349",
    "7cae9575702c68ccadc7fc908cf7b31ede06a77877c05621ce3d676aec42c20d",
    "8239ba2989ea5b4b84d2dc62e8f3408530a3fff8eea820e7f36ac56c951d5200",
    "8548bb8a0465b5c9a390ab646d2de28a79d8c6f21ce6e88b8a2c3913c403e015",
    "8565a868af9d8afdc0214f8e0efef39b775955c781ddb51aa20b85ec185abcb6",
    "87b0a25a6d8ed75ed874dd0932fe142f5d70e7c5b7f33bcc30bdcc43fd2826cc",
    "87c0cf9f880e84e4f595dce9bc3a4a69e4b63beb687936c762dba14f300b6137",
    "8c634d74d88d6383ec820e98ed059e643115d9c2364214cbe6baa73bc079341a",
    "9604d20c9f74f7fbc44b372fbae0c123e14cdec80c5d2a6d99e518581dcf8278",
    "98fe19d04c696e5f8b9f15bbb7631cc2fa80e3067a3fac41205c61016e5c3be7",
    "99d223ddec637154ee415127c43c8ea22e682826ee8d877158a91c3c41ecc4f3",
    "9a058858b60718c37a0670c91eb32e0ee49f02c6056002545af536a056e8bf3e",
    "9a9ac29c8d6fd542883f3bff1a3e0d19521a4daa34c2c992f99c28efcd24398c",
    "a2ecaa0cfedee8083b3c94099f3f27578921b0ed7125cb1bcc2341f9427339bd",
    "a45f19fc78efcfbde9e69dc72415bcf2a15af294884471ca489940aa37a3e2d9",
    "a47967219622779980280b74b0b586e24bb5ac6bcc74949c1a7ce6619fd3bab2",
    "a48e8167218d5dcdf9ae45a3e95f44ee44d4a6cb7ed96899a3c2cb4e9f57dc1e",
    "a77d92e02d2f331e9edcfae90e0c855974b793679363f32ed005a6a7ccdb849a",
    "aa85cdbbb2f7d31b7a731dcf157e8bae95f2040fb119fd2dfe640289abd8dd9e",
    "b6802b0612491a9e382555ed234664199726b8023d00253b9bb54d82929bdc69",
    "b93cd841f6ca4eb4ca5075402c1b9d9f7280a72063b8e9f7a9b354bf127db8ac",
    "b9652bfda440713c72b57a8f91aa88534922c29bdbbcf1ca0634e5beee125608",
    "bc66c240549dc2ba15e80b424ecfe641806ac9995d3f537d172a4d14a75c619c",
    "bd0025449963d9a17a4c931c54835f1f8bb021594c133c775da8fdef3dab53e2",
    "bdf56e1483089ad97617d6ce609d67b4319588345cb78e53dcb30a91fde5fdba",
    "bfe16823fc81caa9f7046490aec2452a044b25afab8ba91f99feb550bd185e7c",
    "c24c2603d6d5006af4c65b8c3f8beedb2810da3a4ca5ef524a39cc02cff83854",
    "c391b174aa4ee9656778ffb304709f64f4d792f17d0fe8fbba6c8b321742446d",
    "c652974f0057eefd393c2b494f7dda02da547953a22a1c459a4b99b9338fe8a2",
    "c6f18c924af05993dc360450a71958eec9bfd2e8cad0ca89396db94c54b541c1",
    "c7e50eb5014163e815723e0c9c83451f447ff82caf485d1cbd02fc474d02bfe7",
    "c81f1e9188ed358f999107a01dcbecdd4e115ee308d3d1dedf9e235205a3f2a0",
    "c9cbc75ad8ddf1fdd0518960274363997777e149e40df2eb97583534cfd2bb6d",
    "caa59d1422646d3c20884dcdfd97c13f82917c25a20e071340c9eefb5a7f7856",
    "d4932237ba135a915082ef14097ef884f8d188b4ce9299f9c4dbab4e5aaa4e5b",
    "dc406ec2dd61cb95d777cc6d8fb91a8cbc0055a4ae6cd598608386c273de8279",
    "e108bcbb6deb14f166dbf539f071f8dd96c258899ebad54aac1c313aed373e45",
    "e1babde00fcf04199a75016ea5a7860b986a1d174cfc31987662acf9fac85968",
    "e504e070482a6d8c150f545a4c2a949f038fd55f317d463071a855725d032438",
    "e659e0450d5f63efd2793193c0b49a9c8d80a550145a04b72481cf930db66ffb",
    "e792c4895d4f5b6877471a6a6ca10ca686d3b5a3ea6b375fbea2ad89c534f38c",
    "eaa7fa7532027f049eda53e95028ee94cc08a274983b1482010fa0e7c0034562",
    "ef6840bfd5895afb4599bbe07cec02e59b63142f79d2c06c47b91288de09f837",
    "f186d85d1890d94294de722f3f3b08b038a504e4f41b315e710b00852a3e3daf",
    "f5b3d28923e8e8faadf2253064b3e6bc5cfcf315a4175e0237c06099594f4acd",
    "f62dd23a9d8af982621ab75139e6e5c775e1e9c3e877a1d072b72928c95dcbbe",
    "f727b21ff0cba196d697659a3ffe1e1be08abf2ea93b632a40c8303095e156e7",
    "f8dd9e8e99cd83e4865c14869deee9d22cd5d3b6f547f29627c8c6a077989b96",
    "fbe46ccdaa4cff7b3caf78f0368c86b5afc68db4183501a2f97855fafe711736",
    "fcb08fff6d93f8e27111d335472e9368fe6aa8c15adddb99cae4569e38db75c2",
    "fcfe0e2ba1e5886557694aea9e6f31072f3965087bb3a107363e43b73ba151f3",
    "fdb766b82f0b714f5ecb032c250a98d417083004a1479928613d64a1e88c4bef",
})
# 22 Dec 2026 (ruling thread, r1258 (d)): two unread _sx2 evidence path lists and the plain-text pre-UX2 hub href
# fixture (replaced by its digest form) held listed names; their deletions are admitted by path SHA-256 as above.
RETIRED_NAMES_SHA256 = frozenset({
    "828600169c18a02095ca3d11d9d6343bd50b256a437808ccea6abbf49f238fdc",
    "9f8bbfeedd5655ce7c6d6ccace1047b8023eb1d088b6169abf10ea0056490c54",
    "d5458eefff35a6e2cc959dcb5ac52edf6cb827e3aaa271ecd35bb5b38f39498d",
})
RETIRED_PATH_SHA256 = RETIRED_PLANNING_SHA256 | RETIRED_COVER_SHA256 | RETIRED_NAMES_SHA256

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
    # Hidden names gate (r1255 19 Dec 2026, extended 21 Dec 2026 on the ruling thread's word): gate
    # machinery, not a served file. Its own workflow runs the self-test and the change check on every PR.
    "tools/check_download_metadata.py",
    "tools/download_metadata/generators.txt",
    ".github/workflows/download-metadata-gate.yml",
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
    "tools/ux2/fixtures/hub-hrefs-before-ux2.sha256.txt",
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
# 21 Dec 2026: scheme copies have blank editor metadata and neutral provider, award,
# calendar and week wording. Original qualification codes and historical lesson provenance stay intact.
# 21 Dec 2026: NSC0 programme wording, current source copies and the corresponding
# weekly extracts. Archived Version A and historical lesson build records are unchanged.
SCHEME_SOURCE_EXACT_SHA256 = {
    "_authoring/science_2026-27/_toolchain/scheme_references/LAUNCH_Science_SOW.json": "d991d508c9e2defc10ad7bc2b982f3b43663e566f0f95df64fd7f7de2c1d553c",
    "_authoring/science_2026-27/_toolchain/scheme_references/GROW_Science_SOW.json": "efca9021ea1aa0cbbb1e9200eb703faa264edb8994fd377de2015b985b19fb5a",
    "_authoring/science_2026-27/_toolchain/scheme_references/BUILD_Science_SOW.json": "1212ff9f757559ad9a060d037e88e37472c2f23e9b49e1a5b5e6fa3aee1f123e",
    "_passpq/DECISIONS_YEAR2.md": "045146ae58357f4f92996be5d2f4a3c6e5293cffd19e1bd4d37e9064ea213461",   # rp-2 (a): Group 2 record line, not served
    "_sownb/VB_STATE.json": "fd21c2f5a6affaf7b5f495af3b2e8831897493e361ed7de50ae57e5bb85eb01d",   # rp-2 (a): Group 2 record line, not served
    "_sownb/vb/WRONG_BEFORE_RIGHT.md": "37adc9cf88a7f9832e8844e1f8681e9bfb76fb8866d6f53959a05add42b521bb",   # rp-2 (a): Group 2 record line, not served
    "Build/_Archive_VersionA_LivingIndependently/BUILD_SOW_2026-27_vA_with_LivingIndependently.xlsx": "f53cb63ff1ba3344a37e11b9edfd375309448ecce595843d4bc83a31d2f972b0",
    "_authoring/science_2026-27/_toolchain/scheme_references/BUILD_SOW.xlsx": "9143e780a6654e97b98c3cbd8429531836abe2f8c6bce2592416fff0b79d2a73",
    "_authoring/science_2026-27/_toolchain/scheme_references/GROW_SOW.xlsx": "7fed1e0edebdbe067b7964a6f2de874d6931baa3fe7e276f7505e12b7d2c01b3",
    "_authoring/science_2026-27/_toolchain/scheme_references/LAUNCH_SOW.xlsx": "cbfc28d56a90b05e812f305268268f143b231bbfbc1d8d787fb9681c5f377d47",
    "_passla/inputs/LAUNCH KS4 - 2026-27.xlsx": "c707a1b29ddcd0fdb48149641fee8b7c82b05fecb8e47f7078c1f94efa494317",
    "_passsb/inputs/Build SOW 2026-2027.xlsx": "9143e780a6654e97b98c3cbd8429531836abe2f8c6bce2592416fff0b79d2a73",
    "_passsg/inputs/GROW SOW 2026-27.xlsx": "7fed1e0edebdbe067b7964a6f2de874d6931baa3fe7e276f7505e12b7d2c01b3",
    "_passsl/inputs/LAUNCH KS4 - 2026-27.xlsx": "cbfc28d56a90b05e812f305268268f143b231bbfbc1d8d787fb9681c5f377d47",
    "_sca1/inputs/BUILD_SOW.txt": "b09b803450218657e5442a447a97ddec8c57a9dfd643d976a062179876239322",
    "_sca1/inputs/GROW_SOW.txt": "1a31c0aca980261e7ecbd902d75401b024e07fd34fa0219edc1838606ffb8969",
    "_sca1/inputs/LAUNCH_KS4.xlsx": "c707a1b29ddcd0fdb48149641fee8b7c82b05fecb8e47f7078c1f94efa494317",
    "_sca1/inputs/LAUNCH_SOW.txt": "3669406b280c7a6e0a2042aef964071307309a482c02090e3254c779f6454ced"
}


# RULING wa-2 (c) (26 Oct 2026): M1, the subject-folder rename. The files M1 edits in place (outside the moved folders)
# whose new bytes are the rename map applied to their previous bytes (with M1's digest re-pins), each admitted by its exact
# reviewed digest -- the same rule as SCHEME_SOURCE_EXACT_SHA256, no folder, no pattern. Generated from the new digests
# of those files; the proof that each reproduces is in the readback. Any other byte in any of them reds as before.
# 26 Dec 2026, pupil voice folder rename: two rows re-pinned in place, _glv3/PROTECTED_TREES.json and
# quality/LUNDY_HUMANITIES_SPECIMEN_MANIFEST.json. Their new bytes are the 27 new pairs of the rename map applied to
# their previous bytes; the first also takes the size and digests of the one moved page whose bytes change.
M1_RENAME_EXACT_SHA256 = {
    ".github/workflows/arts-award-legacy-reader.yml": "7a913da583eb3af9ade0a5f0e434611f911da34c45f093a0169794ad1c9a6a7a",
    ".github/workflows/arts-award-reader.yml": "73fba96fa95fe427f490594011231376fe4df8b9cdb842721930cb4dffdc114e",
    ".github/workflows/glv3-production-byte-check.yml": "163dc2128564b19346fdf761d81f4b7a491454091c0d13dc1247def4cf379b1f",
    "BUILD_Estate_v3/index.html": "49c06f190b1f45565ab262620d10879a3dcbe84478ba946d2e385eee9d4f0276",
    "GROW_Estate_v3/index.html": "3e213f175537d9a29dc850c2088fc7e717bb72e7b3914cbc6818e79d29ed379a",
    "LAUNCH_Estate_v3/index.html": "a2256ab528d4a26b5ab6ba81665ebf91d1a8a5e0e560904a3d8c4da27b1cdeb9",
    "Launch/Slideshows/LAUNCH_ART_W8_Complete_The_Review.html": "cac083b1fa61722545dd14c4597aa3dcf236b5ed05eb8416d4276b71501406e8",
    "LundyLoop/tools/print_pack_audit.py": "a2297e2db4a0c91b4dcb5f54bc9254f28e7b5962442e806fe55cc6de30db26b0",
    "Teaching_Packs/LANDING_MANIFEST.json": "60db3016994171e92ee00e8ed76eaf39d4724f9b5322fbdab2ad64ba6f357078",
    "Teaching_Packs/index.html": "358d350e6bfd5bfd64d1e08745c3af0aafb73f2b4e1d09360b40085d45d5d461",
    "_glv3/COUNT_RECONCILIATION.json": "a8b02a98b9c557474b19133177c2d03ddde94557289dec346ea15fef87f033f5",
    "_glv3/GATES_STATIC.json": "a76c1bf3da7bde52805dd68cdde71766e852d77aefc038881660329f64f0f979",
    "_glv3/INPUT_INTEGRITY.json": "9356996b209ea80db820a892afc2babf4499fa52f4dd2794439661306abe3020",
    "_glv3/PROTECTED_TREES.json": "deaceb3c5311d12ce17036fddb689316e524d94bbf84cc849f133ec5b0b01dc0",
    "_glv3/run_manifest.json": "9962a0c486ecca6f158e095299a76a00f33d5de99f54c21c35779479f30160f1",
    "_sownb/feb/tools/g18_content_floor.py": "7ba0fa91a6462a3603387bff57023ddb813e75f5fda0cb995c04b702776e3718",
    "_sownb/feb/tools/g18_measurement.py": "37d79bb3d0b3fab60abaca58b1da099b867cfe08f1f70b22a50a469d2c5758f5",
    "_sownb/vb/tools/attribution_control.py": "6583d41561555b64a1d01e92cf7b5c71ba52a50a1442eb60c664b8e2393708ab",
    "_sownb/vb/tools/cell_coverage.py": "255d6df5e9524aeb44ad186f2fb3ba46d4ed037d04a9a1e698d7f5a83409e17a",
    "_sownb/vb/tools/g18_v2_family_floor.py": "c368d6600e44a782c6499273664f7802282660554d3d72fa5eed701556937ea0",
    "_sownb/vb/tools/g29_plan_binding.py": "6cce40c3b0812e145209459b7d2228ebfc8131f80c966552ddbd7ee1ed966264",
    "build-anim/inject.py": "5aff881a7a3b874eede704128e44d20f2bb70105e21b74bf4cd042aedd2cbfa9",
    "checksums/SC3R2_BUILD_A1_W08/SHA256SUMS": "035dbbcec311aa22818ff362f7a72a74e58a9f4e2338ce98cb5d56a083fb0015",
    "checksums/SC3R2_GROW_A1_W08/SHA256SUMS": "771bcbae1b106f7621ab2d2e04540b208845fc587906afa939592b45fc8d1de9",
    "checksums/SC3R2_LAUNCH_A1_W08/SHA256SUMS": "016b1f049447497a019f97b0bc62aa8ee3e11ea73f635d53ff942df743fc1f37",
    "grow-anim/inject.py": "9e4713ce537b37692593e5c9a185e8a5f17f24e45782a768b1e39bbe6e256b0c",
    "grow-anim/wire_lessons.py": "f047f8e88fad8b22219a8bd005a1aa19c3d43bb835abf0dcd76d605669845720",
    "quality/LESSON_AUDIT_SCHEMA.json": "e8488124a719d0f8aa535fdfbbfbc1cb1b7ff2ace86d83090bb9494da2816406",
    "quality/LUNDY_HUMANITIES_SPECIMEN_MANIFEST.json": "f16889d9c53a4a921a7c99cdc8ef37e4ae4f993e380d5a2e876825dfb81cc5fb",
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
    "tools/build_staff_pack.py": "4bff7fb1ae6f4bb75d74d8a793f4ae9cc3b8df7439b3470a591d3515d8abf535",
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
    "tools/hum/check_dialog_audience.cjs": "94099aff4a6590279b3919c02156f4175112c7ff677d8c516b37fffffb65e099",
    "tools/hum/check_lesson_floor.cjs": "76bbb898e50f26e24c0f1a7a67c1246eeb114454745a9e834bd8d681352e9d87",
    "tools/hum/dialog_audience_exceptions.json": "d51007d103417698b8f2871bd8cb51df84b26f1d5e9f3bbcc3fa970bdca0c89a",
    "tools/hum/fix_dialog_audience.py": "ebe88f05eb8cc8ee4ff7214e720e33ac1c4f2bdfcdc1d8f05876b7a868222f36",
    "tools/hum/lesson_floor_known_red.json": "2a3795e23fbd1d77bcd313ef2b60555ac1a716328ecc269625faf387ac12014f",
    "tools/humanities_resources/STATIC_CHECK_RESULTS.json": "2685e713d6ce5d5367a26ea03ad9c9210c071ca9863859ee3a96dab838480d1e",
    "tools/humanities_resources/browser_checks.cjs": "11226abcdec1f97bdc5ff36c9883cdf8ff9a5a53c04402c0c9888de62572b5bf",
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
    "tools/rx3_land.py": "58b408c4ce7afd3fddf6fe2f36ed07aad38a6ed8e5a5593ad3168ea10069ead0",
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
    "tools/ux2/lesson-outcome-baseline.json": "6e233d34f486a59d9a9e03984a1dd0ce890e45c362e070007efb89fada25260f",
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
# 21 Dec 2026 (ruling thread, re-check item 1): re-pinned after the one line of the retired Autumn 1 cover pack was
# removed; no other URL changed (build_sitemap.py --check already differed on main before this change).
SITEMAP_LINKS_EXACT_SHA256 = {
    "sitemap.xml": "736756745ac53ce973104279f234d98a7753d27ae39f427c4bde478ec1447865",
    "tools/catalogue/build_sitemap.py": "9ec82b2dac4cef9b1e2ad46cb3c2ead04258865d1671c44be018ee78b0b2e198"
}


# The reviewed classroom test revisions, additional group checks and workflow.
CLASSROOM_CONTRACT_SHA256 = {
    "tools/mytools/offline-companions.test.js": "2e4051aa6e85cbdb2512f6b22761e8c2a1a77147ae4dee2f23427da52121c83d",
    "tools/mytools/setup-pack.test.js": "e202a8e62c07834318ef4d4ae8d1e8283b13d59fe172707e95542653b819284a",
    "tools/mytools/sync-terms.test.js": "e28219eb31d276095fb0a382c0c2f0d5cbf86604e3d36b0d26677c56a25313c6",
    ".github/workflows/classroom-term-checks.yml": "f9e976a615b993156b8d2139b15b4e12f561112ecce9766d57b154e2f58ad43c",
    "tools/mytools/class-groups-and-day.test.js": "f923935cff677bc915c50dba3f157d308c1c684406c008119fd37295b9285cbd",
    "tools/mytools/task-code.test.js": "c8f6b1b582371d361a6c7378c9bd9648c2e231afa2822ae813450a0ade553798",
    "tools/mytools/voice.test.js": "086b4928eb7ee5cb813c5b4a4f978a99b5a93dcaf30f7bcc311e6ba05e5a836d"
}


# Reviewed December display, accessibility and privacy corrections.
# An edit to any other bytes still needs a fresh review.
DECEMBER_CORRECTIONS_SHA256 = {
    "5 Intervention 10/InterventionA_Battle_Arena (1).html": "f597f36ea0501c5759d520459b987bccfd9a42223d9e9d559d10c911273a6d57",
    "5 Intervention 10/InterventionB_Escape_Room.html": "60b1a260505621b02ccb57faf2f8c512e39631a730d1600af757af80d45c6b53",
    "5 Intervention 10/L8a_Powerhouse_Arena_TeamQuiz.html": "57ba30f3a60718c8357ccd4b253e33a7c13ccfb495ff22bf282d1f458860b5c2",
    "5 Intervention 10/Lesson_VIR_Pupil_App.html": "be3f54e384928090599a429477e9aaefda67893ffa02841bb7f47497b42667a5",
    "Games/Neon_Snake_Overdrive.html": "a0383bed9b0b9f9c2cf410ec011a95c3f1dbdae33c5bca8121bad2662e181ece",
    "RELEASE_LEDGER_2026-08-16.md": "9669f366c36d6f913fc7a5028a9607301a6caec2bfc3369b84838ea972f4342d",
    "primary/year4/science/autumn/group-classify-living-things/index.html": "12dcd7f3c204229698bd599cbbcae43848f744aff7ba7543ef6da71b573075e2",
    "primary/year4/science/autumn/states-of-matter/index.html": "5c2e34f72d96ecff54ed13857d229d7fe935f9cb6987387c3b73453967ed8edc",
    "primary/year5/science/autumn/forces/index.html": "ab8873511d9f675a9a2a59088d61e4fe61cae4a006165ec9ec8422208de0a39b",
    "primary/year5/science/autumn/space/index.html": "ba3cc9c6e6ab3514d039f92742ac035b05fc98c55955c4a1c36e0e7462a7974f",
    "primary/year6/science/autumn/living-things/index.html": "ae097eabf4f553b8d8a9b175f073ce876d56cc4396a2d085d540d210ef226124",
    "primary/year6/science/autumn/renewable-energy/index.html": "7550e7430d95e870cde604119d189ebc341c1c605f2b78a599ddb14a80269c2c"
}


def exact_byte_admitted(root: Path, changed: set[str]) -> set[str]:
    # 21 Dec 2026 (ruling thread, re-check item 2): the 10 GROW worksheet digests moved with their redacted PDFs.
    exact = {**DECEMBER_CORRECTIONS_SHA256, "tools/grow_resources/SOURCE_MANIFEST.json": "ad1ba86545e84fc9c519c90b16424c7ffd0eb666c2be257d8fbc0581d19a14b4",
             **CLASSROOM_CONTRACT_SHA256, **SCHEME_SOURCE_EXACT_SHA256, **M1_RENAME_EXACT_SHA256, **WB1_MOVED_EXACT_SHA256, **WA3_EXACT_SHA256,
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
RENAME_MAP_SHA256 = "62e8c09fbdce41e56e86ac264a5d8041c0e87b84ed3e2e737df00c6dd2493122"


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


def reviewed_download_changes(root: Path, base_ref: str, rows: list[tuple[str, str]]) -> set[str]:
    """A move is valid only as part of this complete, byte-pinned release."""
    import ast
    verifier = "_glv3/tools/verify_change_boundary.py"
    source = root / verifier
    if not source.is_file() or digest(source) != CATALOGUE_PINS["files"].get(verifier):
        return set()
    tree = ast.parse(source.read_bytes())
    records = [ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
               and any(isinstance(t, ast.Name) and t.id == "PRIVACY_REPLACEMENTS" for t in node.targets)]
    if len(records) != 1 or len(records[0]) != 23:
        return set()
    key = lambda path: hashlib.sha256(path.encode("utf-8")).hexdigest()
    old = {r[0] for r in records[0]}
    new = {r[1] for r in records[0]}
    changes = {key(path): (op, path) for op, path in rows if key(path) in old | new}
    if len(old) != 23 or len(new) != 23 or len(old & new) != 15 or set(changes) != old | new:
        return set()
    names = [path for _, path in changes.values()]
    base = subprocess.check_output(["git", "merge-base", base_ref, "HEAD"], cwd=root).decode().strip()
    before, after = _tree_entries(root, base, names), _tree_entries(root, "HEAD", names)
    for src, dst, oid, prior, current, size in records[0]:
        op, orig = changes[src]
        action, replacement = changes[dst]
        if before.get(orig) != "100644 " + oid:
            return set()
        if src == dst:
            if op != "M":
                return set()
        elif op != "D" or action != "A" or orig in after or replacement in before:
            return set()
        if hashlib.sha256(subprocess.check_output(["git", "cat-file", "blob", oid], cwd=root)).hexdigest() != prior:
            return set()
        file = root / replacement
        if (not file.is_file() or file.is_symlink() or file.resolve() != root.resolve() / replacement
                or file.stat().st_size != size or digest(file) != current
                or after.get(replacement) != "100644 " + subprocess.check_output(
                    ["git", "hash-object", "--", replacement], cwd=root).decode().strip()):
            return set()
    return set(names)


def changed_paths(root: Path, base_ref: str, rows: list[tuple[str, str]]) -> set[str]:
    """M and D rows of a --no-renames diff, with each move the rename map names resolved: the old
    path's deletion leaves the set, and the new path joins it only if its bytes differ."""
    changed = {rel for status, rel in rows if status in ("M", "D")}
    changed -= reviewed_download_changes(root, base_ref, rows)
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


# 22 Dec 2026 (ruling thread): the staff name key list leaves the tree for an owner-held Actions secret
# (MBM_STAFF_NAME_KEYS); its deletion is admitted by path SHA-256 like the Planning retirement.
RETIRED_STAFF_KEYS_SHA256 = frozenset({"7a009b7e6bebb8012b3a96799d4efe8cdf7bb803c02163e16423f524100b2608"})


def planning_changes(rows: list[tuple[str, str]], kind: str) -> tuple[set[str], set[str]]:
    """Return reviewed deletions and attempts to put a retired file back."""
    removed, restored = set(), set()
    if kind == "lessons":
        for status, rel in rows:
            if hashlib.sha256(rel.encode("utf-8")).hexdigest() in RETIRED_PATH_SHA256 | RETIRED_STAFF_KEYS_SHA256:
                (removed if status == "D" else restored).add(rel)
    return removed, restored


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
    reported = ["planning-" + hashlib.sha256(rel.encode("utf-8")).hexdigest()[:16]
                if rel.casefold().startswith("planning/") else rel for rel in unexpected]
    errors = [f"standalone/offline boundary violated by changed files: {reported}"]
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
            rows = list(zip(fields[::2], fields[1::2]))
            changed = changed_paths(root, base_ref, rows)
            removed, restored = planning_changes(rows, kind)
            # The fence below still sees all changes. Ordinary additions remain
            # exempt, but reintroducing an exact retired path must fail.
            review = (changed - exact_byte_admitted(root, changed) - removed) | restored
            errors.extend(boundary_errors(review, kind))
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
                # Since 1 Jan 2027 the one deck still fenced is admitted at its M1 bytes, so the red control for it is the
                # one-byte change in the loop below. It may not be skipped: every fenced deck is in one control or the other.
                one = next((row["path"] for row in fenced if row["path"] not in admitted), fenced[0]["path"])
                if one not in admitted and not fence_errors(root, {one}, "lessons"):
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
