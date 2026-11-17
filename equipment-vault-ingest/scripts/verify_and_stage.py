#!/usr/bin/env python3
"""Verify equipment-vault-ingest downloads and notes before they land in Obsidian.

Standard library only — Python 3.9+.

Primary use, exactly as SKILL.md Step 2.5 calls it — verify every PDF in a
device attachment folder starts with valid ``%PDF`` magic bytes, so a
manufacturer support site returning an HTML error page or login wall with
a ``.pdf`` URL extension is never linked in Obsidian:

    python3 verify_and_stage.py "<device_attachment_dir>"
    python3 verify_and_stage.py "<device_attachment_dir>" --delete-bad

Secondary use — verify a staged equipment note, then stage it into the vault:

    python3 verify_and_stage.py --note staged-note.md --vault "$OBSIDIAN_VAULT_PATH" --dry-run
    python3 verify_and_stage.py --note staged-note.md --vault "$OBSIDIAN_VAULT_PATH" --stage

Note verification checks:
  * frontmatter exists and has manufacturer, model, serial_number, category
  * category is one of mobile-device, computer, game-console, peripheral,
    accessory, music, audio, miscellaneous
  * required headings are present; no ``{{...}}`` placeholders remain
  * dates are YYYY-MM-DD when present; warranty_expires is not before purchase_date
  * any manual / attachment link in the note points at a file that exists
    (next to the note, or in the vault's _attachments/equipment/)

Fields that are blurry, glare-obscured, or cut off are recorded as
``[Unreadable — verify manually]`` — warnings, not errors. A guessed
serial number is never acceptable.
"""

import argparse
import datetime
import os
import re
import shutil
import sys

CATEGORIES = (
    "mobile-device",
    "computer",
    "game-console",
    "peripheral",
    "accessory",
    "music",
    "audio",
    "miscellaneous",
)
CATEGORY_TITLES = {
    "mobile-device": "Mobile Device",
    "computer": "Computer",
    "game-console": "Game Console",
    "peripheral": "Peripheral",
    "accessory": "Accessory",
    "music": "Music",
    "audio": "Audio",
    "miscellaneous": "Miscellaneous",
}
REQUIRED_FRONTMATTER = ("manufacturer", "model", "serial_number", "category")
REQUIRED_HEADINGS = (
    "Identification & Specs",
    "Purchase & Warranty",
    "Documentation & Attachments",
    "Known Quirks & Setup Notes",
    "Maintenance & Repair Log",
)
DATE_FIELDS = ("date", "purchase_date", "warranty_expires")
PLACEHOLDER_RE = re.compile(r"\{\{[^}]+\}\}")
LINK_RE = re.compile(r"!?\[\[[^\]]+\]\]|\[[^\]]*\]\(([^)]+)\)")


def is_valid_pdf(path):
    """True if the file starts with %PDF magic bytes and is non-empty."""
    try:
        with open(path, "rb") as fh:
            return fh.read(5) == b"%PDF-"
    except OSError:
        return False


def verify_directory(directory, delete_bad=False):
    """Verify every .pdf in directory. Returns (errors, warnings, checked)."""
    errors, warnings = [], []
    pdfs = sorted(
        name for name in os.listdir(directory)
        if name.lower().endswith(".pdf")
        and os.path.isfile(os.path.join(directory, name))
    )
    if not pdfs:
        warnings.append("no .pdf files found in %s" % directory)
    for name in pdfs:
        path = os.path.join(directory, name)
        if is_valid_pdf(path):
            print("ok: %s" % name)
        else:
            errors.append("not a valid PDF (bad magic bytes — likely HTML/404): %s" % name)
            if delete_bad:
                os.remove(path)
                print("deleted corrupted download: %s" % name)
    return errors, warnings, len(pdfs)


def parse_frontmatter(text):
    """Return (frontmatter dict, body) or ({}, text) if no frontmatter."""
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}, text
    fm = {}
    for line in text[4:end].splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        fm[key.strip()] = value.strip().strip('"').strip("'")
    return fm, text[end + 5:]


def valid_date(value):
    if not value or value in ("null", "null".upper()) or "Unreadable" in value:
        return True
    try:
        datetime.date.fromisoformat(value)
        return True
    except ValueError:
        return False


