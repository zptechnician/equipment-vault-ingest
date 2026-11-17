---
name: equipment-vault-ingest
description: Ingest photos of electronic or physical equipment model/serial tags (and optional receipts) into an Obsidian vault. Extracts specs via OCR, downloads official user and factory service manuals, creates a structured Markdown inventory note with a maintenance log, and updates the master Equipment Inventory index.
version: 1.0.0
license: MIT
metadata:
  hermes:
    category: note-taking
    tags: [obsidian, inventory, hardware, ocr, documentation]
    requires_toolsets: [file, terminal, web]
    config:
      vault_subdir: "Home/Equipment"
      attachments_subdir: "_attachments/equipment"
---

# Equipment Vault Ingest

## When to Use
Trigger this skill whenever the user provides an image (or photo + receipt) of equipment, a model/serial number sticker, or product packaging and asks to add, catalog, or log it into their Obsidian equipment inventory.

## Prerequisites & Environment Check
1. Resolve the target Obsidian vault root from `$OBSIDIAN_VAULT_PATH` (or the active agent's configured Obsidian vault path). If unset, ask the user for the vault path before writing files.
2. Ensure the following directories exist inside `$OBSIDIAN_VAULT_PATH`:
   - `Home/Equipment/`
   - `_attachments/equipment/`
3. If `$OBSIDIAN_VAULT_PATH/Home/Equipment/Equipment Inventory.md` does not exist yet, initialize it using `references/inventory-index-template.md`.

## Step-by-Step Procedure

### Step 1: Visual Extraction & Context Parsing
1. Inspect the attached equipment / serial tag photo carefully and extract:
   - **Manufacturer / Brand**
   - **Model Name & Exact Model Number / SKU**
   - **Serial Number (S/N)**
   - **Hardware Revision / FCC ID / Part Number / Manufacture Date** (if visible)
   - **Power / Electrical Specs** (Voltage, Amperage, Wattage, DC Polarity)
2. **OCR Safety Rule:** If any digit or character on the serial/model label is blurry, glare-obscured, or cut off, record `[Unreadable — verify manually]`. Never guess serial numbers.
3. Parse any purchase context in the user's prompt (purchase date, price, vendor/retailer, order ID, warranty duration).
4. If a second image or PDF receipt is attached, extract the vendor, date, total price, and order number.

### Step 2: Web Research & Manual Retrieval
1. Search the web using the exact Manufacturer + Model Number to confirm:
   - Canonical category (map strictly to one of: `mobile-device`, `computer`, `game-console`, `peripheral`, `accessory`, `music`, `audio`, or `miscellaneous`).
   - Release year, core technical specs, common failure points/quirks, and official support/driver URL.
2. Create a device attachment directory:
   `$OBSIDIAN_VAULT_PATH/_attachments/equipment/<Sanitized-Manufacturer>-<Sanitized-Model>/`
3. Copy/save the attached serial tag image into that folder as `<Manufacturer>-<Model>-serial-tag.<ext>` (and `<Manufacturer>-<Model>-receipt.<ext>` if a receipt was provided).
4. Search for official PDF documentation and download directly into the device attachment folder:
   - **User Manual / Quick Start Guide:** `<Manufacturer>-<Model>-User-Manual.pdf`
   - **Factory Service Manual / Schematics / Datasheet:** `<Manufacturer>-<Model>-Service-Manual.pdf` (if publicly available)
5. Run `python3 scripts/verify_and_stage.py "<device_attachment_dir>"` to verify that every downloaded PDF starts with valid `%PDF` magic bytes. Delete any corrupted HTML/404 downloads and note in the Markdown file if a manual requires manual download.

### Step 3: Generate the Obsidian Equipment Note
1. Read `references/equipment-note-template.md` and inspect 1–2 existing notes in `$OBSIDIAN_VAULT_PATH/Home/Equipment/` (if any exist) to preserve local frontmatter conventions.
2. Create `$OBSIDIAN_VAULT_PATH/Home/Equipment/<Manufacturer> <Model>.md`.
   - **Collision Rule:** Never overwrite an existing note. If `<Manufacturer> <Model>.md` already exists (e.g., duplicate unit), append a short suffix (` (<Last-4-of-Serial>)` or ` (Unit 2)`) to the filename.
3. Populate all YAML frontmatter fields, tables, local attachment links (`![[...]]` and `[[...]]`), quirks/setup notes, and seed Row 1 of the Maintenance & Repair Log with today's date (`Intake`).
4. Ensure the bottom `[[wikilinks]]` footer mirrors the YAML tags (`[[Equipment Inventory]]`, `[[Home]]`, `[[Equipment]]`, and the category link).

### Step 4: Update Master Index
1. Append `- [[<Manufacturer> <Model>]] — <1-line spec/role summary>` under the matching category heading in `$OBSIDIAN_VAULT_PATH/Home/Equipment/Equipment Inventory.md`.

## Pitfalls & Guardrails
- **Fake PDF Downloads:** Manufacturer support sites often return HTML error pages or login walls with a `.pdf` URL extension. Always run `scripts/verify_and_stage.py` so broken HTML files are never linked in Obsidian.
- **Wrong Voltage / Polarity:** Always record barrel-jack polarity (e.g., center-negative vs. center-positive) when visible on DC-powered equipment labels.
- **Tag Formatting:** Keep YAML tags lowercase kebab-case (`mobile-device`, `game-console`) and match them to Title Case `[[Wikilinks]]` at the bottom of the note.

## Verification
Before finishing, verify:
1. `$OBSIDIAN_VAULT_PATH/Home/Equipment/<Manufacturer> <Model>.md` exists and has valid YAML frontmatter.
2. Every `[[...]]` or `![[...]]` attachment link inside the note corresponds to an actual verified file inside `_attachments/equipment/<Manufacturer>-<Model>/`.
3. `Equipment Inventory.md` contains the new wikilink under the right category.
