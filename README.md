# equipment-vault-ingest


A portable, cross-agent skill (`agentskills.io` / `SKILL.md` standard) that turns photos of equipment serial tags, model labels, and purchase receipts into structured, human-readable Markdown inventory notes in an Obsidian vault—complete with downloaded User/Service Manuals and a pre-seeded Maintenance Log.


## Compatible Agents

- **Hermes Agent** (`~/.hermes/skills/equipment-vault-ingest/`)

- **OpenClaw** (`~/.openclaw/skills/equipment-vault-ingest/`)

- **Claude Code / Codex / Gemini CLI** (`.agents/skills/` or `~/.claude/skills/`)


## Prerequisites

1. Set your vault path environment variable on the host running your agent:

   ```bash
   export OBSIDIAN_VAULT_PATH="/path/to/your/ObsidianVault"
   ```

2. Python 3.9+ available in the agent’s execution environment (uses standard library only—no `pip install` required).


## Installation

### Hermes Agent

```bash
hermes skills install https://github.com/zptechnician/equipment-vault-ingest
```

*(Or clone directly into `~/.hermes/skills/equipment-vault-ingest`.)*

### Other `agentskills.io`-Compatible Agents

Copy the inner `equipment-vault-ingest/` folder into your agent’s skills directory:

```bash
git clone https://github.com/zptechnician/equipment-vault-ingest.git
cp -r equipment-vault-ingest/equipment-vault-ingest ~/.claude/skills/
```

## Usage

Send a photo of a rear/bottom equipment label (and optionally a receipt image/PDF + purchase details) to your agent:

> *"Add this to my Obsidian equipment — bought today at Example Store for $299, order #ORD-12345, 2-year warranty."*

## Example: label photo → Obsidian note

You send a photo of the serial tag on the back of a Bambu Lab H2D. One message later, this lands in your vault as `Home/Equipment/Bambu Lab H2D.md`:

```markdown
---
title: "Bambu Lab H2D"
date: 2026-12-05
type: equipment
category: "computer"
manufacturer: "Bambu Lab"
model: "H2D"
serial_number: "01S00A2XXXX"  # truncated in this example
purchase_date: null
purchase_price: null
warranty_expires: null
status: active
tags: [home, equipment, computer]
---

> [!summary] Overview
> Dual-nozzle 3D printer, primary prototyping machine for the home lab.

## Identification & Specs

| **Manufacturer** | Bambu Lab |
| **Model / SKU** | H2D |
| **Serial Number** | `01S00A2XXXX` |
| **Power / Electrical** | 100–240 V AC |
| **Official Support** | [Support & Drivers](https://bambulab.com/en/download) |

## Documentation & Attachments

- **Serial Tag Photo:** ![[Bambu Lab-H2D-serial-tag.jpg]]
- **User Manual:** [[Bambu Lab-H2D User Manual.pdf]]

## Maintenance & Repair Log

| Date | Type | Notes & Parts Used | Cost |
| :--- | :--- | :--- | :--- |
| 2026-12-05 | Intake | Initial catalog entry and documentation archive | $0 |
```

Anything the photo cannot prove — serial digits hidden by glare, a price you did not state — is marked `UNCONFIRMED — needs owner check`, never guessed.

## What it does

1. Reads the label / receipt from the photo — manufacturer, model, serial number, hardware revision, power specs — and marks anything blurry, glare-obscured, or cut off as `[Unreadable — verify manually]`. It never guesses serial numbers.

2. Creates one note per piece of equipment from `references/equipment-note-template.md`, filed under `Home/Equipment/` in your vault. A duplicate unit never overwrites an existing note — it gets a ` (<Last-4-of-Serial>)` or ` (Unit 2)` suffix.

3. Downloads the User / Service Manual (from the manufacturer’s site, when a link can be verified) into `_attachments/equipment/<Manufacturer>-<Model>/` and links it from the note — it never invents a manual URL.

4. Runs `scripts/verify_and_stage.py` on the attachment folder — it checks every downloaded PDF starts with valid `%PDF` magic bytes, deletes fake HTML / 404 files masquerading as PDFs, and prints a JSON summary of verified files so the agent only links real files in Obsidian.

5. Pre-seeds Row 1 of the Maintenance & Repair Log with today’s date (`Intake`).

6. Updates the vault’s `Home/Equipment/Equipment Inventory.md` from `references/inventory-index-template.md`, under the matching category (`mobile-device`, `computer`, `game-console`, `peripheral`, `accessory`, `music`, `audio`, `miscellaneous`).


## Repository structure

```
├── README.md
├── LICENSE
└── equipment-vault-ingest/
    ├── SKILL.md
    ├── references/
    │   ├── equipment-note-template.md
    │   └── inventory-index-template.md
    └── scripts/
        └── verify_and_stage.py
```


## Rules

- **Never invent a serial number, model, date, price, or warranty term.** If it is not legible in the photo or stated by the owner, mark it `UNCONFIRMED — needs owner check`.

- **Never invent a manual URL.** Link only a manual that was actually found on the manufacturer’s site, or leave the field empty.

- **One note per physical item.** A receipt with two items becomes two notes.

- **The vault is the source of truth.** The script stages into the vault only after verification passes; nothing is written directly into the vault by hand-waving.


## License

MIT — see [LICENSE](LICENSE).


## Why a skill, not an Obsidian plugin?

- A plugin locks the tool to Obsidian's release cycle, API changes, and permission model. A skill is just a folder of Markdown and one Python script — it works with any agent that reads `SKILL.md`, and nothing breaks when Obsidian updates.
- No cloud dependency. Photos are read where you run your agent, notes land in your vault, and nothing leaves your machine unless you choose to share it.
- It stays a tool you own. A plugin is a guest in someone else's app; a skill is a file you can copy, fork, or delete.

## Photographing serial numbers safely

- Your phone camera is fine — the risk isn't the photo, it's where the photo goes. Keep captures local and don't let them auto-upload to a shared cloud album.
- The skill never invents a serial number. Anything blurry, glare-obscured, or cut off is marked `[Unreadable — verify manually]` or `UNCONFIRMED — needs owner check`.
- If you share a screenshot of a note publicly, blur or crop the serial number first. The note is built for your private vault, not for posting.