def verify_note(note_path, vault=None):
    """Return (errors, warnings) for the note at note_path."""
    errors, warnings = [], []
    try:
        with open(note_path, encoding="utf-8") as fh:
            text = fh.read()
    except (OSError, UnicodeDecodeError) as exc:
        return ["cannot read note: %s" % exc], []

    fm, body = parse_frontmatter(text)
    if not fm:
        errors.append("missing frontmatter block (--- ... ---) at the top of the note")
    for field in REQUIRED_FRONTMATTER:
        if not fm.get(field):
            errors.append("frontmatter missing required field: %s" % field)
    if fm.get("category") and fm["category"] not in CATEGORIES:
        errors.append("frontmatter category is not one of %s: %r"
                      % (", ".join(CATEGORIES), fm["category"]))

    headings = re.findall(r"^## (.+)$", body, flags=re.M)
    for heading in REQUIRED_HEADINGS:
        if heading not in headings:
            errors.append("missing required heading: ## %s" % heading)
    for placeholder in sorted(set(PLACEHOLDER_RE.findall(text))):
        errors.append("unfilled template placeholder remains: %s" % placeholder)

    for field in DATE_FIELDS:
        value = fm.get(field, "")
        if value and not valid_date(value):
            errors.append("frontmatter %s is not YYYY-MM-DD: %r" % (field, value))
    purchase = fm.get("purchase_date", "")
    warranty = fm.get("warranty_expires", "")
    if purchase and warranty and valid_date(purchase) and valid_date(warranty):
        if warranty < purchase:
            errors.append("warranty_expires (%s) is before purchase_date (%s)"
                          % (warranty, purchase))

    # Attachment / manual links must resolve to a real file, never a guessed URL.
    # Both Obsidian [[wikilinks]] and Markdown [text](url) links are checked;
    # plain category wikilinks ([[Equipment Inventory]], [[Home]], ...) are not files.
    note_dir = os.path.dirname(os.path.abspath(note_path))
    search_dirs = [note_dir]
    if vault:
        search_dirs.append(os.path.join(vault, "_attachments", "equipment"))

    def file_exists(target):
        base = os.path.basename(target)
        for root in search_dirs:
            if os.path.isfile(os.path.join(root, target)):
                return True
            for dirpath, _dirnames, filenames in os.walk(root):
                if base in filenames:
                    return True
        return False

    targets = set()
    for match in re.finditer(r"!?\[\[([^\]|]+)(?:\|[^\]]+)?\]\]", body):
        targets.add(match.group(1).strip())
    for match in re.finditer(r"\[[^\]]*\]\(([^)]+)\)", body):
        targets.add(match.group(1).strip())
    for target in sorted(targets):
        if not target or target.startswith(("http://", "https://", "#")):
            continue
        if not any(target.lower().endswith(ext)
                   for ext in (".pdf", ".jpg", ".jpeg", ".png")):
            continue
        if not file_exists(target):
            errors.append("attachment link points at a missing file: %s" % target)

    for item in sorted(set(re.findall(r"\[Unreadable[^\]]*\]", text))):
        warnings.append("%s — verify manually" % item)
    return errors, warnings


def collision_free_name(equipment_dir, manufacturer, model, serial):
    """Never overwrite an existing note: append (Last-4-of-Serial) / (Unit 2)."""
    base = "%s %s.md" % (manufacturer, model)
    if not os.path.exists(os.path.join(equipment_dir, base)):
        return base
    last4 = re.sub(r"\W", "", serial or "")[-4:]
    if last4:
        candidate = "%s %s (%s).md" % (manufacturer, model, last4)
        if not os.path.exists(os.path.join(equipment_dir, candidate)):
            return candidate
    n = 2
    while os.path.exists(os.path.join(equipment_dir, "%s %s (Unit %d).md"
                                      % (manufacturer, model, n))):
        n += 1
    return "%s %s (Unit %d).md" % (manufacturer, model, n)


