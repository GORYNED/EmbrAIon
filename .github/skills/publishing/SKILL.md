---
name: publishing
description: Use when the owner asks for anything for goryned.com or "the site" about a project - adding it, updating its texts, status, version, links, screenshots, cover, icon, privacy policy or its own page - and after a release or other change the site should show. Covers the whole publishing/ folder.
---

# The publishing folder for goryned.com

A project owns a `publishing/` folder. The site pins one commit of the project and builds the project's card, page and
privacy policy from that folder. This skill is the order of work. It holds no list of fields and no format rules:
those are read from the site each time, so never work from memory or from an older folder.

This skill comes from goryned.com. In any other repository it is a synced copy: do not edit it there.

## 1. Read what the site accepts now

From the project folder (in the site repository, give it the folder of the project):

```bash
python .claude/skills/publishing/check.py
```

It downloads the current contract, prints where the rules are and lists what `publishing/` lacks. Read the rules file
it names before you write anything. The schema beside it has every field and its allowed values; `template/` is the
starting folder. For an own page, `page-rules.json` lists the allowed elements and attributes.

Exit code 2 means the contract could not be read, usually because the network blocks `goryned.com`. Tell the owner
that. Change only facts in files that exist, and say that nothing was checked.

## 2. Gather the facts

Take every fact from this repository: what the product is, its status, platforms, dates, links, what data it handles.
Do not copy an old text of the site. Read the notes the project keeps for the site, if any (a handover or release
document), and check them against what is true now. Ask the owner what only they decide: the address of a new project
(it is for good), ownership and classification, and whether a privacy policy is approved for release. Where the owner
cannot be asked, keep the existing value or leave the part out, and put the question in your report.

## 3. Fill the folder

Follow the rules file for every part it describes. In a folder made from the template, replace or delete every value:
some pass the check as they are. When the project builds its files (a script in `publishing/`), change its sources and
run it. A design of an own page is the project's choice.

Never invent a fact, a screenshot or a legal statement. A policy is released only with the owner's approval, and a
published one must not disappear from `project.json`. If the folder names a policy that is not approved for release,
leave it and tell the owner before anything else. List wording you wrote for the owner, such as a summary or a resume
line, for approval.

## 4. Check that nothing is forgotten

Run the check again. Clear every `MISSING` line. For each `CONSIDER` line, fill the part or say why the project has
none. Put the final output in your report. The check only finds what is absent, not what is outdated or wrong:
compare the screenshots, texts and dates with the current product yourself. Where the site repository is at hand,
follow "Validate locally" of the rules; otherwise say that the site's validator did not run.

## 5. Publish

Open the pull request in the project, under the project's own rules. Do not merge without the owner's order.

The site pins one commit of the project, so a change appears only after the pin is updated; say so in the pull
request. A project the site does not list yet also needs its entry there. A new pin brings everything `publishing/`
names at that commit: tell the owner what changes, above all a privacy policy they have not approved for release.