def update_index(vault, fm, note_name):
    """Append '- [[Note]] — summary' under the matching category heading."""
    equipment_dir = os.path.join(vault, "Home", "Equipment")
    index_path = os.path.join(equipment_dir, "Equipment Inventory.md")
    if not os.path.isfile(index_path):
        template = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "references",
            "inventory-index-template.md",
        )
        if os.path.isfile(template):
            shutil.copyfile(template, index_path)
        else:
            with open(index_path, "w", encoding="utf-8") as fh:
                fh.write("# Equipment Inventory\n\n")
                for title in CATEGORY_TITLES.values():
                    fh.write("## %s\n\n" % title)
    with open(index_path, encoding="utf-8") as fh:
        lines = fh.readlines()
    if any(note_name.replace(".md", "") in line for line in lines):
        return False
    heading = "## %s" % CATEGORY_TITLES.get(fm.get("category", "miscellaneous"),
                                            "Miscellaneous")
    summary = "%s %s" % (fm.get("manufacturer", ""), fm.get("model", ""))
    entry = "- [[%s]] — %s\n" % (note_name.replace(".md", ""), summary.strip())
    try:
        idx = next(i for i, line in enumerate(lines) if line.strip() == heading)
    except StopIteration:
        lines.append("\n%s\n\n" % heading)
        lines.append(entry)
    else:
        insert_at = idx + 1
        while insert_at < len(lines) and lines[insert_at].strip().startswith("- [["):
            insert_at += 1
        lines.insert(insert_at, entry)
    with open(index_path, "w", encoding="utf-8") as fh:
        fh.writelines(lines)
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?",
                        help="device attachment directory to verify PDFs in")
    parser.add_argument("--note", help="staged equipment note (.md) to verify/stage")
    parser.add_argument("--vault", default=os.environ.get("OBSIDIAN_VAULT_PATH"),
                        help="Obsidian vault root (default: $OBSIDIAN_VAULT_PATH)")
    parser.add_argument("--delete-bad", action="store_true",
                        help="delete PDFs that fail the magic-bytes check")
    parser.add_argument("--dry-run", action="store_true",
                        help="verify only; do not write anything to the vault")
    parser.add_argument("--stage", action="store_true",
                        help="stage the verified note into the vault")
    parser.add_argument("--force", action="store_true",
                        help="overwrite an existing note with the same filename")
    args = parser.parse_args(argv)

    # Directory mode — the SKILL.md Step 2.5 call.
    if args.directory and not args.note:
        if not os.path.isdir(args.directory):
            print("error: not a directory: %s" % args.directory)
            return 1
        errors, warnings, checked = verify_directory(args.directory, args.delete_bad)
        for warning in warnings:
            print("warning: %s" % warning)
        if errors:
            for error in errors:
                print("error: %s" % error)
            print("verification FAILED: %d bad PDF(s) out of %d checked"
                  % (len(errors), checked))
            return 1
        print("verification passed: %d PDF(s) checked, %d warning(s)"
              % (checked, len(warnings)))
        return 0

    if not args.note:
        parser.error("pass a device attachment directory, or --note <note.md>")

    if not args.dry_run and not args.stage:
        parser.error("pass --dry-run to verify only, or --stage to stage into the vault")
    if not args.vault:
        parser.error("no vault: pass --vault or set OBSIDIAN_VAULT_PATH")

    errors, warnings = verify_note(args.note, args.vault)
    for warning in warnings:
        print("warning: %s" % warning)
    if errors:
        for error in errors:
            print("error: %s" % error)
        print("verification FAILED: %d error(s), %d warning(s)"
              % (len(errors), len(warnings)))
        return 1
    print("verification passed: %d warning(s)" % len(warnings))
    if args.dry_run:
        print("dry run — nothing staged")
        return 0

    equipment_dir = os.path.join(args.vault, "Home", "Equipment")
    os.makedirs(equipment_dir, exist_ok=True)
    with open(args.note, encoding="utf-8") as fh:
        fm, _ = parse_frontmatter(fh.read())
    if args.force:
        note_name = os.path.basename(args.note)
    else:
        note_name = collision_free_name(
            equipment_dir, fm.get("manufacturer", "Unknown"),
            fm.get("model", "Unknown"), fm.get("serial_number", ""))
    dest = os.path.join(equipment_dir, note_name)
    shutil.copyfile(args.note, dest)
    print("staged note: %s" % dest)
    if update_index(args.vault, fm, note_name):
        print("inventory index updated")
    else:
        print("inventory index already had an entry for this item")
    return 0


if __name__ == "__main__":
    sys.exit(main())
